"""Generic retriever abstract base and factory.

Common retrievers know nothing about ``Context``, ``Org``, ``KnowledgeBase``,
``User``, or flow options. They are configured by a :class:`RetrieverConfig`
and accept a generic ``search_params: dict[str, Any]`` keyed by the
``PARAM_*`` constants in :mod:`leettools.common.web.retrievers.config`.

The leettools-side adapters at ``leettools.common.web.retrievers`` build the config
from ``Context`` and delegate ``retrieve_search_result`` calls here.
"""

import asyncio
from abc import ABC, abstractmethod
from typing import Any

from leettools.common.logging import logger
from leettools.common.logging.event_logger import EventLogger
from leettools.common.utils import factory_util
from leettools.common.web.retrievers.config import RetrieverConfig
from leettools.common.web.schemas.search_result import SearchResult


class AbstractRetriever(ABC):
    """Abstract base class for all generic retriever implementations."""

    def __init__(self, config: RetrieverConfig) -> None:
        """Initialize the retriever with a :class:`RetrieverConfig`."""
        self.config = config
        self.logger = logger()

    @abstractmethod
    def retrieve_search_result(
        self,
        search_keywords: str,
        search_params: dict[str, Any] | None = None,
        display_logger: EventLogger | None = None,
    ) -> list[SearchResult]:
        """Retrieve search results for the given keywords."""

    async def async_retrieve_search_result(
        self,
        search_keywords: str,
        search_params: dict[str, Any] | None = None,
        display_logger: EventLogger | None = None,
    ) -> list[SearchResult]:
        """Async wrapper that runs :meth:`retrieve_search_result` in a thread."""
        return await asyncio.to_thread(
            self.retrieve_search_result, search_keywords, search_params, display_logger
        )


def create_retriever(config: RetrieverConfig) -> AbstractRetriever:
    """Instantiate a retriever based on ``config.retriever_type``.

    Resolution rules:
        - If ``retriever_type`` contains a ``.`` it is treated as a fully
          qualified module path; the module must contain a single
          ``AbstractRetriever`` subclass.
        - Otherwise it is resolved as
          ``leettools.common.web.retrievers.<retriever_type>.<retriever_type>``.
    """
    retriever_type = config.retriever_type
    if "." not in retriever_type:
        module_name = f"{__package__}.{retriever_type}.{retriever_type}"
    else:
        module_name = retriever_type

    return factory_util.create_object(
        module_name,
        AbstractRetriever,
        config=config,
    )
