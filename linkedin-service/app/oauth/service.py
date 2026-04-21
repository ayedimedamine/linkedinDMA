from urllib.parse import urlencode
import logging

from app.core.config import get_settings
from ..core.exceptions import InvalidStateError
from .models import LinkedinParams, LinkedinRequest, LinkedinToken
from app.clients.linkedin_client import LinkedInClient
from ..core.security import decode_state, encode_state

logger = logging.getLogger("app.oauth.service")


class OAuthService:
    def __init__(self):
        self.settings = get_settings()
        self.AUTH_URL = self.settings.LINKEDIN_AUTH_URL
        self.TOKEN_URL = self.settings.LINKEDIN_TOKEN_URL

    def build_auth_url(self, user_id: str) -> str:
        state = encode_state(user_id)
        params = LinkedinParams(
            response_type="code",
            client_id=self.settings.LINKEDIN_CLIENT_ID,
            state=state,
            scope=self.settings.LINKEDIN_SCOPE,
            redirect_uri=self.settings.LINKEDIN_REDIRECT_URI
        )
        return f"{self.AUTH_URL}?{urlencode(params.model_dump(exclude_none=True))}"
    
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
                        redirect_uri=self.settings.LINKEDIN_REDIRECT_URI,
                        client_id=self.settings.LINKEDIN_CLIENT_ID,
                        client_secret=self.settings.LINKEDIN_CLIENT_SECRET)

        async with LinkedInClient() as client:
            payload = await client.post_token(
                self.TOKEN_URL, 
                data.model_dump(exclude_none=True), 
                headers={"Content-Type": "application/x-www-form-urlencoded"}, 
                timeout=60
            )

        token = LinkedinToken(**payload)

        return token, user_id
