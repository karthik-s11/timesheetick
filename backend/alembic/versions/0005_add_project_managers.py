"""Add project_managers table for multiple project managers

Revision ID: 0005_add_project_managers
Revises: 0004_add_project_icon
Create Date: 2026-06-03

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0005_add_project_managers'
down_revision = '0004_add_project_icon'
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create project_managers junction table (if not exists)
    try:
        op.create_table(
            'project_managers',
            sa.Column('project_id', sa.BigInteger(), nullable=False),
            sa.Column('user_id', sa.BigInteger(), nullable=False),
            sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ),
            sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
            sa.PrimaryKeyConstraint('project_id', 'user_id')
        )
    except:
        pass
    
    # Migrate existing manager_id values to project_managers table
    # This ensures backward compatibility
    try:
        op.execute("""
            INSERT INTO project_managers (project_id, user_id)
            SELECT id, manager_id FROM projects
            WHERE manager_id IS NOT NULL
            ON CONFLICT (project_id, user_id) DO NOTHING;
        """)
    except:
        pass


def downgrade() -> None:
    # Drop project_managers table
    op.drop_table('project_managers')
