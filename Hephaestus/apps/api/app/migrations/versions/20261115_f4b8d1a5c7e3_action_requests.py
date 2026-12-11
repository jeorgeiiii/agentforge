"""action requests (ontology slice 3b): actions waiting for an approver

Revision ID: f4b8d1a5c7e3
Revises: e3a7c0f4b6d2
Create Date: 2026-11-15 14:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'f4b8d1a5c7e3'
down_revision: Union[str, None] = 'e3a7c0f4b6d2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')
TS = sa.DateTime(timezone=True)


def _user(name):
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)


def upgrade() -> None:
    op.create_table(
        'action_requests',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('app_id', sa.Integer(), sa.ForeignKey('apps.id', ondelete='SET NULL'), nullable=True),
        sa.Column('object_type', sa.String(63), nullable=False),
        sa.Column('action', sa.String(63), nullable=False),
        sa.Column('label', sa.String(200), nullable=False, server_default=''),
        sa.Column('record_key', sa.String(300), nullable=True),
        sa.Column('inputs', JSON, nullable=False),
        sa.Column('preview', JSON, nullable=False),
        sa.Column('status', sa.String(10), nullable=False, server_default='pending'),
        _user('requested_by'),
        _user('decided_by'),
        sa.Column('decided_at', TS, nullable=True),
        sa.Column('reason', sa.Text(), nullable=False, server_default=''),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('task_id', sa.Integer(), sa.ForeignKey('tasks.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', TS, nullable=False),
    )
    op.create_index('ix_action_requests_workspace_id', 'action_requests', ['workspace_id'])


def downgrade() -> None:
    op.drop_index('ix_action_requests_workspace_id', table_name='action_requests')
    op.drop_table('action_requests')
