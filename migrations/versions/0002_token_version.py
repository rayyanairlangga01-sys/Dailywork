"""Add token version for revocable sessions.

Revision ID: 0002_token_version
Revises: 0001_initial
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_token_version"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("users", sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"))
    op.alter_column("users", "token_version", server_default=None)

def downgrade():
    op.drop_column("users", "token_version")
