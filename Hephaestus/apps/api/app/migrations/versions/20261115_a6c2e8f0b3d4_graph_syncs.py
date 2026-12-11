"""graph syncs (HelixDB slice): the state of each workspace's copy in HelixDB

Revision ID: a6c2e8f0b3d4
Revises: f4b8d1a5c7e3
Create Date: 2026-11-15 16:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'a6c2e8f0b3d4'
down_revision: Union[str, None] = 'f4b8d1a5c7e3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')
TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table(
        'graph_syncs',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False,
                  unique=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='idle'),
        sa.Column('started_at', TS, nullable=True),
        sa.Column('finished_at', TS, nullable=True),
        sa.Column('counts', JSON, nullable=False),
        sa.Column('capped', JSON, nullable=False),
        sa.Column('failed', JSON, nullable=False),
        sa.Column('mask_prints', JSON, nullable=False),
        sa.Column('links', JSON, nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table('graph_syncs')
