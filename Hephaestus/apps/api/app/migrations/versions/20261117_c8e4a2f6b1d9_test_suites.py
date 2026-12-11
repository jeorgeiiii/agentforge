"""auto test questions (step 4): generated test suites and their graded runs

Revision ID: c8e4a2f6b1d9
Revises: b7d3f9a1c4e5
Create Date: 2026-11-17 16:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'c8e4a2f6b1d9'
down_revision: Union[str, None] = 'b7d3f9a1c4e5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')
TS = sa.DateTime(timezone=True)


def _user(name):
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)


def upgrade() -> None:
    op.create_table(
        'test_suites',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('ontology_version', sa.Integer(), nullable=True),
        sa.Column('budget', sa.Integer(), nullable=False),
        sa.Column('questions', JSON, nullable=False),
        _user('created_by'),
        sa.Column('created_at', TS, nullable=False),
    )
    op.create_index('ix_test_suites_workspace_id', 'test_suites', ['workspace_id'])
    op.create_table(
        'test_runs',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('suite_id', sa.Integer(), sa.ForeignKey('test_suites.id', ondelete='CASCADE'), nullable=False),
        sa.Column('graph_id', sa.Integer(), sa.ForeignKey('graphs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('results', JSON, nullable=False),
        _user('created_by'),
        sa.Column('created_at', TS, nullable=False),
    )
    op.create_index('ix_test_runs_suite_id', 'test_runs', ['suite_id'])


def downgrade() -> None:
    op.drop_index('ix_test_runs_suite_id', table_name='test_runs')
    op.drop_table('test_runs')
    op.drop_index('ix_test_suites_workspace_id', table_name='test_suites')
    op.drop_table('test_suites')
