import csv
import io

from docx import Document as DocxDocument
from fastapi import HTTPException, UploadFile
from pypdf import PdfReader

from app.core.config import settings
from app.services.gemini_service import gemini_service

IMAGE_MIME_TYPES: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
}

ALLOWED_EXTENSIONS = (".pdf", ".docx", ".csv", ".txt", ".md", *IMAGE_MIME_TYPES.keys())


def _decode_bytes(content: bytes) -> str:
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("latin-1")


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

        # Plain text & Markdown
        if filename.endswith((".txt", ".md")):
            text = _decode_bytes(content)
            if not text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Metin dosyası okunabilir içerik barındırmıyor.",
                )
            return text

        # CSV
        if filename.endswith(".csv"):
            return DocumentService._extract_csv(content)

        # Word (.docx)
        if filename.endswith(".docx"):
            return DocumentService._extract_docx(content)

        # Images (Multimodal Gemini)
        for ext, mime_type in IMAGE_MIME_TYPES.items():
            if filename.endswith(ext):
                return await gemini_service.extract_from_binary(
                    data=content,
                    mime_type=mime_type,
                    filename=file.filename,
                )

        # PDF (pypdf first, automatic Gemini multimodal fallback for scanned PDFs)
        return await DocumentService._extract_pdf(content, file.filename)

    @staticmethod
    def _extract_csv(content: bytes) -> str:
        try:
            decoded = _decode_bytes(content)
            reader = csv.reader(io.StringIO(decoded))
            rows = [row for row in reader if any(cell.strip() for cell in row)]
            if not rows:
                raise HTTPException(status_code=400, detail="CSV dosyası boş.")

            header = rows[0]
            lines = [f"Sütunlar ({len(header)}): " + " | ".join(header)]
            lines.append(f"Toplam Satır: {len(rows) - 1}")
            lines.append("")
            for idx, row in enumerate(rows[1:], start=1):
                lines.append(f"Satır {idx}: " + " | ".join(row))
            return "\n".join(lines)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"CSV işlenirken hata oluştu: {exc}",
            ) from exc

    @staticmethod
    def _extract_docx(content: bytes) -> str:
        try:
            doc = DocxDocument(io.BytesIO(content))
            parts: list[str] = []

            for para in doc.paragraphs:
                if para.text and para.text.strip():
                    parts.append(para.text.strip())

            for t_idx, table in enumerate(doc.tables, start=1):
                table_rows: list[str] = []
                for row in table.rows:
                    cells = [cell.text.strip().replace("\n", " ") for cell in row.cells]
                    if any(cells):
                        table_rows.append(" | ".join(cells))
                if table_rows:
                    parts.append(f"--- Tablo {t_idx} ---\n" + "\n".join(table_rows))

            full_text = "\n\n".join(parts)
            if not full_text.strip():
                raise HTTPException(
                    status_code=400,
                    detail="Word (.docx) dosyasından okunabilir metin çıkarılamadı.",
                )
            return full_text
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Word (.docx) işlenirken hata oluştu: {exc}",
            ) from exc

    @staticmethod
    async def _extract_pdf(content: bytes, original_filename: str) -> str:
        try:
            pdf_reader = PdfReader(io.BytesIO(content))
            extracted_pages: list[str] = []
            for page_num, page in enumerate(pdf_reader.pages):
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    extracted_pages.append(f"--- Sayfa {page_num + 1} ---\n{page_text}")

            full_text = "\n\n".join(extracted_pages)
            if full_text.strip():
                return full_text
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"PDF işlenirken hata oluştu: {exc}",
            ) from exc

        # Fallback: Scanned/image-only PDF -> Gemini Multimodal OCR
        return await gemini_service.extract_from_binary(
            data=content,
            mime_type="application/pdf",
            filename=original_filename,
        )


document_service = DocumentService()
