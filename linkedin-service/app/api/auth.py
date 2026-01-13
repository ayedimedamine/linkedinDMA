import logging
from fastapi import APIRouter, Depends, Response
from .schemas import LoginResponse
from ..oauth.models import OAuthCallbackParams

from ..dependencies import get_mongo_db
from ..oauth.service import OAuthService
from ..oauth.repository import TokenRepository
from ..core.security import get_access_token

logger = logging.getLogger("app.api.auth")
router = APIRouter()

@router.get("/login", response_model=LoginResponse)
async def login(user_id: str):
    """Return a validated JSON containing the LinkedIn authorization URL.
    
    The user_id is encoded in the state parameter and will be returned by LinkedIn
    in the callback, allowing the callback to associate the token with the user.
    """

    

    service = OAuthService()
    url = service.build_auth_url(user_id)
    logger.info("Returning LinkedIn auth URL for user_id=%s", user_id)
    return LoginResponse(auth_url=url)


@router.get("/callback")
async def callback(params: OAuthCallbackParams = Depends(), db=Depends(get_mongo_db)):
    """OAuth callback from LinkedIn.
    
    Pydantic automatically validates `code` and `state` query parameters.
    Extracts user_id from the state parameter and stores the token in the database.
    """
    
    repo = TokenRepository(db)
    service = OAuthService()
    
    # perform async token exchange (runs blocking HTTP in a threadpool)
    token, user_id = await service.exchange_code(params.code, params.state)
    repo.save(user_id,token)
    logger.info("OAuth token stored for user_id=%s", user_id)
    return Response("linkedin token generated")


@router.get("/{user_id}/token")
async def getToken(user_id: str, access_token: str = Depends(get_access_token)):

    logger.info("Retrieved token for user_id=%s with access_token validation", user_id)
    logger.info("Access token: %s", access_token)
    return Response(access_token)