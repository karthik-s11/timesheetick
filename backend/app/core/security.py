import bcrypt
from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    # Use direct bcrypt to avoid the passlib 72-byte/3.12 bug
    salt = bcrypt.gensalt()
    hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
    return hashed.decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    # Verification usually works fine, but we can also use direct bcrypt here
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))
