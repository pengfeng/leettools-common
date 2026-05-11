from typing import Any

from tavily import TavilyClient

from leettools.common import exceptions
from leettools.common.logging.event_logger import EventLogger
from leettools.common.utils import config_utils
from leettools.common.web.retrievers.config import (
    PARAM_DAYS_LIMIT,
    PARAM_SEARCH_MAX_RESULTS,
    RetrieverConfig,
)
from leettools.common.web.retrievers.retriever import AbstractRetriever
from leettools.common.web.schemas.search_result import SearchResult
from leettools.common.web.search_utils import validate_search_paras


class TavilySearch(AbstractRetriever):
    """
    Tavily API Retriever
    """

    def __init__(self, config: RetrieverConfig) -> None:
        super().__init__(config)
        if not config.api_key:
            raise exceptions.UnexpectedCaseException(
                "Tavily API key is required. Set TAVILY_API_KEY in user settings or "
                "TAVILY_API_KEY environment variable."
            )
        self.client = TavilyClient(config.api_key)

    def retrieve_search_result(
        self,
        search_keywords: str,
        search_params: dict[str, Any] | None = None,
        display_logger: EventLogger | None = None,
    ) -> list[SearchResult]:
        if display_logger is None:
            display_logger = self.logger

        if search_params is None:
            search_params = {}

        topic = config_utils.get_str_option_value(
            options=search_params,
            option_name="tavily_search_topic",
            default_value="general",
            display_logger=display_logger,
        )

        days_limit = config_utils.get_int_option_value(
            options=search_params,
            option_name=PARAM_DAYS_LIMIT,
            default_value=0,
            display_logger=display_logger,
        )
        max_results_in = config_utils.get_int_option_value(
            options=search_params,
            option_name=PARAM_SEARCH_MAX_RESULTS,
            default_value=10,
            display_logger=display_logger,
        )
        _, max_results = validate_search_paras(
            days_limit=days_limit,
            max_results=max_results_in,
            max_results_cap=self.config.search_max_results_cap,
            display_logger=display_logger,
        )

        results = self.client.search(
            search_keywords,
            search_depth="basic",
            max_results=max_results,
            topic=topic,
        )

        sources = results.get("results", [])
        if not sources:
            raise exceptions.UnexpectedCaseException("No results found with Tavily API search.")

        return [SearchResult(href=obj["url"], snippet=obj["content"]) for obj in sources]
