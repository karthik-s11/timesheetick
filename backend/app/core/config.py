from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field
from typing import Optional
import os

class Settings(BaseSettings):
    DATABASE_URL: str = ""
    ENVIRONMENT: str = "production"
    
    # JWT Settings
    JWT_SECRET_KEY: str = Field("7f3b89e2c1d4a0f6b8e2d4c1a0f6b8e2")
    ACTION_SECRET_KEY: str = Field("magic-action-secret-key-999")
    ALGORITHM: str = "HS256"
    JWT_ALG: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 30
    SERVICE_SECRET: str = Field("0K&A^ey7-W7kZ|U^3KBR$TrTabNY7UwZST!#sjMqUtuz4I%F.rp*#4$Vm^RjP%c}")
    DEFAULT_PASSWORD: str = "Tickmarks@123"
    
    FRONTEND_URL: str = "https://timesheetick.vercel.app"
    BACKEND_URL: str = "https://timetracker-api-m8k7.onrender.com"
    GEMINI_API_KEY: Optional[str] = None
    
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

# Post-process to strip whitespace from environment variables (like accidental \n)
if settings.JWT_SECRET_KEY: settings.JWT_SECRET_KEY = settings.JWT_SECRET_KEY.strip()
if settings.ACTION_SECRET_KEY: settings.ACTION_SECRET_KEY = settings.ACTION_SECRET_KEY.strip()
if settings.SERVICE_SECRET: settings.SERVICE_SECRET = settings.SERVICE_SECRET.strip()
if settings.SMTP_PASSWORD: settings.SMTP_PASSWORD = settings.SMTP_PASSWORD.strip().replace("\\n", "")
if settings.SMTP_USER: settings.SMTP_USER = settings.SMTP_USER.strip()

# Log configuration on startup
print("=" * 50)
print("Configuration Loaded:")
print(f"  Environment: {settings.ENVIRONMENT}")
print(f"  DATABASE_URL: {'SET' if settings.DATABASE_URL else 'NOT SET'}")
print(f"  Frontend URL: {settings.FRONTEND_URL}")
print("=" * 50)

