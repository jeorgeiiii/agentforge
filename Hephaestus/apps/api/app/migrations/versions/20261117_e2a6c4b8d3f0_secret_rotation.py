"""when each secret last changed, for rotation reminders (platform gap 3)

Revision ID: e2a6c4b8d3f0
Revises: d9f5b3a7c2e1
Create Date: 2026-11-17 19:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'e2a6c4b8d3f0'
down_revision: Union[str, None] = 'd9f5b3a7c2e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('data_sources', sa.Column('secrets_changed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('credentials', sa.Column('secret_changed_at', sa.DateTime(timezone=True), nullable=True))
    # existing secrets: count from when they were saved
    op.execute("UPDATE data_sources SET secrets_changed_at = created_at WHERE secrets_changed_at IS NULL")
    op.execute("UPDATE credentials SET secret_changed_at = created_at WHERE secret_changed_at IS NULL")


def downgrade() -> None:
    op.drop_column('credentials', 'secret_changed_at')
    op.drop_column('data_sources', 'secrets_changed_at')
