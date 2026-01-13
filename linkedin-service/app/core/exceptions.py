"""Centralized exception definitions for the LinkedIn service application.

All custom exceptions should be defined here and imported by other modules.
"""


# Base exception
class LinkedInServiceError(Exception):
    """Base exception for all LinkedIn service errors."""
    pass


# Authentication & Authorization Exceptions
class AuthenticationError(LinkedInServiceError):
    """Raised when authentication fails or token is invalid/expired."""
    pass


class InvalidStateError(LinkedInServiceError):
    """Raised when OAuth state parameter is invalid or cannot be decoded."""
    pass


class MissingTokenError(AuthenticationError):
    """Raised when access token is missing for a user."""
    pass


class ExpiredTokenError(AuthenticationError):
    """Raised when access token has expired."""
    pass


# Resource Not Found Exceptions
class NotFoundError(LinkedInServiceError):
    """Base exception for resource not found errors."""
    pass


class BioNotFoundError(NotFoundError):
    """Raised when bio data is not found for a user."""
    pass


class SkillsNotFoundError(NotFoundError):
    """Raised when skills data is not found for a user."""
    pass


class CertificationsNotFoundError(NotFoundError):
    """Raised when certifications data is not found for a user."""
    pass


class OccupationsNotFoundError(NotFoundError):
    """Raised when occupations data is not found for a user."""
    pass


class EducationsNotFoundError(NotFoundError):
    """Raised when educations data is not found for a user."""
    pass


class MediaNotFoundError(NotFoundError):
    """Raised when media data is not found for a user."""
    pass


class TaskNotFoundError(NotFoundError):
    """Raised when a background task is not found."""
    pass


# External Service Exceptions
class ExternalServiceError(LinkedInServiceError):
    """Raised when external service (like LinkedIn API) fails."""
    pass


class LinkedInAPIError(ExternalServiceError):
    """Raised when LinkedIn API returns an error."""
    def __init__(self, message: str, status_code: int = None, response_data: dict = None):
        self.status_code = status_code
        self.response_data = response_data
        super().__init__(message)


class LinkedInRateLimitError(LinkedInAPIError):
    """Raised when LinkedIn API rate limit is exceeded (429)."""
    pass


class LinkedInAuthenticationError(LinkedInAPIError):
    """Raised when LinkedIn API authentication fails (401)."""
    pass


class LinkedInServerError(LinkedInAPIError):
    """Raised when LinkedIn API server error occurs (5xx)."""
    pass


class LinkedInRequestError(ExternalServiceError):
    """Raised when request to LinkedIn API fails due to network or connection issues."""
    pass


class LinkedInTimeoutError(LinkedInRequestError):
    """Raised when LinkedIn API request times out."""
    pass


# Validation Exceptions
class ValidationError(LinkedInServiceError):
    """Raised when validation fails."""
    pass


class MissingParameterError(ValidationError):
    """Raised when a required parameter is missing."""
    pass
