from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # Core Database & Environment
    DATABASE_URL: str
    ENVIRONMENT: str = "production"
    
    # Authentication
    JWT_SECRET_KEY: str = "7f3b89e2c1d4a0f6b8e2d4c1a0f6b8e2"
    JWT_ALG: str = "HS256"  # Matches your JWT_ALG variable
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    
    # Frontend/Application
    FRONTEND_URL: str = "https://ticksheet-app.netlify.app"
    EMAIL_VERIFICATION_REQUIRED: bool = False
    
    # SMTP Settings (Defaults provided to prevent boot crashes)
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAILS_FROM_EMAIL: Optional[str] = None

    # This configuration is CRITICAL:
    # 1. extra="ignore" allows the app to ignore variables like PYTHON_VERSION
    # 2. env_file=".env" allows local development to work with a .env file
    model_config = SettingsConfigDict(
        env_file=".env", 
        case_sensitive=True, 
        extra="ignore"
    )

settings = Settings()
