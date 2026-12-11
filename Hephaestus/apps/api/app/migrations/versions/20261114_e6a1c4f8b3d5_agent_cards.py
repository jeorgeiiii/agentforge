"""agent cards (PRD R-05): graphs.card

Revision ID: e6a1c4f8b3d5
Revises: d5f9b3e7a2c4
Create Date: 2026-11-14 18:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'e6a1c4f8b3d5'
down_revision: Union[str, None] = 'd5f9b3e7a2c4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('graphs') as batch:
        batch.add_column(sa.Column('card', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('graphs') as batch:
        batch.drop_column('card')
