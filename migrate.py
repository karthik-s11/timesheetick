import os
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), "backend"))

from sqlalchemy import create_engine, text
from app.core.config import settings

def migrate_managers():
    engine = create_engine(settings.DATABASE_URL or "sqlite:///./sql_app.db")
    with engine.connect() as conn:
        print("Creating project_managers table if not exists...")
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS project_managers (
                project_id BIGINT NOT NULL,
                user_id BIGINT NOT NULL,
                PRIMARY KEY (project_id, user_id),
                FOREIGN KEY (project_id) REFERENCES projects(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """))
        
        print("Creating time_entry_comments table if not exists...")
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS time_entry_comments (
                id BIGINT PRIMARY KEY AUTOINCREMENT,
                time_entry_id BIGINT NOT NULL,
                user_id BIGINT NOT NULL,
                comment TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (time_entry_id) REFERENCES time_entries(id),
                FOREIGN KEY (user_id) REFERENCES users(id)
            )
        """))

        # Migrate data
        try:
            print("Migrating manager_id to project_managers...")
            projects = conn.execute(text("SELECT id, manager_id FROM projects WHERE manager_id IS NOT NULL")).fetchall()
            for p in projects:
                conn.execute(text("INSERT OR IGNORE INTO project_managers (project_id, user_id) VALUES (:project_id, :user_id)"), 
                             {"project_id": p[0], "user_id": p[1]})
            print("Migration successful.")
        except Exception as e:
            print("Error migrating data:", e)

if __name__ == "__main__":
    migrate_managers()
