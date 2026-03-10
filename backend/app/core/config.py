from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://postgres.vjjbjyllpedhgtrzivdd:ZVgFoLjzTk8dL4rj@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres
"
    
    # JWT
    SECRET_KEY: str = "G7vI0lPoOaCe-a8KKPhvs_NjuL6V6NNhEGPB7saywxE"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # Email
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM: str = "noreply@tickmarks.com"
    
    # Frontend
    FRONTEND_URL: str = "http://localhost:3000"
    
    # Environment
    ENVIRONMENT: str = "development"
    
    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
