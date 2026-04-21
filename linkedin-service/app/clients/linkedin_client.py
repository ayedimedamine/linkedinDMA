import asyncio
from typing import Optional, Dict, Any
import httpx
from app.core.config import get_settings
from app.core.exceptions import (
    LinkedInAPIError,
    LinkedInRateLimitError,
    LinkedInAuthenticationError,
    LinkedInServerError,
    LinkedInRequestError,
    LinkedInTimeoutError,
)


class LinkedInClient:
    """Single LinkedIn client handling retries and sync<->async bridging.

    Use the async methods `get` and `post_token` from async code.
    """

    def __init__(self, access_token: Optional[str] = None, base: Optional[str] = None):
        self.settings = get_settings()
        self.base = base or getattr(self.settings, "LINKEDIN_API_BASE", "https://api.linkedin.com")
        self.access_token = access_token
        self.retries = 2
        self.backoff_factor = 0.5
        self._client = httpx.AsyncClient(
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
            timeout=30.0,
        )

    def _build_headers(self, headers: Optional[Dict[str, str]] = None, token_header: bool = True) -> Dict[str, str]:
        h = dict(headers or {})
        # default Linkedin-Version
        if "Linkedin-Version" not in h:
            h["Linkedin-Version"] = self.settings.LINKEDIN_VERSION
        if token_header and self.access_token and "Authorization" not in h:
            h["Authorization"] = f"Bearer {self.access_token}"
        return h

    def _full_url(self, path: str) -> str:
        # if path looks like a full URL, return it
        if path.startswith("http://") or path.startswith("https://"):
            return path
        return f"{self.base.rstrip('/')}/{path.lstrip('/')}"

    async def _request(self, method: str, url: str, *, params: Optional[Dict[str, Any]] = None, data: Optional[Dict[str, Any]] = None,
                       headers: Optional[Dict[str, str]] = None, timeout: int = 10) -> Dict[str, Any]:
        full = self._full_url(url)
        h = self._build_headers(headers)
        attempt = 0
        last_exception = None
        
        while True:
            try:
                resp = await self._client.request(method, full, params=params, data=data, headers=h, timeout=timeout)
                resp.raise_for_status()
                return resp.json()
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                last_exception = exc
                
                # Retry on specific status codes
                if status in (429, 500, 502, 503, 504) and attempt < self.retries:
                    attempt += 1
                    await asyncio.sleep(self.backoff_factor * (2 ** (attempt - 1)))
                    continue
                
                # Map HTTP status codes to specific exceptions
                try:
                    response_data = exc.response.json()
                except Exception:
                    response_data = {"error": exc.response.text}
                
                if status == 429:
                    raise LinkedInRateLimitError(
                        f"LinkedIn API rate limit exceeded: {exc.response.text}",
                        status_code=status,
                        response_data=response_data
                    )
                elif status == 401:
                    raise LinkedInAuthenticationError(
                        f"LinkedIn API authentication failed: {exc.response.text}",
                        status_code=status,
                        response_data=response_data
                    )
                elif status >= 500:
                    raise LinkedInServerError(
                        f"LinkedIn API server error ({status}): {exc.response.text}",
                        status_code=status,
                        response_data=response_data
                    )
                else:
                    raise LinkedInAPIError(
                        f"LinkedIn API error ({status}): {exc.response.text}",
                        status_code=status,
                        response_data=response_data
                    )
                    
            except httpx.TimeoutException as exc:
                last_exception = exc
                if attempt >= self.retries:
                    raise LinkedInTimeoutError(
                        f"LinkedIn API request timed out after {attempt + 1} attempts: {str(exc)}"
                    )
                attempt += 1
                await asyncio.sleep(self.backoff_factor * (2 ** (attempt - 1)))
                
            except httpx.RequestError as exc:
                last_exception = exc
                if attempt >= self.retries:
                    raise LinkedInRequestError(
                        f"LinkedIn API request failed after {attempt + 1} attempts: {str(exc)}"
                    )
                attempt += 1
                await asyncio.sleep(self.backoff_factor * (2 ** (attempt - 1)))

    async def get(self, url: str, params: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None,
                  timeout: int = 10) -> Dict[str, Any]:
        return await self._request("GET", url, params=params, headers=headers, timeout=timeout)

    async def post_token(self, url: str, data: Dict[str, Any], headers: Optional[Dict[str, str]] = None,
                         timeout: int = 10) -> Dict[str, Any]:
        h = dict(headers or {})
        if "Content-Type" not in h:
            h["Content-Type"] = "application/x-www-form-urlencoded"
        return await self._request("POST", url, data=data, headers=h, timeout=timeout)

    async def aclose(self):
        await self._client.aclose()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_value, traceback):
        await self.aclose()

