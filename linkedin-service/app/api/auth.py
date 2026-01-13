import logging
import os
from fastapi import APIRouter, Depends
from fastapi.responses import RedirectResponse
from .schemas import LoginResponse
from ..oauth.models import OAuthCallbackParams
from ..oauth.service import OAuthService

logger = logging.getLogger("app.api.auth")
router = APIRouter()


@router.get("/login", response_model=LoginResponse)
async def login(user_id: str):
    """Return LinkedIn authorization URL.
    
    The user_id is encoded in the state parameter and will be returned by LinkedIn
    in the callback.
    """
    service = OAuthService()
    url = service.build_auth_url(user_id)
    logger.info("Returning LinkedIn auth URL for user_id=%s", user_id)
    return LoginResponse(auth_url=url)


@router.get("/callback")
async def callback(params: OAuthCallbackParams = Depends()):
    """OAuth callback from LinkedIn.
    
    Exchanges the authorization code for an access token and redirects back to frontend
    with token in URL parameters. No token is stored in the database (stateless).
    
    The frontend URL is configured via FRONTEND_URL environment variable.
    Defaults to http://localhost:3000 for development.
    """
    service = OAuthService()
    
    # Exchange code for access token
    token, user_id = await service.exchange_code(params.code, params.state)
    logger.info("OAuth token exchanged for user_id=%s", user_id)
    
    # Get frontend URL from environment or use default
    frontend_url = os.getenv("FRONTEND_URL", "http://localhost:5500/linkedin-service/example_frontend.html")
    
    # Redirect to frontend root with token in URL parameters
    # Frontend is a single HTML page, not /auth/callback route
    redirect_url = (
        f"{frontend_url}?"
        f"user_id={user_id}&"
        f"access_token={token.access_token}&"
        f"expires_in={token.expires_in}"
    )
    
    return RedirectResponse(url=redirect_url, status_code=302)
