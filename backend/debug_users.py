from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

DATABASE_URL = "postgresql://postgres.vjjbjyllpedhgtrzivdd:ticksheet123!@aws-1-ap-northeast-1.pooler.supabase.com:6543/postgres"

def find_inactive():
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        print("Checking for INACTIVE users:")
        results = session.execute(text("SELECT id, name, email, username, status, email_verified FROM users WHERE status = false")).fetchall()
        for r in results:
            print(f"ID: {r[0]} | Name: {r[1]} | Email: {r[2]} | Username: {r[3]} | Status: {r[4]} | Verified: {r[5]}")
            
        print("\nChecking for anyone with 'Karthik' in name/email:")
        results = session.execute(text("SELECT id, name, email, username, status, email_verified FROM users WHERE name ILIKE '%Karthik%' OR email ILIKE '%Karthik%'")).fetchall()
        for r in results:
            print(f"ID: {r[0]} | Name: {r[1]} | Email: {r[2]} | Username: {r[3]} | Status: {r[4]} | Verified: {r[5]}")
            
    except Exception as e:
        print(f"Error: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    find_inactive()
