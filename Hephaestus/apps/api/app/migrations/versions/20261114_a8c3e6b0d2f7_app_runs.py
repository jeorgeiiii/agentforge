"""runs.started_by: who started a run from an app (PRD A-01 slice 2)

Revision ID: a8c3e6b0d2f7
Revises: f7b2d5a9c1e6
Create Date: 2026-11-14 22:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a8c3e6b0d2f7'
down_revision: Union[str, None] = 'f7b2d5a9c1e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('runs') as batch:
        batch.add_column(sa.Column('started_by', sa.Integer(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('runs') as batch:
        batch.drop_column('started_by')
