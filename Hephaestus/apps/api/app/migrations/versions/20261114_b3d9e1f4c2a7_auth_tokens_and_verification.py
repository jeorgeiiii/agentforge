"""accounts: one-time email tokens (password reset, email verification) and email_verified_at

Revision ID: b3d9e1f4c2a7
Revises: a7c4e2b9d151
Create Date: 2026-11-14 02:00:00

Existing users are marked verified (their accounts were created before verification existed).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'b3d9e1f4c2a7'
down_revision: Union[str, None] = 'a7c4e2b9d151'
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
    with op.batch_alter_table('users') as batch:
        batch.add_column(sa.Column('email_verified_at', sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column('password_changed_at', sa.DateTime(timezone=True), nullable=True))
    op.execute(sa.text('update users set email_verified_at = created_at where email_verified_at is null'))

    op.create_table('auth_tokens',
    sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('purpose', sa.String(length=20), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_auth_tokens_user_id'), 'auth_tokens', ['user_id'], unique=False)
    op.create_index(op.f('ix_auth_tokens_token_hash'), 'auth_tokens', ['token_hash'], unique=True)
    _lock_for_supabase('auth_tokens')


def downgrade() -> None:
    op.drop_index(op.f('ix_auth_tokens_token_hash'), table_name='auth_tokens')
    op.drop_index(op.f('ix_auth_tokens_user_id'), table_name='auth_tokens')
    op.drop_table('auth_tokens')
    with op.batch_alter_table('users') as batch:
        batch.drop_column('password_changed_at')
        batch.drop_column('email_verified_at')
