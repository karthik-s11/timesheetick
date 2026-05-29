import os
import sys

# Add the app to path so we can import config
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy import create_engine, text
from app.core.config import settings

def run():
    db_url = settings.DATABASE_URL
    print(f"Connecting to DB using settings... {db_url.split('@')[1] if '@' in db_url else 'local'}")
    engine = create_engine(db_url)
    with engine.begin() as conn:
        try:
            # Check if column exists
            result = conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name='notifications' AND column_name='is_cleared';")).fetchone()
            if result:
                print("Column 'is_cleared' already exists.")
            else:
                print("Adding 'is_cleared' column...")
                conn.execute(text("ALTER TABLE notifications ADD COLUMN is_cleared BOOLEAN DEFAULT FALSE;"))
                print("Column added successfully!")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    run()
