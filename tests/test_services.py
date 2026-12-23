"""Optional smoke test for migrated PostgreSQL and a real Redis backend."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.database import AsyncSessionLocal
from app.main import limiter
from app.models.document import Document
from app.services.rag_service import rag_service
from limits import RateLimitItemPerSecond


@pytest.mark.skipif(
    os.getenv("DOCUMIND_INTEGRATION") != "1", reason="Requires CI service containers"
)
async def test_postgres_and_redis(monkeypatch):
    async def vectors(texts):
        return [[float("target" in t), float("target" not in t)] + [0.0] * 766 for t in texts]

    monkeypatch.setattr(rag_service, "_generate_embeddings_batch", vectors)
    async with AsyncSessionLocal() as db:
        assert db.get_bind().dialect.name == "postgresql"
        assert await db.scalar(
            text("SELECT to_regclass('ix_document_chunks_embedding_hnsw') IS NOT NULL")
        )
        body = "--- Sayfa 1 ---\nother\n--- Sayfa 2 ---\ntarget"
        doc = Document(filename="sample.txt", extracted_text=body, character_count=len(body))
        db.add(doc)
        await db.flush()
        await rag_service.index(doc, db)
        result = await rag_service.context(doc, "target", db)
        assert "Sayfa 2" in result and "other" not in result
        await db.rollback()
    key = uuid4().hex
    rule = RateLimitItemPerSecond(1, 30)
    assert await limiter.hit(rule, key)
    assert not await limiter.hit(rule, key)
