from typing import Optional, Union
from app.core.config import get_settings
from .domain_enum import DomainEnum
from app.clients.linkedin_client import LinkedInClient
from .models import BaseSnapshotResponse


async def fetch_snapshot(domain: Union[str, DomainEnum], access_token: str, start: int = 0, count: int = 10,
                         version: Optional[str] = None, timeout: int = 10)-> BaseSnapshotResponse:
    """Fetch memberSnapshotData for a given domain using the centralized linkedin utils.

    Returns parsed JSON payload.
    """
    settings = get_settings()
    base = settings.LINKEDIN_API_BASE
    url = f"{base.rstrip('/')}/rest/memberSnapshotData"
    # accept DomainEnum or raw string
    domain_value = domain.value if isinstance(domain, DomainEnum) else str(domain)
    
    params = {"q": "criteria", "start": start, "domain": domain_value, "count": count}
    headers = {"Authorization": f"Bearer {access_token}", "Linkedin-Version": settings.LINKEDIN_VERSION}
    
    client = LinkedInClient(access_token=access_token, base=settings.LINKEDIN_API_BASE)
    data = await  client.get(url, params=params, headers=headers, timeout=timeout)
    return data
