"""kill switch (PRD R-12): graphs.paused_at and workspaces.agents_paused_at

Revision ID: c4e8a2d6f1b3
Revises: b3d9e1f4c2a7
Create Date: 2026-11-14 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c4e8a2d6f1b3'
down_revision: Union[str, None] = 'b3d9e1f4c2a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('graphs') as batch:
        batch.add_column(sa.Column('paused_at', sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table('workspaces') as batch:
        batch.add_column(sa.Column('agents_paused_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('workspaces') as batch:
        batch.drop_column('agents_paused_at')
    with op.batch_alter_table('graphs') as batch:
        batch.drop_column('paused_at')
