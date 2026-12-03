import io
from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import httpx
import pytest
from docx import Document as DocxDocument
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.database import Base, get_db
from app.main import app
from app.services.gemini_service import gemini_service


@pytest.fixture
async def client(monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[httpx.AsyncClient, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr(
        gemini_service,
        "generate_with_sources",
        AsyncMock(
            return_value=(
                "Mock Gemini yanıtı: Özet tamamlandı.",
                [
                    {
                        "type": "document",
                        "title": "Sayfa 1",
                        "snippet": "DocuMind Faz 2 test metni.",
                        "url": None,
                    },
                    {
                        "type": "web",
                        "title": "FastAPI Docs",
                        "snippet": None,
                        "url": "https://fastapi.tiangolo.com",
                    },
                ],
            )
        ),
    )
    monkeypatch.setattr(
        gemini_service,
        "extract_from_binary",
        AsyncMock(return_value="Multimodal çıkarılan metin: Fatura No 2026-01"),
    )

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
    await engine.dispose()


async def test_health_check(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


async def test_frontend_served(client: httpx.AsyncClient) -> None:
    response = await client.get("/")
    assert response.status_code == 200
    assert "DocuMind" in response.text
    assert "themeToggleBtn" in response.text
    assert "exportChatBtn" in response.text
    assert "multiple" in response.text
    assert ".docx" in response.text


async def test_ask_endpoint(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/ask",
        json={"prompt": "FastAPI nedir?", "context": "Python web framework", "use_web_search": True},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["analysis_id"] >= 1
    assert "Mock Gemini" in data["answer"]
    assert len(data["sources"]) == 2
    assert data["sources"][0]["type"] == "document"
    assert data["sources"][1]["type"] == "web"
    assert data["sources"][1]["url"] == "https://fastapi.tiangolo.com"


async def test_document_full_lifecycle(client: httpx.AsyncClient) -> None:
    files = {"file": ("notlar.txt", b"DocuMind Faz 2 test metni.", "text/plain")}
    upload_resp = await client.post(
        "/api/v1/documents/analyze",
        files=files,
        data={"prompt": "Kısaca özetle"},
    )
    assert upload_resp.status_code == 201
    created = upload_resp.json()
    doc_id = created["document_id"]
    assert created["filename"] == "notlar.txt"
    assert created["character_count"] == len("DocuMind Faz 2 test metni.")

    list_resp = await client.get("/api/v1/documents")
    assert list_resp.status_code == 200
    docs = list_resp.json()
    assert len(docs) == 1
    assert docs[0]["id"] == doc_id

    followup_resp = await client.post(
        f"/api/v1/documents/{doc_id}/ask",
        json={"prompt": "Ana başlık nedir?"},
    )
    assert followup_resp.status_code == 201
    assert followup_resp.json()["document_id"] == doc_id

    detail_resp = await client.get(f"/api/v1/documents/{doc_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["analyses"]) == 2

    delete_resp = await client.delete(f"/api/v1/documents/{doc_id}")
    assert delete_resp.status_code == 204

    not_found_resp = await client.get(f"/api/v1/documents/{doc_id}")
    assert not_found_resp.status_code == 404


async def test_docx_and_csv_and_image_upload(client: httpx.AsyncClient) -> None:
    # 1. Word (.docx)
    doc = DocxDocument()
    doc.add_paragraph("DocuMind Word belgesi test içeriği.")
    buf = io.BytesIO()
    doc.save(buf)
    docx_resp = await client.post(
        "/api/v1/documents/analyze",
        files={
            "file": (
                "rapor.docx",
                buf.getvalue(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert docx_resp.status_code == 201
    assert docx_resp.json()["filename"] == "rapor.docx"

    # 2. CSV
    csv_bytes = b"Ad,Puan\nMustafa,95\nAli,88\n"
    csv_resp = await client.post(
        "/api/v1/documents/analyze",
        files={"file": ("notlar.csv", csv_bytes, "text/csv")},
    )
    assert csv_resp.status_code == 201
    assert csv_resp.json()["filename"] == "notlar.csv"

    # 3. Image (Multimodal Gemini)
    img_resp = await client.post(
        "/api/v1/documents/analyze",
        files={"file": ("fatura.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
    )
    assert img_resp.status_code == 201
    assert img_resp.json()["filename"] == "fatura.png"


async def test_unsupported_file_type(client: httpx.AsyncClient) -> None:
    files = {"file": ("archive.zip", b"PK\x03\x04fake", "application/zip")}
    response = await client.post("/api/v1/documents/analyze", files=files)
    assert response.status_code == 400


async def test_empty_file_rejected(client: httpx.AsyncClient) -> None:
    files = {"file": ("empty.txt", b"", "text/plain")}
    response = await client.post("/api/v1/documents/analyze", files=files)
    assert response.status_code == 400


async def test_batch_document_analyze(client: httpx.AsyncClient) -> None:
    files = [
        ("files", ("doc1.txt", b"Birinci test dokumani.", "text/plain")),
        ("files", ("doc2.md", b"# Ikinci test dokumani", "text/markdown")),
        ("files", ("bad.zip", b"not-supported", "application/zip")),
    ]
    response = await client.post(
        "/api/v1/documents/analyze/batch",
        files=files,
        data={"prompt": "Özetle"},
    )
    assert response.status_code == 201
    data = response.json()
    assert len(data["succeeded"]) == 2
    assert len(data["failed"]) == 1
    assert data["failed"][0]["filename"] == "bad.zip"


async def test_turkish_cp1254_and_semicolon_csv(client: httpx.AsyncClient) -> None:
    turkish_text = "Iğdır Üniversitesi Yazılım Mühendisliği: çğıİöşü ÇĞİÖŞÜ"
    cp1254_bytes = turkish_text.encode("cp1254")

    txt_resp = await client.post(
        "/api/v1/documents/analyze",
        files={"file": ("turkce_not.txt", cp1254_bytes, "text/plain")},
    )
    assert txt_resp.status_code == 201
    doc_id = txt_resp.json()["document_id"]

    detail = (await client.get(f"/api/v1/documents/{doc_id}")).json()
    assert "Iğdır Üniversitesi Yazılım Mühendisliği" in detail["extracted_text"]
    assert "çğıİöşü" in detail["extracted_text"]

    # Turkish Excel semicolon CSV in cp1254
    csv_bytes = "Öğrenci;Bölüm;Şehir\nMustafa;Yazılım;Iğdır\n".encode("cp1254")
    csv_resp = await client.post(
        "/api/v1/documents/analyze",
        files={"file": ("ogrenciler.csv", csv_bytes, "text/csv")},
    )
    assert csv_resp.status_code == 201
    csv_id = csv_resp.json()["document_id"]
    csv_detail = (await client.get(f"/api/v1/documents/{csv_id}")).json()
    assert "Öğrenci | Bölüm | Şehir" in csv_detail["extracted_text"]
    assert "Mustafa | Yazılım | Iğdır" in csv_detail["extracted_text"]
