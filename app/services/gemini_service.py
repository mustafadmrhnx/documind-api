import json
import re
from typing import AsyncGenerator

from fastapi import HTTPException
from google import genai
from google.genai import types

from app.core.config import settings
from app.schemas.document import SourceCitation, StreamChunk

SOURCES_DELIMITER = "---KAYNAKLAR---"

DOCUMENT_CITATION_INSTRUCTION = (
    "Sana verilen doküman bağlamına dayanarak soruyu akıcı ve düzgün Türkçe ile (ç, ğ, ı, İ, ö, ş, ü karakterlerini eksiksiz koruyarak) yanıtla. "
    "Cevabında dokümandan yararlandığın yerleri satır içi belirt (ör. [Sayfa 2], [Tablo 1], [Satır 4]). "
    f"Yanıtının EN SONUNA mutlaka {SOURCES_DELIMITER} satırını ekle ve hemen altına, "
    "yalnızca geçerli bir JSON dizisi olarak dokümandan yararlandığın en önemli 1-5 bölümü şu formatta yaz:\n"
    '[{"location": "Sayfa 2", "quote": "Dokümandan birebir kısa alıntı (en fazla 180 karakter)"}]\n'
    "Kurallar: JSON dışında açıklama veya kod bloğu ekleme; alıntı dokümanda birebir geçen metin olsun."
)

TURKISH_WEB_INSTRUCTION = (
    "Soruyu düzgün ve anlaşılır Türkçe ile (ç, ğ, ı, İ, ö, ş, ü karakterlerini eksiksiz koruyarak) yanıtla. "
    "İnternet araması yaparken öncelikle güvenilir Türkçe kaynakları (resmi kurumlar, üniversiteler, "
    "teknik dokümantasyonlar ve saygın Türkçe teknoloji/haber siteleri) tercih et; gerekirse uluslararası resmi kaynakları da kullan."
)


def _parse_document_sources(raw_text: str) -> tuple[str, list[dict]]:
    if SOURCES_DELIMITER not in raw_text:
        return raw_text.strip(), []

    answer_part, sources_part = raw_text.rsplit(SOURCES_DELIMITER, 1)
    cleaned_answer = answer_part.strip()

    # Strip optional markdown code fences around JSON
    json_candidate = sources_part.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", json_candidate)
    if fence_match:
        json_candidate = fence_match.group(1).strip()

    sources: list[dict] = []
    try:
        parsed = json.loads(json_candidate)
        if isinstance(parsed, list):
            for item in parsed:
                if not isinstance(item, dict):
                    continue
                location = str(item.get("location") or "Doküman").strip()
                quote = str(item.get("quote") or "").strip()
                if quote:
                    sources.append(
                        {
                            "type": "document",
                            "title": location,
                            "snippet": quote[:240],
                            "url": None,
                        }
                    )
    except json.JSONDecodeError:
        pass

    return cleaned_answer, sources


def _page_sources(context: str, sources: list[dict]) -> list[dict]:
    """Only expose page references supported by the supplied context."""
    parts = re.split(r"(?m)^--- Sayfa (\d+) ---[ \t]*\r?$", context)
    if len(parts) == 1:
        return sources
    pages = [(f"Sayfa {n}", " ".join(body.split())) for n, body in zip(parts[1::2], parts[2::2])]
    verified = []
    for source in sources:
        quote = " ".join(source["snippet"].split())
        matches = {name for name, text in pages if quote and quote in text}
        if source["title"] in matches:
            verified.append(source)
        elif len(matches) == 1:
            verified.append(dict(source, title=matches.pop()))
    return verified


def _extract_web_sources(response: object) -> list[dict]:
    sources: list[dict] = []
    seen_urls: set[str] = set()

    candidates = getattr(response, "candidates", None) or []
    for candidate in candidates:
        gm = getattr(candidate, "grounding_metadata", None)
        if not gm:
            continue
        chunks = getattr(gm, "grounding_chunks", None) or []
        for chunk in chunks:
            web = getattr(chunk, "web", None)
            if not web:
                continue
            url = getattr(web, "uri", None)
            title = getattr(web, "title", None) or url
            if url and url not in seen_urls:
                seen_urls.add(url)
                sources.append(
                    {
                        "type": "web",
                        "title": str(title),
                        "snippet": None,
                        "url": str(url),
                    }
                )
    return sources


def _convert_sources_to_citations(sources: list[dict]) -> list[SourceCitation]:
    """Convert raw source dicts to SourceCitation models"""
    citations = []
    for src in sources:
        citations.append(
            SourceCitation(
                type=src.get("type", "document"),
                title=src.get("title", ""),
                snippet=src.get("snippet"),
                url=src.get("url"),
            )
        )
    return citations


class GeminiService:
    def __init__(self) -> None:
        self.model_name = settings.GEMINI_MODEL
        if settings.GEMINI_API_KEY:
            self._client = genai.Client(
                vertexai=settings.GEMINI_USE_VERTEXAI,
                api_key=settings.GEMINI_API_KEY,
            )
        else:
            self._client = None

    def _require_client(self) -> genai.Client:
        if not self._client:
            raise HTTPException(
                status_code=503,
                detail="GEMINI_API_KEY tanımlanmamış. Lütfen .env dosyasını yapılandırın.",
            )
        return self._client

    async def generate_with_sources(
        self,
        prompt: str,
        context: str = "",
        use_web_search: bool = False,
    ) -> tuple[str, list[dict]]:
        client = self._require_client()

        full_prompt = (
            f"Bağlam (Doküman İçeriği):\n{context}\n\nKullanıcı Sorusu: {prompt}"
            if context
            else prompt
        )

        if context and use_web_search:
            system_instruction = f"{DOCUMENT_CITATION_INSTRUCTION}\n\n{TURKISH_WEB_INSTRUCTION}"
        elif context:
            system_instruction = DOCUMENT_CITATION_INSTRUCTION
        elif use_web_search:
            system_instruction = TURKISH_WEB_INSTRUCTION
        else:
            system_instruction = None
        config_kwargs: dict = {}
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if use_web_search:
            config_kwargs["tools"] = [types.Tool(google_search=types.GoogleSearch())]

        config = types.GenerateContentConfig(**config_kwargs) if config_kwargs else None
        web_fallback_note = ""

        try:
            response = await client.aio.models.generate_content(
                model=self.model_name,
                contents=full_prompt,
                config=config,
            )
        except Exception as exc:
            # Graceful fallback if Google Search Grounding hits free-tier quota (429)
            if use_web_search and ("429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc)):
                fallback_config = (
                    types.GenerateContentConfig(system_instruction=system_instruction)
                    if system_instruction
                    else None
                )
                try:
                    response = await client.aio.models.generate_content(
                        model=self.model_name,
                        contents=full_prompt,
                        config=fallback_config,
                    )
                    web_fallback_note = (
                        "\n\n---\n_Not: Google Web Araması ücretsiz kota sınırına ulaştığı için "
                        "yanıt internet araması olmadan üretildi._"
                    )
                except Exception as inner_exc:
                    raise HTTPException(
                        status_code=502,
                        detail=f"Gemini API çağrısı başarısız oldu: {inner_exc}",
                    ) from inner_exc
            else:
                raise HTTPException(
                    status_code=502,
                    detail=f"Gemini API çağrısı başarısız oldu: {exc}",
                ) from exc

        if not response.text:
            raise HTTPException(
                status_code=502,
                detail="Gemini API boş yanıt döndürdü.",
            )

        answer_text, doc_sources = _parse_document_sources(response.text)
        web_sources = _extract_web_sources(response)
        all_sources = _page_sources(context, doc_sources) + web_sources

        return f"{answer_text}{web_fallback_note}", all_sources

    async def generate_stream(
        self,
        prompt: str,
        context: str = "",
        use_web_search: bool = False,
    ) -> AsyncGenerator[StreamChunk, None]:
        """Token-by-token streaming response with sources at the end"""
        client = self._require_client()

        full_prompt = (
            f"Bağlam (Doküman İçeriği):\n{context}\n\nKullanıcı Sorusu: {prompt}"
            if context
            else prompt
        )

        if context and use_web_search:
            system_instruction = f"{DOCUMENT_CITATION_INSTRUCTION}\n\n{TURKISH_WEB_INSTRUCTION}"
        elif context:
            system_instruction = DOCUMENT_CITATION_INSTRUCTION
        elif use_web_search:
            system_instruction = TURKISH_WEB_INSTRUCTION
        else:
            system_instruction = None

        config_kwargs: dict = {}
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction
        if use_web_search:
            config_kwargs["tools"] = [types.Tool(google_search=types.GoogleSearch())]

        config = types.GenerateContentConfig(**config_kwargs) if config_kwargs else None
        web_fallback_note = ""

        for attempt in range(2):
            full_text = ""
            sent = 0
            web_sources = {}
            try:
                stream = await client.aio.models.generate_content_stream(
                    model=self.model_name,
                    contents=full_prompt,
                    config=config,
                )
                async for chunk in stream:
                    for source in _extract_web_sources(chunk):
                        web_sources[source["url"]] = source
                    full_text += chunk.text or ""
                    # Withhold any partial citation delimiter across chunk boundaries.
                    end = full_text.find(SOURCES_DELIMITER, sent)
                    if end < 0:
                        end = len(full_text)
                        for n in range(1, len(SOURCES_DELIMITER)):
                            if full_text.endswith(SOURCES_DELIMITER[:n]):
                                end -= n
                    if end > sent:
                        yield StreamChunk(type="token", content=full_text[sent:end])
                        sent = end
                answer, citations = _parse_document_sources(full_text)
                sources = _page_sources(context, citations) + list(web_sources.values())
                if sources:
                    yield StreamChunk(
                        type="sources", sources=_convert_sources_to_citations(sources)
                    )
                if not answer:
                    yield StreamChunk(type="error", error="Gemini boş yanıt döndürdü.")
                    return
                yield StreamChunk(type="done", content=answer + web_fallback_note)
                return
            except Exception as exc:
                if (
                    not attempt
                    and not sent
                    and use_web_search
                    and ("429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc))
                ):
                    config = types.GenerateContentConfig(system_instruction=system_instruction)
                    web_fallback_note = (
                        "\n\n_Web arama kotası dolduğu için web araması kullanılmadı._"
                    )
                    continue
                yield StreamChunk(type="error", error="Gemini yanıtı alınamadı.")
                return

    async def generate_response(self, prompt: str, context: str = "") -> str:
        answer, _ = await self.generate_with_sources(prompt=prompt, context=context)
        return answer

    async def extract_from_binary(
        self,
        data: bytes,
        mime_type: str,
        filename: str,
    ) -> str:
        """Use Gemini multimodal capabilities to extract text/content from scanned PDFs or images."""
        client = self._require_client()

        extraction_prompt = (
            f"Bu dosya ({filename}) bir görsel veya taranmış/bozuk fontlu PDF belgesidir. "
            "İçindeki tüm metni, başlıkları, tabloları ve önemli görsel bilgileri eksiksiz, "
            "Türkçe karakterleri (ç, ğ, ı, İ, ö, ş, ü, Ç, Ğ, Ö, Ş, Ü) kesinlikle bozmadan "
            "yapılandırılmış ve okunabilir düz metin/Markdown olarak çıkar. "
            "PDF ise her sayfayı kendi satırında --- Sayfa N --- ile başlat. N gerçek sayfa numarası olsun."
        )

        try:
            response = await client.aio.models.generate_content(
                model=self.model_name,
                contents=[
                    types.Part.from_bytes(data=data, mime_type=mime_type),
                    extraction_prompt,
                ],
            )
            if not response.text or not response.text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Dosyadan okunabilir metin veya içerik çıkarılamadı.",
                )
            return response.text
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Multimodal içerik çıkarma başarısız oldu: {exc}",
            ) from exc


gemini_service = GeminiService()
