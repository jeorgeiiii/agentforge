"""knowledge documents need review: approved_at and approved_by

Documents already in the table stay unapproved: a reviewer approves them once.

Revision ID: c1e5a8d2f4b9
Revises: b9d4f7c1e3a8
Create Date: 2026-11-15 11:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'c1e5a8d2f4b9'
down_revision: Union[str, None] = 'b9d4f7c1e3a8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('knowledge_documents') as batch:
        batch.add_column(sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column('approved_by', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_knowledge_documents_approved_by', 'users', ['approved_by'], ['id'],
                                 ondelete='SET NULL')


def downgrade() -> None:
    with op.batch_alter_table('knowledge_documents') as batch:
        batch.drop_constraint('fk_knowledge_documents_approved_by', type_='foreignkey')
        batch.drop_column('approved_by')
        batch.drop_column('approved_at')
