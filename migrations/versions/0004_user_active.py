"""Add user account active status.

Revision ID: 0004_user_active
Revises: 0003_password_reset
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_user_active"
down_revision = "0003_password_reset"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.alter_column("users", "is_active", server_default=None)

def downgrade():
    op.drop_column("users", "is_active")
