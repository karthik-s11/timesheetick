import sys
import os

# Add the parent directory to sys.path to allow importing from app
sys.path.append(os.path.join(os.getcwd(), 'app'))

from sqlalchemy import create_engine, text
from app.core.config import settings

def migrate():
    print("Starting Project Manager migration...")
    engine = create_engine(settings.DATABASE_URL)
    
    with engine.connect() as conn:
        # 1. Fetch all projects with a manager_id
        result = conn.execute(text("SELECT id, name, manager_id FROM projects WHERE manager_id IS NOT NULL"))
        projects = result.fetchall()
        
        print(f"Found {len(projects)} projects with manager_id.")
        
        migrated_count = 0
        for project_id, name, manager_id in projects:
            # 2. Check if this entry already exists in project_managers
            exists = conn.execute(
                text("SELECT 1 FROM project_managers WHERE project_id = :p AND user_id = :u"),
                {"p": project_id, "u": manager_id}
            ).fetchone()
            
            if not exists:
                # 3. Insert into project_managers
                conn.execute(
                    text("INSERT INTO project_managers (project_id, user_id) VALUES (:p, :u)"),
                    {"p": project_id, "u": manager_id}
                )
                print(f"Migrated manager {manager_id} for project '{name}' (ID: {project_id})")
                migrated_count += 1
            else:
                print(f"Skipping project '{name}' - manager already exists in mapping table.")
        
        conn.commit()
        print(f"\nMigration complete. Added {migrated_count} mapping entries.")

if __name__ == "__main__":
    migrate()
