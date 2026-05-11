from typing import Any

from firecrawl import FirecrawlApp

from leettools.common import exceptions
from leettools.common.logging.event_logger import EventLogger
from leettools.common.utils import config_utils
from leettools.common.web.retrievers.config import (
    PARAM_SEARCH_MAX_RESULTS,
    RetrieverConfig,
)
from leettools.common.web.retrievers.retriever import AbstractRetriever
from leettools.common.web.schemas.search_result import SearchResult

DEFAULT_FIRECRAWL_API_URL = "https://api.firecrawl.dev"


class FirecrawlSearch(AbstractRetriever):
    """
    Firecrawl Search Retriever
    """

    def __init__(self, config: RetrieverConfig) -> None:
        super().__init__(config)
        if not config.api_key:
            raise exceptions.UnexpectedCaseException(
                "Firecrawl API key is required. Set FIRECRAWL_API_KEY in user settings or "
                "FIRECRAWL_API_KEY environment variable."
            )
        api_url = config.api_url or DEFAULT_FIRECRAWL_API_URL
        self.app = FirecrawlApp(api_key=config.api_key, api_url=api_url)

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

        limit = config_utils.get_int_option_value(
            options=search_params,
            option_name=PARAM_SEARCH_MAX_RESULTS,
            default_value=10,
            display_logger=display_logger,
        )

        search_results: list[SearchResult] = []
        try:
            search_result_dict: dict[str, Any] = self.app.search(
                query=search_keywords, params={"limit": limit}
            )
            if search_result_dict.get("success", False):
                result_list = search_result_dict.get("data", [])
                if isinstance(result_list, list):
                    for data in result_list:
                        if not isinstance(data, dict):
                            self.logger.warning(
                                f"The search result from Firecrawl is not a dictionary: {data}"
                            )
                            continue
                        url = data.get("url", None)
                        if url:
                            search_result = SearchResult(
                                href=url,
                                title=data.get("title", ""),
                                snippet=data.get("description", ""),
                            )
                            search_results.append(search_result)
                        else:
                            self.logger.warning(
                                f"The search result from Firecrawl does not have a URL: {data}"
                            )
                else:
                    self.logger.warning(
                        f"The search result from Firecrawl is not a list: {result_list}"
                    )
        except Exception as e:
            self.logger.error(f"Failed to retrieve search results from Firecrawl: {e}")
        return search_results
