"""Page-aware retrieval for PostgreSQL/pgvector and local SQLite."""

import logging
import re
from collections import Counter

import numpy as np
from google.genai import types
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import select

from app.core.config import settings
from app.models.document import DocumentChunk
from app.services.gemini_service import gemini_service

log = logging.getLogger(__name__)
PAGE = re.compile(r"(?m)^--- Sayfa (\d+) ---[ \t]*\r?$")


def token_count(text):
    # Offline estimate; no tokenizer downloads during local document processing.
    return max(1, (len(text) + 3) // 4)


def terms(text):
    return Counter(re.findall(r"\w+", text.lower().replace("i\u0307", "i")))


class RAGService:
    def split(self, text):
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=token_count,
        )
        parts = PAGE.split(text)
        yield from splitter.split_text(parts[0])
        for page, body in zip(parts[1::2], parts[2::2]):
            for piece in splitter.split_text(body):
                yield f"--- Sayfa {page} ---\n{piece}"

    async def _generate_embeddings_batch(self, texts):
        if not settings.GEMINI_API_KEY or settings.GEMINI_API_KEY == "test-key":
            return [None] * len(texts)
        vectors = []
        for start in range(0, len(texts), 64):
            batch = texts[start : start + 64]
            try:
                result = await gemini_service._require_client().aio.models.embed_content(
                    model=settings.EMBEDDING_MODEL,
                    contents=batch,
                    config=types.EmbedContentConfig(
                        output_dimensionality=settings.VECTOR_DIMENSIONS
                    ),
                )
                values = [item.values for item in result.embeddings]
                if len(values) != len(batch) or any(
                    len(v) != settings.VECTOR_DIMENSIONS for v in values
                ):
                    raise ValueError("Unexpected embedding shape")
                vectors.extend(values)
            except Exception as exc:
                log.warning("Embedding unavailable (%s), using text ranking", type(exc).__name__)
                return [None] * len(texts)
        return vectors

    async def index(self, document, db):
        pieces = list(self.split(document.extracted_text))
        vectors = await self._generate_embeddings_batch(pieces)
        db.add_all(
            [
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=i,
                    content=text,
                    token_count=token_count(text),
                    embedding=vector,
                )
                for i, (text, vector) in enumerate(zip(pieces, vectors, strict=True))
            ]
        )
        await db.flush()

    async def context(self, document, query, db):
        if not settings.ENABLE_RAG:
            return document.extracted_text
        stmt = select(DocumentChunk).where(DocumentChunk.document_id == document.id)
        if await db.scalar(stmt.with_only_columns(DocumentChunk.id).limit(1)) is None:
            await self.index(document, db)
        (vector,) = await self._generate_embeddings_batch([query])
        limit = settings.TOP_K_RESULTS
        valid = vector is not None and np.linalg.norm(vector) > 0
        if valid:
            if db.get_bind().dialect.name == "sqlite":
                # Legacy SQLite JSON columns may store JSON null instead of SQL NULL.
                missing = [row for row in await db.scalars(stmt) if row.embedding is None]
            else:
                missing = list(await db.scalars(stmt.where(DocumentChunk.embedding.is_(None))))
            if missing:
                vectors = await self._generate_embeddings_batch([c.content for c in missing])
                for row, value in zip(missing, vectors, strict=True):
                    row.embedding = value
                await db.flush()
        selected = []
        if valid and db.get_bind().dialect.name == "postgresql":
            distance = DocumentChunk.embedding.cosine_distance(vector)
            ranked = (
                stmt.where(
                    DocumentChunk.embedding.is_not(None),
                    distance <= 1 - settings.SIMILARITY_THRESHOLD,
                )
                .order_by(distance)
                .limit(limit)
            )
            selected = list(await db.scalars(ranked))
        if not selected:
            chunks = list(await db.scalars(stmt.order_by(DocumentChunk.chunk_index)))
            if valid and db.get_bind().dialect.name == "sqlite":
                scores = []
                for chunk in chunks:
                    v = chunk.embedding
                    if v is None or not np.linalg.norm(v):
                        continue
                    score = np.dot(vector, v) / (np.linalg.norm(vector) * np.linalg.norm(v))
                    if score >= settings.SIMILARITY_THRESHOLD:
                        scores.append((score, chunk))
                selected = [c for _, c in sorted(scores, key=lambda x: -x[0])[:limit]]
            if not selected:
                words = terms(query)
                ranked = [(sum((words & terms(c.content)).values()), c) for c in chunks]
                selected = [c for n, c in sorted(ranked, key=lambda x: -x[0])[:limit] if n]
        return "\n\n".join(c.content for c in selected) or document.extracted_text


rag_service = RAGService()
