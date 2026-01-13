from typing import Generic, TypeVar
from typing import Optional
import logging
logger = logging.getLogger("app.domain.base.domain_service")
from .client import fetch_snapshot as fetch_snapshot_page
from app.core.exceptions import (
    LinkedInAPIError,
    LinkedInRateLimitError,
    LinkedInAuthenticationError,
    ExternalServiceError,
)

T = TypeVar("T")


class BaseDomainService(Generic[T]):
    def __init__(self, repository):
        self.repository = repository

    def create(self, item: T):
        return self.repository.insert(item)

    def get(self, item_id: str):
        return self.repository.get(item_id)

    async def fetch_snapshot(self, access_token: str, domain: str, start: int = 0, count: int = 10,
                                version: Optional[str] = None, _acc: Optional[list] = None, _depth: int = 0):
        """Fetch memberSnapshotData with recursive pagination accumulation.

        Calls itself until no further pages are returned. Accumulates elements across calls.
        A depth guard prevents unbounded recursion.
        
        Raises:
            LinkedInAuthenticationError: If access token is invalid or expired.
            LinkedInRateLimitError: If API rate limit is exceeded.
            LinkedInAPIError: For other LinkedIn API errors.
            ExternalServiceError: For general external service failures.
        """

        if _acc is None:
            _acc = []

        try:
            data = await fetch_snapshot_page(
                domain=domain,
                access_token=access_token,
                start=start,
                count=count,
                version=version,
            )
        except LinkedInAuthenticationError:
            logger.error("LinkedIn authentication failed for domain %s", domain)
            raise
        except LinkedInRateLimitError:
            logger.error("LinkedIn rate limit exceeded for domain %s", domain)
            raise
        except LinkedInAPIError as e:
            logger.error("LinkedIn API error for domain %s: %s", domain, str(e))
            raise
        except Exception as e:
            logger.exception("Unexpected error fetching snapshot for domain %s", domain)
            raise ExternalServiceError(f"Failed to fetch snapshot for domain {domain}: {str(e)}")
            
        logger.info("   Fetched page %d with %d elements", start, _depth)
        page_elements = data.get("elements", []) or []
        self._append_snapshot_items(page_elements, _acc)

        paging = data.get("paging")
        total = paging.get("total")
        next_start = paging.get("start") + 10

        # Stop if we've reached/exceeded total or no elements returned
        if (isinstance(total, int) and next_start >= total or _depth > 10 ):
            return _acc

        # Recursive call for next page
        return await self.fetch_snapshot(
            access_token=access_token,
            domain=domain,
            start=next_start,
            count=count,
            version=version,
            _acc=_acc,
            _depth=_depth + 1,
        )

    def _append_snapshot_items(self, elements: list, acc: list):
        """Append all snapshotData items from elements into acc."""
        for el in elements:
            for item in el.get("snapshotData", []) or []:
                acc.append(item)
