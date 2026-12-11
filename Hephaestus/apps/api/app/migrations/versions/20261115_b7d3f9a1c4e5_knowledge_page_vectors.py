"""knowledge page vectors (Knowledge slice 2): each approved page version keeps its meaning vector

Revision ID: b7d3f9a1c4e5
Revises: a6c2e8f0b3d4
Create Date: 2026-11-15 20:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'b7d3f9a1c4e5'
down_revision: Union[str, None] = 'a6c2e8f0b3d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    op.add_column('knowledge_page_versions', sa.Column('embedding', JSON, nullable=True))


def downgrade() -> None:
    op.drop_column('knowledge_page_versions', 'embedding')
