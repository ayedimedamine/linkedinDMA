from pydantic import BaseModel, Field, HttpUrl
from typing import Optional
from typing import List, Any
from app.domains.base.domain_enum import DomainEnum
# class LoginParams(BaseModel):
#     state: str = Field(description="OAuth state parameter", required=True)


class LoginResponse(BaseModel):
    auth_url: HttpUrl


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[str]


class CallbackResponse(BaseModel):
    state: Optional[str]   
    message: Optional[str]


class BioRequest(BaseModel):
    access_token: Optional[str] = Field(None, description="LinkedIn access token (Bearer). If omitted, uses test token from config")
    start: int = Field(0, ge=0)
    count: int = Field(10, ge=1, le=100)
    domain: DomainEnum = Field(DomainEnum.PROFILE)
    version: Optional[str] = Field(None, description="Linkedin-Version header value")


