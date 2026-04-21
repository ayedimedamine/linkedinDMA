import asyncio
import logging
import sys
import os

# Add parent dir to path so we can import app
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.clients.mongodb import db
from app.clients.redis import redis_client
from app.clients.minio import minio_client
from app.core.config import get_settings

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("prune_data")

async def main():
    logger.info("Starting data pruning...")
    settings = get_settings()

    # 1. MongoDB
    logger.info("Pruning MongoDB...")
    db.connect()
    try:
        # Check if connected (async init sometimes needs await but the client creation is sync)
        if db.client:
            # drop_database is async in Motor? No, it's a coroutine.
            await db.client.drop_database(settings.MONGODB_DB)
            logger.info(f"Dropped database: {settings.MONGODB_DB}")
    except Exception as e:
        logger.error(f"MongoDB error: {e}")
    finally:
        db.close()

    # 2. Redis
    logger.info("Pruning Redis...")
    await redis_client.connect()
    try:
        if redis_client.client:
            await redis_client.client.flushall()
            logger.info("Flushed all Redis databases")
    except Exception as e:
        logger.error(f"Redis error: {e}")
    finally:
        await redis_client.close()

    # 3. MinIO
    logger.info("Pruning MinIO...")
    minio_client.connect()
    try:
        client = minio_client.get_client()
        bucket = settings.MINIO_BUCKET_ARCHIVE
        if client.bucket_exists(bucket):
            # list_objects return an iterator of objects
            objects = list(client.list_objects(bucket, recursive=True))
            if objects:
                logger.info(f"Found {len(objects)} objects in {bucket}. Deleting...")
                for obj in objects:
                    client.remove_object(bucket, obj.object_name)
                logger.info(f"Deleted {len(objects)} objects from bucket {bucket}")
            else:
                 logger.info(f"Bucket {bucket} is empty")
    except Exception as e:
        logger.error(f"MinIO error: {e}")

    logger.info("Pruning completed.")

if __name__ == "__main__":
    asyncio.run(main())
