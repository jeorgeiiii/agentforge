"""record changes (Update records) + data source write login

Revision ID: e5a9c3d72f14
Revises: d4f2a8c61b90
Create Date: 2026-11-13 18:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'e5a9c3d72f14'
down_revision: Union[str, None] = 'd4f2a8c61b90'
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
    with op.batch_alter_table('data_sources', schema=None) as batch_op:
        batch_op.add_column(sa.Column('encrypted_write_url', sa.Text(), nullable=True))
    op.create_table('record_changes',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('workspace_id', sa.Integer(), nullable=False),
    sa.Column('data_source_id', sa.Integer(), nullable=True),
    sa.Column('run_id', sa.Integer(), nullable=True),
    sa.Column('idempotency_key', sa.String(length=300), nullable=False),
    sa.Column('status', sa.String(length=10), nullable=False),
    sa.Column('table_name', sa.String(length=200), nullable=False),
    sa.Column('operation', sa.String(length=10), nullable=False),
    sa.Column('record_key', sa.String(length=300), nullable=False),
    sa.Column('before', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('after', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=True),
    sa.Column('approved_by', sa.Integer(), nullable=True),
    sa.Column('error', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('applied_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['data_source_id'], ['data_sources.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['run_id'], ['runs.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['workspace_id'], ['workspaces.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('idempotency_key')
    )
    with op.batch_alter_table('record_changes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_record_changes_workspace_id'), ['workspace_id'], unique=False)
    _lock_for_supabase('record_changes')


def downgrade() -> None:
    with op.batch_alter_table('record_changes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_record_changes_workspace_id'))
    op.drop_table('record_changes')
    with op.batch_alter_table('data_sources', schema=None) as batch_op:
        batch_op.drop_column('encrypted_write_url')
