"""contact preferences (consent / opt-out)

Revision ID: f6b1d4e83a25
Revises: e5a9c3d72f14
Create Date: 2026-11-13 19:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'f6b1d4e83a25'
down_revision: Union[str, None] = 'e5a9c3d72f14'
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
    op.create_table('contact_preferences',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('workspace_id', sa.Integer(), nullable=False),
    sa.Column('contact_hash', sa.String(length=64), nullable=False),
    sa.Column('contact_hint', sa.String(length=100), nullable=False),
    sa.Column('channel', sa.String(length=20), nullable=False),
    sa.Column('purpose', sa.String(length=20), nullable=False),
    sa.Column('status', sa.String(length=15), nullable=False),
    sa.Column('source', sa.String(length=200), nullable=False),
    sa.Column('note', sa.Text(), nullable=False),
    sa.Column('updated_by', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['updated_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('workspace_id', 'contact_hash', 'channel', 'purpose', name='uq_contact_pref')
    )
    with op.batch_alter_table('contact_preferences', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_contact_preferences_workspace_id'), ['workspace_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_contact_preferences_contact_hash'), ['contact_hash'], unique=False)
    _lock_for_supabase('contact_preferences')


def downgrade() -> None:
    with op.batch_alter_table('contact_preferences', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_contact_preferences_contact_hash'))
        batch_op.drop_index(batch_op.f('ix_contact_preferences_workspace_id'))
    op.drop_table('contact_preferences')
