from minio import Minio
from app.core.config import get_settings
import logging

logger = logging.getLogger("app.clients.minio")

class MinioClient:
    client: Minio = None
    
    def connect(self):
        settings = get_settings()
        # MinIO client is thread-safe and synchronous by default, usually sufficient for file uploads
        # If true async is needed, we'd use aiohttp or similar wrapping, but standard MinIO lib is robust.
        # We'll stick to the standard lib for reliability.
        try:
            self.client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=False  # Internal Docker network usually http
            )
            # Check if bucket exists
            if not self.client.bucket_exists(settings.MINIO_BUCKET_ARCHIVE):
                try:
                    self.client.make_bucket(settings.MINIO_BUCKET_ARCHIVE)
                    logger.info(f"Created MinIO bucket: {settings.MINIO_BUCKET_ARCHIVE}")
                except Exception as e:
                    # Ignore if it was created in race condition or by createbuckets service
                    logger.warning(f"Could not create bucket: {e}")
            
            logger.info("Connected to MinIO")
        except Exception as e:
            logger.error(f"Failed to connect to MinIO: {e}")

    def get_client(self):
        return self.client

minio_client = MinioClient()
