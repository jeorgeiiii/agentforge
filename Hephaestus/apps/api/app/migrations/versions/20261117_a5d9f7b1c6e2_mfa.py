"""two-step sign-in with an authenticator app (platform gap 7)

Revision ID: a5d9f7b1c6e2
Revises: f3b7d5c9e4a1
Create Date: 2026-11-17 21:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'a5d9f7b1c6e2'
down_revision: Union[str, None] = 'f3b7d5c9e4a1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    op.add_column('users', sa.Column('mfa_secret', sa.Text(), nullable=True))
    op.add_column('users', sa.Column('mfa_pending_secret', sa.Text(), nullable=True))
    op.add_column('users', sa.Column('mfa_enabled_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('users', sa.Column('mfa_recovery', JSON, nullable=True))
    op.add_column('users', sa.Column('mfa_last_step', sa.BigInteger(), nullable=True))


def downgrade() -> None:
    for column in ('mfa_last_step', 'mfa_recovery', 'mfa_enabled_at', 'mfa_pending_secret', 'mfa_secret'):
        op.drop_column('users', column)
