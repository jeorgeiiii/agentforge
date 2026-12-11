"""least privilege: API keys limited to MCP run / read and one workspace; MCP sign-in tokens with scopes

Revision ID: f1b6d8e3c4a2
Revises: e9a3c7b5d2f8
Create Date: 2026-11-20 12:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'f1b6d8e3c4a2'
down_revision: Union[str, None] = 'e9a3c7b5d2f8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table('api_keys') as batch:
        batch.add_column(sa.Column('scope', sa.String(length=10), nullable=False, server_default='full'))
        batch.add_column(sa.Column('workspace_id', sa.Integer(), nullable=True))
        batch.create_foreign_key('fk_api_keys_workspace_id', 'workspaces', ['workspace_id'], ['id'], ondelete='CASCADE')
    op.add_column('mcp_oauth_tokens', sa.Column('scope', sa.String(length=100), nullable=False,
                                                server_default='mcp:run mcp:read'))


def downgrade() -> None:
    op.drop_column('mcp_oauth_tokens', 'scope')
    with op.batch_alter_table('api_keys') as batch:
        batch.drop_constraint('fk_api_keys_workspace_id', type_='foreignkey')
        batch.drop_column('workspace_id')
        batch.drop_column('scope')
