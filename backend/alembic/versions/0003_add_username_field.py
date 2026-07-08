"""Add username field to users table

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-15
"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def _get_column_names(table_name: str) -> set[str]:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return {column['name'] for column in inspector.get_columns(table_name)}


def _has_unique_constraint(table_name: str, constraint_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return any(c['name'] == constraint_name for c in inspector.get_unique_constraints(table_name))


def _has_index(table_name: str, index_name: str) -> bool:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    return any(i['name'] == index_name for i in inspector.get_indexes(table_name))


def upgrade():
    existing_columns = _get_column_names('users')

    if 'username' not in existing_columns:
        op.add_column('users', sa.Column('username', sa.String(100), nullable=True))

    op.execute("""
        UPDATE users 
        SET username = LOWER(LEFT(SPLIT_PART(email, '@', 1), 4)) || CAST(id AS TEXT)
        WHERE username IS NULL
    """)

    if not _has_unique_constraint('users', 'uq_users_username'):
        op.create_unique_constraint('uq_users_username', 'users', ['username'])

    if not _has_index('users', 'ix_users_username'):
        op.create_index('ix_users_username', 'users', ['username'])


def downgrade():
    if _has_index('users', 'ix_users_username'):
        op.drop_index('ix_users_username', table_name='users')
    if _has_unique_constraint('users', 'uq_users_username'):
        op.drop_constraint('uq_users_username', 'users', type_='unique')

    existing_columns = _get_column_names('users')
    if 'username' in existing_columns:
        op.drop_column('users', 'username')
