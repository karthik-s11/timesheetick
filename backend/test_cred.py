from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from app.core.security import verify_password

DATABASE_URL = "postgresql://postgres.vjjbjyllpedhgtrzivdd:ticksheet123!@aws-1-ap-northeast-1.pooler.supabase.com:6543/postgres"

def check_account(email, password):
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        result = session.execute(text("SELECT id, name, email, password_hash, status, email_verified FROM users WHERE email = :email"), {"email": email}).fetchone()
        
        if result:
            print(f"User ID: {result[0]}")
            print(f"Name: {result[1]}")
            print(f"Email: {result[2]}")
            print(f"Status: {result[4]}")
            print(f"Email Verified: {result[5]}")
            
            pwd_matches = verify_password(password, result[3])
            print(f"Password '{password}' Matches: {pwd_matches}")
            
            if not pwd_matches:
                print("Checking default password 'Tickmarks@123' as well...")
                if verify_password("Tickmarks@123", result[3]):
                    print("Matches default password instead.")
        else:
            print(f"User {email} not found.")
            
    except Exception as e:
        print(f"Error: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    check_account('admintick@putsbox.com', 'Admin@1234')
