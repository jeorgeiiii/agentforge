"""AI calls outside workflow runs (editor assistant, AI proposals): tokens per workspace (platform gaps 4 + 5)

Revision ID: f3b7d5c9e4a1
Revises: e2a6c4b8d3f0
Create Date: 2026-11-17 20:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'f3b7d5c9e4a1'
down_revision: Union[str, None] = 'e2a6c4b8d3f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'ai_usage',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('source', sa.String(40), nullable=False),
        sa.Column('model', sa.String(200), nullable=False, server_default=''),
        sa.Column('input_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('output_tokens', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_ai_usage_workspace_created', 'ai_usage', ['workspace_id', 'created_at'])


def downgrade() -> None:
    op.drop_index('ix_ai_usage_workspace_created', table_name='ai_usage')
    op.drop_table('ai_usage')
