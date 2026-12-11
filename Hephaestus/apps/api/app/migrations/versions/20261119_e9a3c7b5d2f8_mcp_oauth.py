"""mcp_oauth_clients + mcp_oauth_tokens: OAuth sign-in to Hephaestus's MCP endpoint (Claude Desktop, claude.ai ...)

Revision ID: e9a3c7b5d2f8
Revises: d4e8b2f6a1c9
Create Date: 2026-11-19 21:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'e9a3c7b5d2f8'
down_revision: Union[str, None] = 'd4e8b2f6a1c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    op.create_table(
        'mcp_oauth_clients',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('client_name', sa.String(length=200), nullable=False),
        sa.Column('redirect_uris', JSON, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_mcp_oauth_clients_client_id', 'mcp_oauth_clients', ['client_id'], unique=True)
    op.create_table(
        'mcp_oauth_tokens',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('kind', sa.String(length=10), nullable=False),
        sa.Column('token_hash', sa.String(length=64), nullable=False),
        sa.Column('client_id', sa.String(length=64), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('redirect_uri', sa.String(length=500), nullable=True),
        sa.Column('code_challenge', sa.String(length=128), nullable=True),
        sa.Column('resource', sa.String(length=500), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_mcp_oauth_tokens_token_hash', 'mcp_oauth_tokens', ['token_hash'], unique=True)
    op.create_index('ix_mcp_oauth_tokens_client_id', 'mcp_oauth_tokens', ['client_id'])
    op.create_index('ix_mcp_oauth_tokens_user_id', 'mcp_oauth_tokens', ['user_id'])
    op.create_index('ix_mcp_oauth_tokens_workspace_id', 'mcp_oauth_tokens', ['workspace_id'])


def downgrade() -> None:
    op.drop_table('mcp_oauth_tokens')
    op.drop_table('mcp_oauth_clients')
