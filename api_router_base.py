from __future__ import annotations

from abc import ABC
from typing import Any

from fastapi import APIRouter, Request

from leettools.common.logging import logger


class AbstractAuthorizer(ABC):
    """
    Abstract class for authorizer. The authorizer is responsible for determining
    whether user can perform certain operations.
    """

    pass


class APIRouterBase(APIRouter):
    """Shared FastAPI router base with optional injected context/settings/auth."""

    def __init__(
        self,
        *args,
        context: Any | None = None,
        settings: Any | None = None,
        auth: AbstractAuthorizer | None = None,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.context = context
        self.settings = settings if settings is not None else getattr(context, "settings", None)
        self._auth = auth

    @property
    def auth(self) -> AbstractAuthorizer:
        """Resolve authorizer from injected instance or router context."""
        if self._auth is not None:
            return self._auth
        if self.context is None:
            raise RuntimeError("Router auth is unavailable without injected auth or context")
        self._auth = self.context.get_authorizer()
        return self._auth

    async def get_locale(self, request: Request) -> str:
        default_lang = "en"
        if self.settings is not None:
            default_lang = getattr(self.settings, "DEFAULT_LANGUAGE", default_lang)
        lang = request.headers.get("accept-language", None)
        if lang is None:
            lang = request.headers.get("Accept-Language", default_lang)
        lang = lang.split(",")[0]
        logger().noop(f"[DependencyInjection]get_locale accept-language: {lang}", noop_lvl=2)
        return lang
