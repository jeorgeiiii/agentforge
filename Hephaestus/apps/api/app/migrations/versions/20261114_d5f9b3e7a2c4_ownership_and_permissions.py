"""ownership, visibility and sharing (PRD V-01 to V-08); roles as data (I-01, I-02)

Revision ID: d5f9b3e7a2c4
Revises: c4e8a2d6f1b3
Create Date: 2026-11-14 15:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = 'd5f9b3e7a2c4'
down_revision: Union[str, None] = 'c4e8a2d6f1b3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('graphs') as batch:
        batch.add_column(sa.Column('owner_id', sa.Integer(), nullable=True))
        batch.add_column(sa.Column('visibility', sa.String(20), nullable=False, server_default='workspace'))
        batch.create_foreign_key('fk_graphs_owner_id', 'users', ['owner_id'], ['id'], ondelete='SET NULL')
        batch.create_index('ix_graphs_owner_id', ['owner_id'])
    # Existing agents: the person who saved version 1 becomes the owner.
    op.execute(
        "UPDATE graphs SET owner_id = (SELECT v.created_by FROM graph_versions v "
        "WHERE v.graph_id = graphs.id AND v.created_by IS NOT NULL ORDER BY v.version LIMIT 1)"
    )
    with op.batch_alter_table('workspaces') as batch:
        batch.add_column(sa.Column('role_permissions', sa.JSON().with_variant(postgresql.JSONB(), 'postgresql'),
                                   nullable=True))
    op.create_table(
        'graph_shares',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('graph_id', sa.Integer(), sa.ForeignKey('graphs.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('access', sa.String(10), nullable=False),
        sa.Column('created_by', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('graph_id', 'user_id', name='uq_graph_share'),
    )
    op.create_index('ix_graph_shares_graph_id', 'graph_shares', ['graph_id'])
    op.create_index('ix_graph_shares_user_id', 'graph_shares', ['user_id'])


def downgrade() -> None:
    op.drop_table('graph_shares')
    with op.batch_alter_table('workspaces') as batch:
        batch.drop_column('role_permissions')
    with op.batch_alter_table('graphs') as batch:
        batch.drop_index('ix_graphs_owner_id')
        batch.drop_constraint('fk_graphs_owner_id', type_='foreignkey')
        batch.drop_column('visibility')
        batch.drop_column('owner_id')
