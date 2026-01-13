from pymongo import MongoClient
from pymongo.errors import ServerSelectionTimeoutError
from typing import Any
import logging

from ..config import settings

logger = logging.getLogger("app.storage.mongodb")

_client: MongoClient | None = None
_db: Any = None


def get_client() -> MongoClient:
    """Get or create MongoDB client singleton.
    
    Raises:
        ServerSelectionTimeoutError: If connection to MongoDB fails.
    """
    global _client
    if _client is None:
        logger.info("Connecting to MongoDB at %s", settings.MONGO_URI)
        import time
        max_retries = 6
        retry_delay = 1  # Start with 1 second, exponential backoff
        
        for attempt in range(max_retries):
            try:
                _client = MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=5000)
                # Verify connection
                _client.admin.command("ping")
                logger.info("MongoDB connection successful on attempt %d", attempt + 1)
                return _client
            except (ServerSelectionTimeoutError, Exception) as e:
                if attempt < max_retries - 1:
                    logger.warning(
                        "Failed to connect to MongoDB (attempt %d/%d): %s. Retrying in %ds...",
                        attempt + 1,
                        max_retries,
                        str(e),
                        retry_delay
                    )
                    time.sleep(retry_delay)
                    retry_delay = min(retry_delay * 2, 5)  # Exponential backoff, max 5 seconds
                else:
                    logger.error(
                        "Failed to connect to MongoDB after %d attempts: %s",
                        max_retries,
                        str(e)
                    )
                    _client = None  # Reset so next call can retry
                    raise
    return _client


def get_db() -> Any:
    """Get cached MongoDB database instance (uses singleton connection from startup).
    
    Returns:
        MongoDB database object for MONGO_DB.
    """
    global _db
    if _db is None:
        _db = get_client()[settings.MONGO_DB]
    return _db
