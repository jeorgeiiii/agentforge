"""data stores (slice 2): provisioned PostgreSQL schemas and DuckDB files in the data_sources registry

Revision ID: d2f6b9e3a5c1
Revises: c1e5a8d2f4b9
Create Date: 2026-11-15 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'd2f6b9e3a5c1'
down_revision: Union[str, None] = 'c1e5a8d2f4b9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('data_sources') as batch:
        batch.add_column(sa.Column('mode', sa.String(20), nullable=False, server_default='connected'))
        batch.add_column(sa.Column('store_ref', sa.String(300), nullable=True))
        batch.add_column(sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('data_sources') as batch:
        batch.drop_column('deleted_at')
        batch.drop_column('store_ref')
        batch.drop_column('mode')
