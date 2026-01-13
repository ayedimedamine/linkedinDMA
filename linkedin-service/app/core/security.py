import hashlib
import time
import functools
import base64
import json
from typing import Callable, Any, Dict

from fastapi import Depends

from app.dependencies import get_mongo_db
from app.core.exceptions import (
    MissingParameterError,
    MissingTokenError,
    ExpiredTokenError,
)


def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def _now_ts() -> int:
    return int(time.time())


def encode_state(data: Dict[str, str]) -> str:
    """Encode state data to base64 for URL-safe transmission in OAuth state parameter.
    
    Args:
        data: Dictionary with state data (e.g., {"user_id": "123"}).
    
    Returns:
        Base64-encoded JSON string.
    """
    json_str = json.dumps(data)
    return base64.b64encode(json_str.encode()).decode()


def decode_state(state: str) -> Dict[str, str]:
    """Decode OAuth state parameter to extract embedded data.
    
    Args:
        state: Base64-encoded state string from OAuth callback.
    
    Returns:
        Dictionary with decoded state data.
    
    Raises:
        ValueError: If state cannot be decoded or is not valid JSON.
    """
    try:
        decoded = base64.b64decode(state).decode()
        return json.loads(decoded)
    except Exception as e:
        raise ValueError(f"Invalid state parameter: {e}")


async def get_access_token(user_id: str, db=Depends(get_mongo_db)) -> str:
    """FastAPI dependency that returns a valid access token string for a given user_id.

    - Requires `user_id` to be provided by the endpoint (FastAPI will forward it).
    - Looks up the token in Mongo and validates expiry.
    - If missing or expired, raises appropriate exception.
    """
    if not user_id:
        raise MissingParameterError("user_id required to obtain access token")

    from app.oauth.repository import TokenRepository  # local import to avoid circular dependency
    repo = TokenRepository(db)
    token_doc = repo.get(user_id)

    if not token_doc:
        raise MissingTokenError(f"No token found for user {user_id}. Please perform LinkedIn OAuth.")

    data = token_doc.model_dump() if hasattr(token_doc, "model_dump") else token_doc

    if not data.get("access_token"):
        raise MissingTokenError(f"No access token found for user {user_id}. Please perform LinkedIn OAuth.")

    expires_at = data.get("expires_at") or (data.get("created_at") and data.get("created_at") + data.get("expires_in", 0))
    if expires_at and isinstance(expires_at, int) and _now_ts() >= expires_at:
        raise ExpiredTokenError(f"Access token expired for user {user_id}. Please perform LinkedIn OAuth again.")

    return data["access_token"]


# def with_access_token(func: Callable[..., Any]):
#     """Decorator to inject access token into endpoint function as `access_token` kwarg.

#     The decorated function must accept a `user_id` parameter (either as kwarg or positional arg).
#     """

#     @functools.wraps(func)
#     async def wrapper(*args, **kwargs):
#         # find user_id in kwargs or positional args
#         user_id = kwargs.get("user_id")
#         if not user_id:
#             for a in args:
#                 if isinstance(a, str):
#                     user_id = a
#                     break

#         if not user_id:
#             raise HTTPException(status_code=400, detail="user_id required for token injection")

#         # obtain DB via dependency helper (get_mongo_db is a generator dependency)
#         try:
#             from app.dependencies import get_mongo_db as _gm
#             db = next(_gm())  # Consume the generator to get the actual db object
#         except Exception:
#             db = None

#         # call dependency to fetch token (will raise HTTPException if missing)
#         token = await get_access_token(user_id=user_id, db=db)  # type: ignore[arg-type]

#         kwargs["access_token"] = token  # Override any existing None value
#         return await func(*args, **kwargs)

#     return wrapper
