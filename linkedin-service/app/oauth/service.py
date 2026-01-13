from urllib.parse import urlencode
import logging

from ..config import settings
from ..core.exceptions import InvalidStateError
from .models import LinkedinParams, LinkedinRequest, LinkedinToken
from app.clients.linkedin_client import LinkedInClient
from ..core.security import  decode_state, encode_state
logger = logging.getLogger("app.oauth.service")
AUTH_URL = settings.LINKEDIN_AUTH_URL
TOKEN_URL = settings.LINKEDIN_TOKEN_URL


class OAuthService:

    def build_auth_url(self, user_id: str) -> str:
        state = encode_state(user_id)
        params = LinkedinParams(
            response_type="code",
            client_id=settings.LINKEDIN_CLIENT_ID,
            state=state,
            scope=settings.LINKEDIN_SCOPE,
            redirect_uri=settings.LINKEDIN_REDIRECT_URI
        )
        return f"{AUTH_URL}?{urlencode(params.model_dump())}"
    
    def get_userID(self, state: str) -> str:
        try:
            user_id = decode_state(state)
            return user_id
        except ValueError as e:
            logger.exception("Failed to decode state parameter: %s", e)
            raise InvalidStateError("Invalid state parameter")
    
    async def exchange_code(self, code: str,state:str) -> LinkedinToken:
        """Exchange OAuth code for access token and store it for a user.
        
        Args:
            code: Authorization code from LinkedIn.
            user_id: User ID to associate the token with in the repository.
        """
        user_id = self.get_userID(state)
        data = LinkedinRequest(grant_type="authorization_code",
                        code=code,
                        redirect_uri=settings.LINKEDIN_REDIRECT_URI,
                        client_id=settings.LINKEDIN_CLIENT_ID,
                        client_secret=settings.LINKEDIN_CLIENT_SECRET)

        client = LinkedInClient()
        payload = await client.post_token(TOKEN_URL, data.model_dump(), headers=settings.headers, timeout=10)

        token = LinkedinToken(**payload)

        return token, user_id
