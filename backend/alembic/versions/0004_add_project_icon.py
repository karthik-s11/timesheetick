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


def upgrade() -> None:
    # Add description column to projects (if not exists)
    try:
        op.add_column('projects', sa.Column('description', sa.Text(), nullable=True))
    except:
        pass
    # Add icon column to projects (if not exists)
    try:
        op.add_column('projects', sa.Column('icon', sa.Text(), nullable=True))
    except:
        pass


def downgrade() -> None:
    # Remove icon column from projects
    op.drop_column('projects', 'icon')
    # Remove description column from projects
    op.drop_column('projects', 'description')
