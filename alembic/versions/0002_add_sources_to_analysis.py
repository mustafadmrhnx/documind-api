"""add sources_json to analysis_records

Revision ID: 0002_add_sources_to_analysis
Revises: 0001_initial_schema
Create Date: 2026-12-03 21:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_add_sources_to_analysis"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("analysis_records", sa.Column("sources_json", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("analysis_records", "sources_json")
