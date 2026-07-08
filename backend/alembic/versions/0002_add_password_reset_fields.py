"""Add password reset fields to users table

Revision ID: 0002
Revises: 0001
Create Date: 2026-03-16

"""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def _get_column_names(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {column['name'] for column in inspector.get_columns(table_name)}


def upgrade() -> None:
    existing_columns = _get_column_names('users')

    if 'password_reset_token' not in existing_columns:
        op.add_column(
            'users',
            sa.Column('password_reset_token', sa.String(255), nullable=True)
        )

    if 'password_reset_token_expires' not in existing_columns:
        op.add_column(
            'users',
            sa.Column('password_reset_token_expires', sa.DateTime(), nullable=True)
        )


def downgrade() -> None:
    existing_columns = _get_column_names('users')

    if 'password_reset_token_expires' in existing_columns:
        op.drop_column('users', 'password_reset_token_expires')
    if 'password_reset_token' in existing_columns:
        op.drop_column('users', 'password_reset_token')
