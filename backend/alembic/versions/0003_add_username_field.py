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


def upgrade():
    # Add username column (nullable initially) if not exists
    try:
        op.add_column('users', sa.Column('username', sa.String(100), nullable=True))
    except:
        pass
    
    # Populate existing users: first 4 chars of email prefix + user ID
    try:
        op.execute("""
            UPDATE users 
            SET username = LOWER(LEFT(SPLIT_PART(email, '@', 1), 4)) || CAST(id AS TEXT)
            WHERE username IS NULL
        """)
    except:
        pass
    
    # Create unique constraint and index
    try:
        op.create_unique_constraint('uq_users_username', 'users', ['username'])
    except:
        pass
    
    try:
        op.create_index('ix_users_username', 'users', ['username'])
    except:
        pass


def downgrade():
    op.drop_index('ix_users_username', table_name='users')
    op.drop_constraint('uq_users_username', 'users', type_='unique')
    op.drop_column('users', 'username')
