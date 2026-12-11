"""oauth_states.encrypted_config: the "OAuth2 API" settings of any service, until its sign-in finishes

Revision ID: d4e8b2f6a1c9
Revises: c7f2a9d1e5b3
Create Date: 2026-11-19 20:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd4e8b2f6a1c9'
down_revision: Union[str, None] = 'c7f2a9d1e5b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('oauth_states', sa.Column('encrypted_config', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('oauth_states', 'encrypted_config')
