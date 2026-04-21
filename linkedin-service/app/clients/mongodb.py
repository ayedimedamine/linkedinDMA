from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import get_settings
import logging

logger = logging.getLogger("app.clients.mongodb")

class Database:
    client: AsyncIOMotorClient = None
    
    def connect(self):
        settings = get_settings()
        self.client = AsyncIOMotorClient(settings.MONGODB_URL)
        logger.info("Connected to MongoDB")

    def close(self):
        if self.client:
            self.client.close()
            logger.info("Closed MongoDB connection")

    def get_db(self):
        settings = get_settings()
        return self.client[settings.MONGODB_DB]

db = Database()

def get_mongo_db():
    yield db.get_db()
