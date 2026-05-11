"""X / Twitter API-specific exceptions."""

from __future__ import annotations

from typing import Any

from leettools.common.exceptions import EdsExceptionBase


class TwitterException(EdsExceptionBase):
    """Base class for all X / Twitter client exceptions."""


class TwitterConfigurationException(TwitterException):
    def __init__(self, detail: str):
        super().__init__(f"Invalid X API client configuration: {detail}")


class TwitterTransportException(TwitterException):
    def __init__(self, operation: str, detail: str):
        super().__init__(f"X API transport error during {operation}: {detail}")


class TwitterAuthenticationException(TwitterException):
    def __init__(self, detail: str = "Missing or invalid bearer token"):
        super().__init__(f"X API authentication failed: {detail}")


class TwitterApiException(TwitterException):
    def __init__(
        self,
        *,
        status_code: int,
        detail: str,
        title: str | None = None,
        errors: list[dict[str, Any]] | None = None,
        response_body: dict[str, Any] | None = None,
        rate_limit_reset: int | None = None,
        rate_limit_remaining: int | None = None,
    ):
        message = f"X API request failed with status {status_code}: {detail}"
        if title:
            message = f"{message} ({title})"
        super().__init__(message)
        self.status_code = status_code
        self.detail = detail
        self.title = title
        self.errors = errors or []
        self.response_body = response_body or {}
        self.rate_limit_reset = rate_limit_reset
        self.rate_limit_remaining = rate_limit_remaining


class TwitterRateLimitException(TwitterApiException):
    def __init__(
        self,
        *,
        detail: str = "Rate limit exceeded",
        title: str | None = None,
        errors: list[dict[str, Any]] | None = None,
        response_body: dict[str, Any] | None = None,
        rate_limit_reset: int | None = None,
        rate_limit_remaining: int | None = None,
    ):
        super().__init__(
            status_code=429,
            detail=detail,
            title=title,
            errors=errors,
            response_body=response_body,
            rate_limit_reset=rate_limit_reset,
            rate_limit_remaining=rate_limit_remaining,
        )
