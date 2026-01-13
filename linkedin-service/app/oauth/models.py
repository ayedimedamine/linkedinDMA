from pydantic import BaseModel, Field, computed_field
from typing import Optional
import time


class LinkedinRequest(BaseModel):
    grant_type: str
    code: str
    redirect_uri: str
    client_id: str
    client_secret: str


class LinkedinToken(BaseModel):
    access_token: str
    scope: str
    expires_in: int


class LinkedinParams(BaseModel):
    response_type: str
    client_id: str
    state: str
    scope: str
    redirect_uri: str


class OAuthCallbackParams(BaseModel):
    """OAuth callback query parameters; FastAPI will validate and reject invalid requests."""
    code: str = Field(..., description="Authorization code from LinkedIn")
    state: str = Field(..., description="State parameter encoded with user_id")


class StoredToken(BaseModel):
    """Token document stored in MongoDB with metadata. Created_at is auto-generated, expires_at computed from expires_in."""
    access_token: str
    scope: str
    expires_in: int
    user_id: str = Field(..., description="User ID associated with this token")
    created_at: int = Field(default_factory=lambda: int(time.time()), description="Unix timestamp of token creation")

    @computed_field
    @property
    def expires_at(self) -> Optional[int]:
        """Computed field: token expiry time (created_at + expires_in)."""
        return self.created_at + self.expires_in if self.expires_in else None


class StoredTokenOut(StoredToken):
    """Token document returned from MongoDB, including optional stringified _id."""
    id: Optional[str] = Field(default=None, alias="_id")

    model_config = {
        "populate_by_name": True,
        "allow_population_by_field_name": True,
    }
