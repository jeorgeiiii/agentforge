"""app builder (PRD A-01, A-07): apps, app_versions, app_shares

Revision ID: f7b2d5a9c1e6
Revises: e6a1c4f8b3d5
Create Date: 2026-11-14 20:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'f7b2d5a9c1e6'
down_revision: Union[str, None] = 'e6a1c4f8b3d5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')


def upgrade() -> None:
    op.create_table(
        'apps',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('slug', sa.String(60), nullable=False),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('visibility', sa.String(20), nullable=False, server_default='workspace'),
        sa.Column('draft', JSON, nullable=False),
        sa.Column('theme', JSON, nullable=True),
        sa.Column('published_version', sa.Integer(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('workspace_id', 'slug', name='uq_app_slug'),
    )
    op.create_index('ix_apps_workspace_id', 'apps', ['workspace_id'])
    op.create_index('ix_apps_owner_id', 'apps', ['owner_id'])
    op.create_table(
        'app_versions',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('app_id', sa.Integer(), sa.ForeignKey('apps.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('definition', JSON, nullable=False),
        sa.Column('theme', JSON, nullable=True),
        sa.Column('created_by', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('app_id', 'version', name='uq_app_version'),
    )
    op.create_index('ix_app_versions_app_id', 'app_versions', ['app_id'])
    op.create_table(
        'app_shares',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('app_id', sa.Integer(), sa.ForeignKey('apps.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('access', sa.String(10), nullable=False),
        sa.Column('created_by', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('app_id', 'user_id', name='uq_app_share'),
    )
    op.create_index('ix_app_shares_app_id', 'app_shares', ['app_id'])
    op.create_index('ix_app_shares_user_id', 'app_shares', ['user_id'])


def downgrade() -> None:
    op.drop_table('app_shares')
    op.drop_table('app_versions')
    op.drop_table('apps')
