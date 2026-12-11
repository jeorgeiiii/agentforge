"""data sources reached through an SSH bastion (platform gap 1)

Revision ID: d9f5b3a7c2e1
Revises: c8e4a2f6b1d9
Create Date: 2026-11-17 18:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd9f5b3a7c2e1'
down_revision: Union[str, None] = 'c8e4a2f6b1d9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('data_sources', sa.Column('encrypted_ssh', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('data_sources', 'encrypted_ssh')
