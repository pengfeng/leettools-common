import urllib.parse
from typing import Any

from leettools.common.logging.event_logger import EventLogger
from leettools.common.utils import config_utils
from leettools.common.utils.file_utils import redact_api_key
from leettools.common.web.retrievers.config import (
    PARAM_DAYS_LIMIT,
    PARAM_SEARCH_MAX_RESULTS,
    RetrieverConfig,
)
from leettools.common.web.retrievers.google.google import GoogleSearch
from leettools.common.web.retrievers.retriever import AbstractRetriever
from leettools.common.web.schemas.search_result import SearchResult
from leettools.common.web.search_utils import validate_search_paras


class GooglePatentSearch(AbstractRetriever):
    """
    Google Patent Search Retriever.

    Re-uses Google's CSE response parser via composition.
    """

    def __init__(self, config: RetrieverConfig) -> None:
        super().__init__(config)
        # Compose a GoogleSearch instance solely to reuse its _process_url helper.
        self._google = GoogleSearch(config)
        self.api_key = config.api_key or "dummy_google_api_key"
        self.cx_key = config.secondary_key or "dummy_google_cx_key"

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

        return self._retrieve(search_keywords, search_params, display_logger)

    def _retrieve(
        self,
        query: str,
        search_params: dict[str, Any],
        display_logger: EventLogger,
    ) -> list[SearchResult]:
        display_logger.info(f"Searching with query {query}...")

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

        date_restrict = "" if days_limit == 0 else f"&dateRestrict=d{days_limit}"

        iteration = 0
        start = 1
        search_results: list[SearchResult] = []
        last_iteration_filled = True

        escaped_query = urllib.parse.quote(query)
        url_base = (
            f"https://www.googleapis.com/customsearch/v1?key={self.api_key}"
            f"&cx={self.cx_key}&q={escaped_query}"
        )
        redacted_url_base = (
            f"https://www.googleapis.com/customsearch/v1?key={redact_api_key(self.api_key)}"
            f"&cx={redact_api_key(self.cx_key)}&q={escaped_query}"
        )

        while len(search_results) < max_results and last_iteration_filled:
            iteration += 1

            url_paras = f"&safe=active&start={start}{date_restrict}"

            url = f"{url_base}{url_paras}"
            redacted_url = f"{redacted_url_base}{url_paras}"

            results = self._google._process_url(
                url=url,
                redacted_url=redacted_url,
                display_logger=display_logger,
            )
            if results is None:
                display_logger.warning(
                    f"[Iteration{iteration}] Failed Google API request for {redacted_url}."
                )
                return search_results

            if len(results) < 10:
                last_iteration_filled = False

            for result in results:
                href = result.get("link", None)
                if href is None or href == "":
                    self.logger.warning(f"Search result link missing: {result}")
                    continue

                self.logger.info(f"Search result link: {href}")
                search_result = SearchResult(
                    href=href,
                    title=result.get("title", None),
                    snippet=result.get("snippet", None),
                )
                search_results.append(search_result)
                if len(search_results) >= max_results:
                    break
            start += 10

        return search_results
