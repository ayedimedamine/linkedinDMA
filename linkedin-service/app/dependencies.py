from typing import Generator

from .storage.mongodb import get_db


def get_mongo_db() -> Generator:
    db = get_db()
    try:
        yield db
    finally:
        # MongoClient is managed at module-level; no per-request cleanup here
        pass
