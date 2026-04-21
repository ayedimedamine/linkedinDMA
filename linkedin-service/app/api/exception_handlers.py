"""Centralized exception handlers for FastAPI application.

This module contains all custom exception handlers that map application
exceptions to appropriate HTTP responses with proper status codes.
"""
import logging
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import HTTPException as StarletteHTTPException

from ..core.exceptions import (
    NotFoundError,
    AuthenticationError,
    InvalidStateError,
    MissingTokenError,
    ExpiredTokenError,
    ExternalServiceError,
    ValidationError,
    MissingParameterError,
    LinkedInAPIError,
    LinkedInRateLimitError,
    LinkedInAuthenticationError,
    LinkedInServerError,
    LinkedInRequestError,
    LinkedInTimeoutError,
)
from .schemas import ErrorResponse

logger = logging.getLogger("app.exception_handlers")


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle standard HTTP exceptions from FastAPI/Starlette."""
    payload = ErrorResponse(error="http_error", detail=str(exc.detail)).dict()
    # Important: Propagate headers (e.g. WWW-Authenticate for Basic Auth)
    return JSONResponse(
        status_code=exc.status_code, 
        content=payload,
        headers=exc.headers
    )


async def not_found_exception_handler(request: Request, exc: NotFoundError):
    """Handle resource not found errors (404)."""
    payload = ErrorResponse(error="not_found", detail=str(exc)).dict()
    return JSONResponse(status_code=404, content=payload)


async def missing_token_exception_handler(request: Request, exc: MissingTokenError):
    """Handle missing OAuth token errors (401)."""
    payload = ErrorResponse(error="missing_token", detail=str(exc)).dict()
    return JSONResponse(status_code=401, content=payload)


async def expired_token_exception_handler(request: Request, exc: ExpiredTokenError):
    """Handle expired OAuth token errors (401)."""
    payload = ErrorResponse(error="expired_token", detail=str(exc)).dict()
    return JSONResponse(status_code=401, content=payload)


async def authentication_exception_handler(request: Request, exc: AuthenticationError):
    """Handle general authentication errors (401)."""
    payload = ErrorResponse(error="authentication_error", detail=str(exc)).dict()
    return JSONResponse(status_code=401, content=payload)


async def invalid_state_exception_handler(request: Request, exc: InvalidStateError):
    """Handle invalid OAuth state parameter errors (400)."""
    payload = ErrorResponse(error="invalid_state", detail=str(exc)).dict()
    return JSONResponse(status_code=400, content=payload)


async def missing_parameter_exception_handler(request: Request, exc: MissingParameterError):
    """Handle missing required parameter errors (400)."""
    payload = ErrorResponse(error="missing_parameter", detail=str(exc)).dict()
    return JSONResponse(status_code=400, content=payload)


async def validation_exception_handler(request: Request, exc: ValidationError):
    """Handle validation errors (400)."""
    payload = ErrorResponse(error="validation_error", detail=str(exc)).dict()
    return JSONResponse(status_code=400, content=payload)


async def external_service_exception_handler(request: Request, exc: ExternalServiceError):
    """Handle external service errors (502)."""
    payload = ErrorResponse(error="external_service_error", detail=str(exc)).dict()
    return JSONResponse(status_code=502, content=payload)


async def linkedin_rate_limit_exception_handler(request: Request, exc: LinkedInRateLimitError):
    """Handle LinkedIn rate limit exceeded errors (429)."""
    payload = ErrorResponse(error="rate_limit_exceeded", detail=str(exc)).dict()
    return JSONResponse(status_code=429, content=payload)


async def linkedin_authentication_exception_handler(request: Request, exc: LinkedInAuthenticationError):
    """Handle LinkedIn authentication errors (401)."""
    payload = ErrorResponse(error="linkedin_authentication_error", detail=str(exc)).dict()
    return JSONResponse(status_code=401, content=payload)


async def linkedin_server_exception_handler(request: Request, exc: LinkedInServerError):
    """Handle LinkedIn server errors (502)."""
    payload = ErrorResponse(error="linkedin_server_error", detail=str(exc)).dict()
    return JSONResponse(status_code=502, content=payload)


async def linkedin_timeout_exception_handler(request: Request, exc: LinkedInTimeoutError):
    """Handle LinkedIn timeout errors (504)."""
    payload = ErrorResponse(error="linkedin_timeout", detail=str(exc)).dict()
    return JSONResponse(status_code=504, content=payload)


async def linkedin_request_exception_handler(request: Request, exc: LinkedInRequestError):
    """Handle LinkedIn request errors (502)."""
    payload = ErrorResponse(error="linkedin_request_error", detail=str(exc)).dict()
    return JSONResponse(status_code=502, content=payload)


async def linkedin_api_exception_handler(request: Request, exc: LinkedInAPIError):
    """Handle general LinkedIn API errors with dynamic status codes."""
    status_code = exc.status_code or 502
    payload = ErrorResponse(error="linkedin_api_error", detail=str(exc)).dict()
    return JSONResponse(status_code=status_code, content=payload)


async def generic_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions (500)."""
    logger.exception("Unhandled exception")
    payload = ErrorResponse(error="internal_error", detail=str(exc)).dict()
    return JSONResponse(status_code=500, content=payload)


def register_exception_handlers(app):
    """Register all exception handlers with the FastAPI application.
    
    Args:
        app: FastAPI application instance
    """
    # Standard HTTP exceptions
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    
    # Resource not found
    app.add_exception_handler(NotFoundError, not_found_exception_handler)
    
    # Authentication errors
    app.add_exception_handler(MissingTokenError, missing_token_exception_handler)
    app.add_exception_handler(ExpiredTokenError, expired_token_exception_handler)
    app.add_exception_handler(AuthenticationError, authentication_exception_handler)
    
    # Validation errors
    app.add_exception_handler(InvalidStateError, invalid_state_exception_handler)
    app.add_exception_handler(MissingParameterError, missing_parameter_exception_handler)
    app.add_exception_handler(ValidationError, validation_exception_handler)
    
    # External service errors
    app.add_exception_handler(ExternalServiceError, external_service_exception_handler)
    
    # LinkedIn-specific errors
    app.add_exception_handler(LinkedInRateLimitError, linkedin_rate_limit_exception_handler)
    app.add_exception_handler(LinkedInAuthenticationError, linkedin_authentication_exception_handler)
    app.add_exception_handler(LinkedInServerError, linkedin_server_exception_handler)
    app.add_exception_handler(LinkedInTimeoutError, linkedin_timeout_exception_handler)
    app.add_exception_handler(LinkedInRequestError, linkedin_request_exception_handler)
    app.add_exception_handler(LinkedInAPIError, linkedin_api_exception_handler)
    
    # Generic fallback
    app.add_exception_handler(Exception, generic_exception_handler)
