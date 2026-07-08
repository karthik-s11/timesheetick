"""Add description and icon fields to projects table

Revision ID: 0004_add_project_icon
Revises: 0003
Create Date: 2026-06-03

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0004_add_project_icon'
down_revision = '0003'
branch_labels = None
depends_on = None


def _get_column_names(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {column['name'] for column in inspector.get_columns(table_name)}


def upgrade() -> None:
    existing_columns = _get_column_names('projects')

    if 'description' not in existing_columns:
        op.add_column('projects', sa.Column('description', sa.Text(), nullable=True))
    if 'icon' not in existing_columns:
        op.add_column('projects', sa.Column('icon', sa.Text(), nullable=True))


def downgrade() -> None:
    existing_columns = _get_column_names('projects')

    if 'icon' in existing_columns:
        op.drop_column('projects', 'icon')
    if 'description' in existing_columns:
        op.drop_column('projects', 'description')
