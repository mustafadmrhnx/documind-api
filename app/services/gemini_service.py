from fastapi import HTTPException
from google import genai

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

    async def generate_response(self, prompt: str, context: str = "") -> str:
        if not self._client:
            raise HTTPException(
                status_code=503,
                detail="GEMINI_API_KEY tanımlanmamış. Lütfen .env dosyasını yapılandırın.",
            )

        full_prompt = (
            f"Bağlam:\n{context}\n\nKullanıcı Sorusu: {prompt}" if context else prompt
        )

        try:
            response = await self._client.aio.models.generate_content(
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


gemini_service = GeminiService()
