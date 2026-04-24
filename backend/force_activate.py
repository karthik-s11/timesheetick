import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Direct connection using the URL from .env
DATABASE_URL = "postgresql://postgres.vjjbjyllpedhgtrzivdd:ticksheet123!@aws-1-ap-northeast-1.pooler.supabase.com:6543/postgres"

def activate_user(email):
    engine = create_engine(DATABASE_URL)
    Session = sessionmaker(bind=engine)
    session = Session()
    
    try:
        # Check user status
        result = session.execute(text("SELECT name, status, email_verified FROM users WHERE email = :email"), {"email": email}).fetchone()
        
        if result:
            print(f"Found user: {result[0]}")
            print(f"Current Status: {result[1]}")
            print(f"Email Verified: {result[2]}")
            
            if not result[1]:
                print("Activating user...")
                session.execute(text("UPDATE users SET status = true, email_verified = true WHERE email = :email"), {"email": email})
                session.commit()
                print("User activated and email verified.")
            else:
                print("User already active.")
        else:
            print(f"User with email {email} not found.")
            
    except Exception as e:
        print(f"Error: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    activate_user('karthik_s@tickmarks.net')
