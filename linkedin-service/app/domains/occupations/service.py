from typing import List
from ..base.domain_service import BaseDomainService
from ..base.domain_enum import DomainEnum
from .mapper import map_snapshot_to_mongo


class OccupationsService(BaseDomainService):
    async def fetch(self, access_token: str, domain: DomainEnum = DomainEnum.POSITIONS, start: int = 0, count: int = 10, version: str | None = None) -> List[dict]:
        return await self.fetch_snapshot(access_token=access_token, domain=domain, start=start, count=count, version=version)

    async def fetch_and_store(self, user_id: str, access_token: str, domain: DomainEnum = DomainEnum.POSITIONS, start: int = 0, count: int = 10, version: str | None = None) -> List[dict]:
        """Fetch occupation snapshot, map to Mongo doc, upsert, and return occupations list."""
        snapshot = await self.fetch(access_token, domain, start, count, version)

        doc = map_snapshot_to_mongo(snapshot)
        doc["_id"] = str(user_id)
        doc["user_id"] = str(user_id)
        self.repository.upsert(doc)
        return doc
