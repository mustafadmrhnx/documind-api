from fastapi import HTTPException
from google import genai
from google.genai import types

from app.core.config import settings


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

    async def generate_response(self, prompt: str, context: str = "") -> str:
        client = self._require_client()

        full_prompt = (
            f"Bağlam:\n{context}\n\nKullanıcı Sorusu: {prompt}" if context else prompt
        )

        try:
            response = await client.aio.models.generate_content(
                model=self.model_name,
                contents=full_prompt,
            )
            if not response.text:
                raise HTTPException(
                    status_code=502,
                    detail="Gemini API boş yanıt döndürdü.",
                )
            return response.text
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Gemini API çağrısı başarısız oldu: {exc}",
            ) from exc

    async def extract_from_binary(
        self,
        data: bytes,
        mime_type: str,
        filename: str,
    ) -> str:
        """Use Gemini multimodal capabilities to extract text/content from scanned PDFs or images."""
        client = self._require_client()

        extraction_prompt = (
            f"Bu dosya ({filename}) bir görsel veya taranmış PDF belgesidir. "
            "İçindeki tüm metni, başlıkları, tabloları ve önemli görsel bilgileri eksiksiz, "
            "yapılandırılmış ve okunabilir düz metin/Markdown olarak çıkar."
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
