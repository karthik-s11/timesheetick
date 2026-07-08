"""Drop projects.manager_id and preserve all managers in project_managers

Revision ID: 0006_drop_projects_manager_id
Revises: 0005_add_project_managers
Create Date: 2026-07-08

"""
from alembic import op
import sqlalchemy as sa


revision = '0006_drop_projects_manager_id'
down_revision = '0005_add_project_managers'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO project_managers (project_id, user_id)
        SELECT p.id, p.manager_id
        FROM projects p
        WHERE p.manager_id IS NOT NULL
          AND NOT EXISTS (
              SELECT 1
              FROM project_managers pm
              WHERE pm.project_id = p.id
                AND pm.user_id = p.manager_id
          );
    """)

    op.execute("ALTER TABLE projects DROP CONSTRAINT IF EXISTS projects_manager_id_fkey")

    with op.batch_alter_table('projects') as batch_op:
        batch_op.drop_column('manager_id')


def downgrade() -> None:
    with op.batch_alter_table('projects') as batch_op:
        batch_op.add_column(sa.Column('manager_id', sa.BigInteger(), nullable=True))
        batch_op.create_foreign_key('projects_manager_id_fkey', 'users', ['manager_id'], ['id'], ondelete='RESTRICT')

    op.execute("""
        UPDATE projects p
        SET manager_id = sub.user_id
        FROM (
            SELECT DISTINCT ON (project_id) project_id, user_id
            FROM project_managers
            ORDER BY project_id, user_id
        ) AS sub
        WHERE sub.project_id = p.id;
    """)
