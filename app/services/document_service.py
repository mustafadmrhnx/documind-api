import io

from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

from app.core.config import settings

ALLOWED_EXTENSIONS = (".pdf", ".txt", ".md")


class DocumentService:
    @staticmethod
    async def extract_text(file: UploadFile) -> str:
        if not file.filename:
            raise HTTPException(status_code=400, detail="Dosya adı bulunamadı.")

        filename = file.filename.lower()
        if not filename.endswith(ALLOWED_EXTENSIONS):
            raise HTTPException(
                status_code=400,
                detail=f"Yalnızca {', '.join(ALLOWED_EXTENSIONS)} uzantılı dosyalar desteklenmektedir.",
            )

        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Yüklenen dosya boş.")

        if len(content) > settings.max_file_size_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Dosya boyutu maksimum {settings.MAX_FILE_SIZE_MB} MB sınırını aşıyor.",
            )

        if filename.endswith((".txt", ".md")):
            try:
                text = content.decode("utf-8")
            except UnicodeDecodeError:
                text = content.decode("latin-1")

            if not text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Metin dosyası okunabilir içerik barındırmıyor.",
                )
            return text

        try:
            pdf_reader = PdfReader(io.BytesIO(content))
            extracted_pages: list[str] = []
            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    extracted_pages.append(f"--- Sayfa {page_num + 1} ---\n{page_text}")

            full_text = "\n\n".join(extracted_pages)
            if not full_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="PDF dosyasından okunabilir metin çıkarılamadı.",
                )
            return full_text
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"PDF işlenirken hata oluştu: {exc}",
            ) from exc


document_service = DocumentService()
