from typing import Any

from duckduckgo_search import DDGS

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


class Duckduckgo(AbstractRetriever):
    """
    Duckduckgo API Retriever
    """

    def __init__(self, config: RetrieverConfig) -> None:
        super().__init__(config)
        self.ddg = DDGS()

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

        display_logger.info(f"Searching with query {search_keywords}...")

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

        ddgs_gen = self.ddg.text(search_keywords, region="wt-wt", max_results=max_results)

        search_results = []
        for result in ddgs_gen:
            search_result = SearchResult(
                href=result["href"], title=result["title"], snippet=result["body"]
            )
            search_results.append(search_result)
        return search_results
