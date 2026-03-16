from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os

class Settings(BaseSettings):
    DATABASE_URL: str = ""
    ENVIRONMENT: str = "production"
    
    # JWT Settings - We provide both names to ensure the code finds what it needs
    JWT_SECRET_KEY: str = "7f3b89e2c1d4a0f6b8e2d4c1a0f6b8e2"
    ALGORITHM: str = "HS256"      # Many scripts use 'ALGORITHM'
    JWT_ALG: str = "HS256"        # Render uses 'JWT_ALG'
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    FRONTEND_URL: str = "https://timesheetick.vercel.app"
    
    # SMTP
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: str = "noreply@example.com"

    model_config = SettingsConfigDict(
        env_file=".env", 
        case_sensitive=True, 
        extra="ignore"
    )

settings = Settings()

# Validate critical settings on startup
if not settings.DATABASE_URL:
    print("WARNING: DATABASE_URL environment variable not set!")
    print("Available env vars:", list(os.environ.keys()))
