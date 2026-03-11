import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # Verified Supabase connection
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL", 
        "postgresql://postgres.vjjbjyllpedhgtrzivdd:ticksheet123!@aws-1-ap-northeast-1.pooler.supabase.com:6543/postgres"
    )
    # Missing attribute added here
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "production")
    
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "7f3b89e2c1d4a0f6b8e2d4c1a0f6b8e2")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
