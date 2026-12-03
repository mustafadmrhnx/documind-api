from collections.abc import AsyncGenerator
from unittest.mock import AsyncMock

import httpx
import pytest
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
        "generate_response",
        AsyncMock(return_value="Mock Gemini yanıtı: Özet tamamlandı."),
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


async def test_ask_endpoint(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/ask",
        json={"prompt": "FastAPI nedir?", "context": "Python web framework"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["analysis_id"] >= 1
    assert "Mock Gemini" in data["answer"]


async def test_document_full_lifecycle(client: httpx.AsyncClient) -> None:
    # 1. Upload & analyze a .txt document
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

    # 2. List documents
    list_resp = await client.get("/api/v1/documents")
    assert list_resp.status_code == 200
    docs = list_resp.json()
    assert len(docs) == 1
    assert docs[0]["id"] == doc_id

    # 3. Ask a follow-up question about the stored document
    followup_resp = await client.post(
        f"/api/v1/documents/{doc_id}/ask",
        json={"prompt": "Ana başlık nedir?"},
    )
    assert followup_resp.status_code == 201
    assert followup_resp.json()["document_id"] == doc_id

    # 4. Get document detail with analysis history
    detail_resp = await client.get(f"/api/v1/documents/{doc_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert len(detail["analyses"]) == 2

    # 5. Delete document
    delete_resp = await client.delete(f"/api/v1/documents/{doc_id}")
    assert delete_resp.status_code == 204

    # 6. Verify 404 after deletion
    not_found_resp = await client.get(f"/api/v1/documents/{doc_id}")
    assert not_found_resp.status_code == 404


async def test_unsupported_file_type(client: httpx.AsyncClient) -> None:
    files = {"file": ("image.png", b"fake-png-bytes", "image/png")}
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
        ("files", ("bad.png", b"not-supported", "image/png")),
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
    assert data["failed"][0]["filename"] == "bad.png"
