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


def _get_table_names() -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return set(inspector.get_table_names())


def _get_column_names(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {column['name'] for column in inspector.get_columns(table_name)}


def upgrade() -> None:
    existing_tables = _get_table_names()

    if 'project_managers' not in existing_tables:
        op.create_table(
            'project_managers',
            sa.Column('project_id', sa.BigInteger(), nullable=False),
            sa.Column('user_id', sa.BigInteger(), nullable=False),
            sa.ForeignKeyConstraint(['project_id'], ['projects.id']),
            sa.ForeignKeyConstraint(['user_id'], ['users.id']),
            sa.PrimaryKeyConstraint('project_id', 'user_id')
        )

    project_columns = _get_column_names('projects')
    if 'manager_id' in project_columns:
        op.execute("""
            INSERT INTO project_managers (project_id, user_id)
            SELECT id, manager_id FROM projects
            WHERE manager_id IS NOT NULL
            ON CONFLICT (project_id, user_id) DO NOTHING;
        """)


def downgrade() -> None:
    if 'project_managers' in _get_table_names():
        op.drop_table('project_managers')
