"""platform settings (product modules switched by the super admin)

Revision ID: a7c4e2b9d151
Revises: f6b1d4e83a25
Create Date: 2026-11-13 21:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'a7c4e2b9d151'
down_revision: Union[str, None] = 'f6b1d4e83a25'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _lock_for_supabase(table: str) -> None:
    """Same lock as 9c4e1a7b2d30: row level security on, no rights for Supabase's public roles (Postgres only)."""
    bind = op.get_bind()
    if bind.dialect.name != 'postgresql':
        return
    bind.execute(sa.text(f'alter table public."{table}" enable row level security'))
    for (role,) in bind.execute(sa.text("select rolname from pg_roles where rolname in ('anon', 'authenticated')")):
        bind.execute(sa.text(f'revoke all on table public."{table}" from "{role}"'))


def upgrade() -> None:
    op.create_table('platform_settings',
    sa.Column('key', sa.String(length=100), nullable=False),
    sa.Column('value', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('updated_by', sa.Integer(), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('key')
    )
    _lock_for_supabase('platform_settings')


def downgrade() -> None:
    op.drop_table('platform_settings')
