"""ontology (slice 3a): one business model per workspace, draft and published versions

Nothing is copied here: a workspace's ontology is created on first use from the standard concepts plus the concept
mappings already in its data dictionaries (services/ontology.py ensure_for_workspace), which stay valid until then.

Revision ID: e3a7c0f4b6d2
Revises: d2f6b9e3a5c1
Create Date: 2026-11-15 13:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'e3a7c0f4b6d2'
down_revision: Union[str, None] = 'd2f6b9e3a5c1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')
TS = sa.DateTime(timezone=True)


def _user(name):
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)


def upgrade() -> None:
    op.create_table(
        'ontologies',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False,
                  unique=True),
        sa.Column('draft', JSON, nullable=False),
        sa.Column('published_version', sa.Integer(), nullable=True),
        _user('updated_by'),
        sa.Column('created_at', TS, nullable=False),
        sa.Column('updated_at', TS, nullable=False),
    )
    op.create_table(
        'ontology_versions',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('ontology_id', sa.Integer(), sa.ForeignKey('ontologies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('definition', JSON, nullable=False),
        sa.Column('note', sa.String(200), nullable=False, server_default=''),
        _user('created_by'),
        sa.Column('created_at', TS, nullable=False),
        sa.UniqueConstraint('ontology_id', 'version', name='uq_ontology_version'),
    )
    op.create_index('ix_ontology_versions_ontology_id', 'ontology_versions', ['ontology_id'])


def downgrade() -> None:
    op.drop_index('ix_ontology_versions_ontology_id', table_name='ontology_versions')
    op.drop_table('ontology_versions')
    op.drop_table('ontologies')
