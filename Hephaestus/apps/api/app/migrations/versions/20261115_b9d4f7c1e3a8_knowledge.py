"""knowledge (PRD B-11): knowledge bases, pages with versions, documents and chunks

Revision ID: b9d4f7c1e3a8
Revises: a8c3e6b0d2f7
Create Date: 2026-11-15 10:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'b9d4f7c1e3a8'
down_revision: Union[str, None] = 'a8c3e6b0d2f7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON = sa.JSON().with_variant(postgresql.JSONB(), 'postgresql')
TS = sa.DateTime(timezone=True)


def _user(name):
    return sa.Column(name, sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True)


def upgrade() -> None:
    op.create_table(
        'knowledge_bases',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.Integer(), sa.ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('sensitive', sa.Boolean(), nullable=False, server_default=sa.text('false')),
        _user('created_by'),
        sa.Column('created_at', TS, nullable=False),
        sa.Column('updated_at', TS, nullable=False),
        sa.Column('deleted_at', TS, nullable=True),
    )
    op.create_index('ix_knowledge_bases_workspace_id', 'knowledge_bases', ['workspace_id'])
    op.create_table(
        'knowledge_pages',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('kb_id', sa.Integer(), sa.ForeignKey('knowledge_bases.id', ondelete='CASCADE'), nullable=False),
        sa.Column('slug', sa.String(120), nullable=False),
        sa.Column('type', sa.String(60), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('meta', JSON, nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('approved_version', sa.Integer(), nullable=True),
        sa.Column('approved_title', sa.String(200), nullable=True),
        sa.Column('approved_type', sa.String(60), nullable=True),
        sa.Column('approved_body', sa.Text(), nullable=True),
        sa.Column('approved_meta', JSON, nullable=True),
        _user('approved_by'),
        sa.Column('approved_at', TS, nullable=True),
        _user('updated_by'),
        sa.Column('updated_at', TS, nullable=False),
        sa.UniqueConstraint('kb_id', 'slug', name='uq_knowledge_page_slug'),
    )
    op.create_index('ix_knowledge_pages_kb_id', 'knowledge_pages', ['kb_id'])
    op.create_table(
        'knowledge_page_versions',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('page_id', sa.Integer(), sa.ForeignKey('knowledge_pages.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('type', sa.String(60), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('meta', JSON, nullable=False),
        _user('created_by'),
        sa.Column('created_at', TS, nullable=False),
        sa.UniqueConstraint('page_id', 'version', name='uq_knowledge_page_version'),
    )
    op.create_index('ix_knowledge_page_versions_page_id', 'knowledge_page_versions', ['page_id'])
    op.create_table(
        'knowledge_documents',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('kb_id', sa.Integer(), sa.ForeignKey('knowledge_bases.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_id', sa.String(64), nullable=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('pages', sa.Integer(), nullable=False),
        sa.Column('chunks', sa.Integer(), nullable=False),
        sa.Column('warnings', JSON, nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
        _user('created_by'),
        sa.Column('created_at', TS, nullable=False),
    )
    op.create_index('ix_knowledge_documents_kb_id', 'knowledge_documents', ['kb_id'])
    op.create_table(
        'knowledge_chunks',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('kb_id', sa.Integer(), sa.ForeignKey('knowledge_bases.id', ondelete='CASCADE'), nullable=False),
        sa.Column('document_id', sa.Integer(), sa.ForeignKey('knowledge_documents.id', ondelete='CASCADE'),
                  nullable=False),
        sa.Column('page_no', sa.Integer(), nullable=False),
        sa.Column('ordinal', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('embedding', JSON, nullable=False),
    )
    op.create_index('ix_knowledge_chunks_kb_id', 'knowledge_chunks', ['kb_id'])
    op.create_index('ix_knowledge_chunks_document_id', 'knowledge_chunks', ['document_id'])


def downgrade() -> None:
    op.drop_table('knowledge_chunks')
    op.drop_table('knowledge_documents')
    op.drop_table('knowledge_page_versions')
    op.drop_table('knowledge_pages')
    op.drop_table('knowledge_bases')
