import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models.document import AnalysisRecord
from app.models.user import User, UserRole
from app.services.gemini_service import gemini_service
from app.services.rag_service import rag_service

ROOT = "/api/v1"
AUTH = ROOT + "/auth"
DOC = ROOT + "/documents"


@pytest.fixture
async def api(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async def session():
        async with factory() as db:
            yield db

    app.dependency_overrides[get_db] = session
    monkeypatch.setattr(gemini_service, "generate_with_sources", AsyncMock(return_value=("OK", [])))
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    try:
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            yield client, factory
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()


async def account(client, name="arda"):
    email = name + "@example.org"
    password = "test-pass-123"
    r = await client.post(AUTH + "/register", json=dict(email=email, password=password))
    assert r.status_code == 201, r.text
    login = await client.post(AUTH + "/login", data=dict(username=email, password=password))
    assert login.status_code == 200
    client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
    return login.json()


async def test_auth_and_keys(api):
    c, _ = api
    assert (await c.get(DOC)).status_code == 401
    data = await account(c)
    assert (await c.get(AUTH + "/me")).json()["email"] == data["user"]["email"]
    refreshed = await c.post(AUTH + "/refresh", json={"refresh_token": data["refresh_token"]})
    assert refreshed.status_code == 200
    assert (await c.get(AUTH + "/users")).status_code == 403
    keys = AUTH + "/api-keys"
    key = (await c.post(keys, json=dict(name="mobile", expires_in_days=7))).json()
    assert "key" not in (await c.get(keys)).json()[0]
    headers = {"X-API-Key": key["key"]}
    token = c.headers.pop("Authorization")
    assert (await c.get(DOC, headers=headers)).status_code == 200
    c.headers["Authorization"] = token
    assert (await c.delete(keys + "/" + str(key["id"]))).status_code == 204
    c.headers.clear()
    assert (await c.get(DOC, headers=headers)).status_code == 401


async def test_permissions(api):
    c, factory = api
    await account(c)
    upload = dict(files={"file": ("doc.txt", b"Hello", "text/plain")}, data={"prompt": "Explain"})
    doc = (await c.post(DOC + "/analyze", **upload)).json()["document_id"]
    path = DOC + "/" + str(doc)
    other = await account(c, "eda")
    assert (await c.get(DOC)).json() == []
    assert (await c.get(path)).status_code == 404
    assert (await c.delete(path)).status_code == 404
    assert (await c.post(path + "/ask/stream", json={"prompt": "?"})).status_code == 404
    async with factory() as db:
        user = await db.get(User, other["user"]["id"])
        user.role = UserRole.VIEWER
        await db.commit()
        assert (await c.post(DOC + "/analyze", **upload)).status_code == 403
        user.role = UserRole.ADMIN
        await db.commit()
        assert len((await c.get(AUTH + "/users")).json()) == 2


async def test_pages_and_stream(api, monkeypatch):
    c, factory = api
    await account(c)
    text = "--- Sayfa 1 ---\nElma\n--- Sayfa 12 ---\nArmut"

    async def vectors(texts):
        return [[float("Armut" in t), float("Armut" not in t)] + [0.0] * 766 for t in texts]

    monkeypatch.setattr(rag_service, "_generate_embeddings_batch", vectors)
    r = await c.post(
        DOC + "/analyze",
        files={"file": ("doc.txt", text, "text/plain")},
        data={"prompt": "Explain"},
    )
    path = DOC + "/" + str(r.json()["document_id"])

    async def stream():
        for part in [
            "Armut [Sayfa 12]",
            "---KAY",
            "NAKLAR---",
            '[{"location":"Sayfa 12","quote":"Armut"}]',
        ]:
            yield SimpleNamespace(text=part, candidates=[])

    create = AsyncMock(return_value=stream())
    monkeypatch.setattr(
        gemini_service,
        "_client",
        SimpleNamespace(
            aio=SimpleNamespace(models=SimpleNamespace(generate_content_stream=create))
        ),
    )
    result = await c.post(path + "/ask/stream", json={"prompt": "Armut"})
    context = create.call_args.kwargs["contents"]
    assert "Sayfa 12" in context and "Elma" not in context
    assert "KAY" not in result.text and '"type":"done"' in result.text
    async with factory() as db:
        rows = (
            await db.scalars(select(AnalysisRecord).where(AnalysisRecord.prompt == "Armut"))
        ).all()
        assert len(rows) == 1 and rows[0].sources[0]["title"] == "Sayfa 12"


def test_migrations(tmp_path):
    env = dict(os.environ, DATABASE_URL="sqlite+aiosqlite:///" + (tmp_path / "test.db").as_posix())
    for command in [
        "upgrade head",
        "downgrade 0002_add_sources_to_analysis",
        "upgrade head",
        "check",
    ]:
        subprocess.run([sys.executable, "-m", "alembic", *command.split()], env=env, check=True)


async def test_limit(api, monkeypatch):
    c, _ = api
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_REQUESTS", 2)
    for code in [401, 401, 429]:
        assert (await c.get(DOC)).status_code == code


async def test_page_evidence(api, monkeypatch):
    c, factory = api
    await account(c)
    body = "--- Sayfa 3 ---\nElma\n--- Sayfa 8 ---\nMango"
    upload = await c.post(DOC + "/analyze", files={"file": ("doc.txt", body, "text/plain")})
    path = DOC + "/" + str(upload.json()["document_id"])
    model = AsyncMock(
        return_value=SimpleNamespace(
            text='Mango\n---KAYNAKLAR---\n[{"location":"Sayfa 1","quote":"Mango"},{"location":"Sayfa 9","quote":"Yanlış alıntı"}]',
            candidates=[],
        )
    )
    monkeypatch.delattr(gemini_service, "generate_with_sources")
    monkeypatch.setattr(
        gemini_service,
        "_client",
        SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=model))),
    )
    answer = await c.post(path + "/ask", json={"prompt": "Mango"})
    assert [s["title"] for s in answer.json()["sources"]] == ["Sayfa 8"]


async def test_key_expiration(api):
    from datetime import datetime, timedelta, timezone

    from app.models.user import APIKey

    c, factory = api
    await account(c)
    result = (await c.post(AUTH + "/api-keys", json={"name": "a", "expires_in_days": 7})).json()
    async with factory() as db:
        key = await db.get(APIKey, result["id"])
        assert key.expires_at - key.created_at > timedelta(days=6)
        key.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        await db.commit()
    c.headers.clear()
    assert (await c.get(DOC, headers={"X-API-Key": result["key"]})).status_code == 401


async def test_error_stream_not_saved(api, monkeypatch):
    from app.schemas.document import StreamChunk

    c, factory = api
    await account(c)

    async def broken(**kwargs):
        yield StreamChunk(type="token", content="partial")
        raise RuntimeError("interrupted")

    monkeypatch.setattr(gemini_service, "generate_stream", broken)
    response = await c.post(ROOT + "/ask/stream", json={"prompt": "q"})
    assert '"type":"error"' in response.text and '"type":"done"' not in response.text
    async with factory() as db:
        assert await db.scalar(select(AnalysisRecord)) is None


async def test_viewer_is_read_only(api):
    c, factory = api
    member = await account(c)
    async with factory() as db:
        user = await db.get(User, member["user"]["id"])
        user.role = UserRole.VIEWER
        await db.commit()
    assert (await c.get(DOC)).status_code == 200
    assert (await c.post(AUTH + "/api-keys", json={"name": "new"})).status_code == 403


async def test_index_recovers_after_provider_outage(api, monkeypatch):
    c, factory = api
    await account(c)
    body = "--- Sayfa 1 ---\nKedi\n--- Sayfa 2 ---\nKöpek"
    response = await c.post(DOC + "/analyze", files={"file": ("doc.txt", body, "text/plain")})
    path = DOC + "/" + str(response.json()["document_id"])

    async def vectors(texts):
        return [[float("Kedi" in t), float("Kedi" not in t)] + [0.0] * 766 for t in texts]

    monkeypatch.setattr(settings, "GEMINI_API_KEY", "mock-only")
    monkeypatch.setattr(rag_service, "_generate_embeddings_batch", vectors)
    await c.post(path + "/ask", json={"prompt": "Hayvan"})
    context = gemini_service.generate_with_sources.call_args.kwargs["context"]
    assert "Köpek" in context and "Kedi" not in context
