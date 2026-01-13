"""Application settings loaded from environment variables.

This module reads configuration from environment variables (and `.env` when
`python-dotenv` is available). It exposes a simple `settings` object with
attributes for the values so existing code that imports `settings` keeps
working.
"""

import os
from pathlib import Path
try:
    from dotenv import load_dotenv
    # load .env from project root if present
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except Exception:
    pass


class Settings:
    def __init__(self):
        self.MONGO_URI = os.getenv("MONGO_URI")
        self.MONGO_DB = os.getenv("MONGO_DB")
        self.LINKEDIN_CLIENT_ID = os.getenv("LINKEDIN_CLIENT_ID")
        self.LINKEDIN_CLIENT_SECRET = os.getenv("LINKEDIN_CLIENT_SECRET")
        self.SECRET_KEY = os.getenv("SECRET_KEY", "changeme")
        self.LINKEDIN_REDIRECT_URI = os.getenv("LINKEDIN_REDIRECT_URI")
        self.LINKEDIN_AUTH_URL = os.getenv("LINKEDIN_AUTH_URL")
        self.LINKEDIN_TOKEN_URL = os.getenv("LINKEDIN_TOKEN_URL")
        # API base (used for REST API calls)
        self.LINKEDIN_API_BASE = os.getenv("LINKEDIN_API_BASE", "https://api.linkedin.com")
        self.LINKEDIN_SCOPE = os.getenv("LINKEDIN_SCOPE")
        self.LINKEDIN_VERSION = os.getenv("LINKEDIN_VERSION", "202312")
        self.ENVIRONMENT = os.getenv("ENVIRONMENT", "development")
        
        # Logging configuration
        self.LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
        self.LOG_TO_FILE = os.getenv("LOG_TO_FILE", "").lower() in ("true", "1", "yes")
        self.LOGS_DIR = os.getenv("LOGS_DIR", None)
        self.LOG_MAX_BYTES = int(os.getenv("LOG_MAX_BYTES", 10 * 1024 * 1024))  # 10MB
        self.LOG_BACKUP_COUNT = int(os.getenv("LOG_BACKUP_COUNT", 5))
        
        self.headers = {"Content-Type": "application/x-www-form-urlencoded"}


settings = Settings()

