from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # Core Database & Environment
    DATABASE_URL: str
    
    # Authentication
    JWT_SECRET_KEY: str = "7f3b89e2c1d4a0f6b8e2d4c1a0f6b8e2"
    JWT_ALG: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # SMTP Settings (Renamed to match your EmailService calls)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: str = "noreply@example.com" # Crucial: Matches the error log

    # Pydantic Configuration
    model_config = SettingsConfigDict(
        env_file=".env", 
        case_sensitive=True, 
        extra="ignore"  # This stops the 'HS256' extra_forbidden error
    )

settings = Settings()
