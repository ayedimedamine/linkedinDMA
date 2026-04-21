from typing import Optional
from pydantic_settings import BaseSettings
from functools import lru_cache

class Settings(BaseSettings):
    # App
    APP_NAME: str = "LinkedIn DMA Service"
    DEBUG: bool = False
    WORKERS: int = 2
    
    # Mongo
    MONGODB_URL: str = "mongodb://localhost:27017"
    MONGODB_DB: str = "linkedin_dma"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # MinIO
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET_ARCHIVE: str = "linkedin-archives"
    


    # LinkedIn
    LINKEDIN_CLIENT_ID: str = ""
    LINKEDIN_CLIENT_SECRET: str = ""
    SECRET_KEY: str = "changeme"
    LINKEDIN_REDIRECT_URI: str = "http://localhost:8000/api/auth/linkedin/callback"
    LINKEDIN_AUTH_URL: str = "https://www.linkedin.com/oauth/v2/authorization"
    LINKEDIN_TOKEN_URL: str = "https://www.linkedin.com/oauth/v2/accessToken"
    LINKEDIN_API_BASE: str = "https://api.linkedin.com"
    LINKEDIN_SCOPE: str = "r_liteprofile r_emailaddress"
    LINKEDIN_VERSION: str = "202312"
    ENVIRONMENT: str = "development"

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_TO_FILE: bool = False
    LOGS_DIR: str | None = None
    LOG_MAX_BYTES: int = 10 * 1024 * 1024
    LOG_BACKUP_COUNT: int = 5

    class Config:
        env_file = ".env"
        extra = "ignore"  # Allow extra env vars in .env

@lru_cache()
def get_settings():
    return Settings()
