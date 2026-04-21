from typing import List, Optional
from ..base.domain_service import BaseDomainService
from ..base.domain_enum import DomainEnum


class EmailAddressesService(BaseDomainService):
    async def fetch(self, access_token: str, domain: DomainEnum = DomainEnum.EMAIL_ADDRESSES, start: int = 0, count: int = 10, version: str | None = None) -> List[dict]:
        return await self.fetch_snapshot(access_token=access_token, domain=domain, start=start, count=count, version=version)

    async def fetch_and_store(self, user_id: str, access_token: str, domain: DomainEnum = DomainEnum.EMAIL_ADDRESSES, start: int = 0, count: int = 10, version: str | None = None) -> dict:
        """Fetch email addresses snapshot and return mapped document (stateless)."""
        snapshot = await self.fetch(access_token, domain, start, count, version)

        snapshot[0]["user_id"] = str(user_id)
        return snapshot