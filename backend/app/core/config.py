from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # Core Database & Environment
    DATABASE_URL: str
    ENVIRONMENT: str = "production"
    
    # Authentication
    JWT_SECRET_KEY: str = "7f3b89e2c1d4a0f6b8e2d4c1a0f6b8e2"
    JWT_ALG: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # Frontend/Application (Missing Attribute Fixed Here)
    FRONTEND_URL: str = "https://ticksheet-app.netlify.app"
    
    # SMTP Settings
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: str = "noreply@example.com"

    # Pydantic Configuration
    model_config = SettingsConfigDict(
        env_file=".env", 
        case_sensitive=True, 
        extra="ignore"
    )

settings = Settings()
