from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.models import User

def check_user():
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == 'karthik_s@tickmarks.net').first()
        if user:
            print(f"User: {user.name}")
            print(f"Email: {user.email}")
            print(f"Status: {user.status}")
            print(f"Email Verified: {user.email_verified}")
            print(f"Requires Pwd Change: {user.requires_password_change}")
            
            if not user.status:
                print("Activating user...")
                user.status = True
                db.commit()
                print("User activated.")
        else:
            print("User not found.")
    finally:
        db.close()

if __name__ == "__main__":
    check_user()
