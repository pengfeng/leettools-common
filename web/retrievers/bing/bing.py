from typing import Any

import requests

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


class BingSearch(AbstractRetriever):
    """
    Bing Search API Retriever
    """

    def __init__(self, config: RetrieverConfig) -> None:
        super().__init__(config)
        self.base_url = "https://api.bing.microsoft.com/v7.0/search"
        self.bing_search_api_key = config.bing_search_api_key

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

        days_limit_in = config_utils.get_int_option_value(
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
        days_limit, max_results = validate_search_paras(
            days_limit=days_limit_in,
            max_results=max_results_in,
            max_results_cap=self.config.search_max_results_cap,
            display_logger=display_logger,
        )

        headers = {"Ocp-Apim-Subscription-Key": self.bing_search_api_key}

        actual_max_results = int(max_results / 0.6)
        params = {
            "q": search_keywords,
            "count": actual_max_results,
            "mkt": "zh-CN",
            "freshness": ("Day" if days_limit == 1 else "Week" if days_limit <= 7 else "Month"),
            "responseFilter": "Webpages",
        }

        response = requests.get(self.base_url, headers=headers, params=params)

        display_logger.info(f"Bing Search API request URL: {response.url}")

        response.raise_for_status()
        search_results = response.json()
        results = []
        if "webPages" in search_results and "value" in search_results["webPages"]:
            for item in search_results["webPages"]["value"]:
                result = SearchResult(
                    href=item["url"],
                    title=item.get("name"),
                    snippet=item.get("snippet"),
                )
                results.append(result)

        return results
