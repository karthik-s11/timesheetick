from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional
import os

class Settings(BaseSettings):
    DATABASE_URL: str = ""
    ENVIRONMENT: str = "production"
    
    # JWT Settings
    JWT_SECRET_KEY: str = "7f3b89e2c1d4a0f6b8e2d4c1a0f6b8e2"
    ACTION_SECRET_KEY: str = "magic-action-secret-key-999" # For Magic Links
    ALGORITHM: str = "HS256"
    JWT_ALG: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    SERVICE_SECRET: str = "0K&A^ey7-W7kZ|U^3KBR$TrTabNY7UwZST!#sjMqUtuz4I%F.rp*#4$Vm^RjP%c}" # For External Integrations
    DEFAULT_PASSWORD: str = "Tickmarks@123"
    
    FRONTEND_URL: str = "https://timesheetick.vercel.app"
    BACKEND_URL: str = "https://timetracker-api-m8k7.onrender.com" # Default to Prod
    
    # SMTP
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USER: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    SMTP_FROM: str = "Timesheet Tickmarks <timesheetick@gmail.com>"

    model_config = SettingsConfigDict(
        env_file=".env", 
        case_sensitive=True, 
        extra="ignore"
    )

settings = Settings()

# Log configuration on startup
print("=" * 50)
print("Configuration Loaded:")
print(f"  Environment: {settings.ENVIRONMENT}")
print(f"  DATABASE_URL: {'SET' if settings.DATABASE_URL else 'NOT SET'}")
print(f"  Frontend URL: {settings.FRONTEND_URL}")
print("=" * 50)
