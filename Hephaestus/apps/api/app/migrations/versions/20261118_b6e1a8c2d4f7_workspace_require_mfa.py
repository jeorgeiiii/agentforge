"""workspaces can require two-step sign-in for every member

Revision ID: b6e1a8c2d4f7
Revises: a5d9f7b1c6e2
Create Date: 2026-11-18 10:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'b6e1a8c2d4f7'
down_revision: Union[str, None] = 'a5d9f7b1c6e2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('workspaces', sa.Column('require_mfa', sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    op.drop_column('workspaces', 'require_mfa')
