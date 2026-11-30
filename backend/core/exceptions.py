"""Shared application-level domain exception types."""


class AppError(Exception):
    """Base application exception carrying a safe client-facing message."""

    def __init__(self, message: str = "Application error") -> None:
        super().__init__(message)
        self.message = message


class AuthenticationError(AppError):
    """Raised when authentication credentials are missing, invalid, or expired."""


class AuthorizationError(AppError):
    """Raised when an authenticated principal lacks required permissions."""


class ServiceUnavailableError(AppError):
    """Raised when a backing infrastructure service cannot be reached."""

