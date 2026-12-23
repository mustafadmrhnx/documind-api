"""Reconcile databases marked 438b8db96b4b before the document changes ran."""

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from alembic import op

revision = "0004_repair_partial_schema"
down_revision = "438b8db96b4b"


def upgrade():
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if "owner_id" not in {c["name"] for c in inspector.get_columns("documents")}:
        with op.batch_alter_table("documents") as batch:
            batch.add_column(sa.Column("owner_id", sa.Integer()))
            batch.create_index("ix_documents_owner_id", ["owner_id"])
            batch.create_foreign_key(
                "fk_documents_owner", "users", ["owner_id"], ["id"], ondelete="SET NULL"
            )
    postgres = conn.dialect.name == "postgresql"
    if postgres:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    if not inspector.has_table("document_chunks"):
        op.create_table(
            "document_chunks",
            sa.Column("id", sa.Integer(), primary_key=True, index=True),
            sa.Column(
                "document_id",
                sa.Integer(),
                sa.ForeignKey("documents.id", ondelete="CASCADE"),
                nullable=False,
                index=True,
            ),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("token_count", sa.Integer(), nullable=False),
            sa.Column("embedding", Vector(768) if postgres else sa.JSON()),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index(
            "ix_document_chunks_doc_idx", "document_chunks", ["document_id", "chunk_index"]
        )
    if postgres:
        op.execute(
            "CREATE INDEX IF NOT EXISTS ix_document_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade():
    # The repaired schema is exactly the intended parent schema.
    pass
