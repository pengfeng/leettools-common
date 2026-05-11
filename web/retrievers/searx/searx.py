from typing import Any

import requests

from leettools.common.logging import logger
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


class SearxSearch(AbstractRetriever):
    """
    Searx Search Retriever
    """

    def __init__(self, config: RetrieverConfig) -> None:
        super().__init__(config)
        self.searx_url = config.api_url or "https://baresearch.org/"

    def retrieve_search_result(
        self,
        search_keywords: str,
        search_params: dict[str, Any] | None = None,
        display_logger: EventLogger | None = logger(),
    ) -> list[SearchResult]:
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

        results = _search_searx_advanced(
            search_keywords,
            searx_url=self.searx_url,
            max_results=max_results,
            categories=None,
            time_range=None,
            sites=None,
            display_logger=display_logger,
        )
        return [
            SearchResult(href=r["link"], title=r["title"], snippet=r["snippet"]) for r in results
        ]


def _search_searx_advanced(
    query: str,
    searx_url: str,
    max_results: int = 10,
    categories: list[str] | None = None,
    time_range: str | None = None,
    sites: list[str] | None = None,
    display_logger: EventLogger | None = None,
) -> list[dict[str, str]]:
    """
    Advanced search using Searx with optional date range and target sites.
    """
    if display_logger is None:
        display_logger = logger()

    search_url = f"{searx_url}/search"
    params: dict[str, Any] = {"q": query, "format": "json", "count": max_results}

    if categories:
        params["categories"] = ",".join(categories)

    if time_range:
        params["time_range"] = time_range

    if sites:
        site_query = " OR ".join([f"site:{site}" for site in sites])
        params["q"] = f"{query} {site_query}"

    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

    try:
        response = requests.get(search_url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        search_results = response.json()
        return [
            {
                "title": result.get("title"),
                "link": result.get("url"),
                "snippet": result.get("content"),
            }
            for result in search_results.get("results", [])
        ]
    except requests.exceptions.HTTPError as e:
        display_logger.warning(f"HTTP error occurred: {e} - Response content: {response.text}")

    return []
