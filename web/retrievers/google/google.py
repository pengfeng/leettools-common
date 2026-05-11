import json
import urllib.parse
from typing import Any

import requests

from leettools.common import exceptions
from leettools.common.logging.event_logger import EventLogger
from leettools.common.utils import config_utils, file_utils
from leettools.common.utils.file_utils import redact_api_key
from leettools.common.web.retrievers.config import (
    PARAM_DAYS_LIMIT,
    PARAM_EXCLUDED_SITES,
    PARAM_IMAGE_SEARCH,
    PARAM_SEARCH_ITERATION,
    PARAM_SEARCH_MAX_RESULTS,
    PARAM_TARGET_SITE,
    RetrieverConfig,
)
from leettools.common.web.retrievers.retriever import AbstractRetriever
from leettools.common.web.schemas.search_result import SearchResult
from leettools.common.web.search_utils import validate_search_paras

DEFAULT_GOOGLE_SEARCH_URL = "https://www.googleapis.com/customsearch/v1"


class GoogleSearch(AbstractRetriever):
    """
    Google Search Retriever
    """

    def __init__(self, config: RetrieverConfig) -> None:
        super().__init__(config)
        self.api_key = config.api_key or "dummy_google_api_key"
        self.cx_key = config.secondary_key or "dummy_google_cx_key"
        self.google_url_base = config.api_url or DEFAULT_GOOGLE_SEARCH_URL

    def get_direct_result_with_search_params(
        self,
        query: str,
        start: int,
        count: int,
        search_params: dict[str, Any],
        display_logger: EventLogger,
    ) -> dict[str, Any]:
        """
        Get the direct Google search API result. The result here is not persisted
        anywhere; use :meth:`retrieve_search_result` if you want the configured
        ``save_result_callback`` to fire.
        """
        url_base, redacted_url_base = self._get_search_base_url(
            query, search_params, display_logger
        )
        if count < 1 or count > 10:
            display_logger.warning(f"Count must be between 1 and 10, got {count}")
            count = 10
        extra_url_paras = f"&start={start}&num={count}"

        url = f"{url_base}{extra_url_paras}"
        redacted_url = f"{redacted_url_base}{extra_url_paras}"

        if not self.config.do_real_web_search:
            display_logger.debug(
                "Using empty result for get_direct_result_from_url as do_real_web_search is False."
            )
            return {}

        display_logger.debug(f"Getting direct result from URL: {redacted_url}")
        resp = requests.get(url)
        resp_json = resp.json()
        display_logger.noop(f"Google API response: {resp_json}", noop_lvl=2)
        return resp_json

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

    def _save_result_to_db(self, href: str, result: dict[str, Any]) -> None:
        if self.config.save_result_callback is None:
            return
        try:
            self.config.save_result_callback(href, result)
        except Exception as e:
            self.logger.error(f"Error invoking save_result_callback: {e}")

    def _get_search_base_url(
        self, query: str, search_params: dict[str, Any], display_logger: EventLogger
    ) -> tuple[str, str]:
        display_logger.info(f"Google search with query: {query}...")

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
        days_limit, _ = validate_search_paras(
            days_limit=days_limit_in,
            max_results=max_results_in,
            max_results_cap=self.config.search_max_results_cap,
            display_logger=display_logger,
        )

        if days_limit == 0:
            date_restrict = ""
        else:
            date_restrict = f"&dateRestrict=d{days_limit}"

        target_site = config_utils.get_str_option_value(
            options=search_params,
            option_name=PARAM_TARGET_SITE,
            default_value=None,
            display_logger=display_logger,
        )
        target_site_filter = f"&siteSearch={target_site}&siteSearchFilter=i" if target_site else ""

        image_search = config_utils.get_bool_option_value(
            options=search_params,
            option_name=PARAM_IMAGE_SEARCH,
            default_value=False,
            display_logger=display_logger,
        )
        image_search_flag = "&searchType=image" if image_search else ""

        escaped_query = urllib.parse.quote(query)
        url_base = f"{self.google_url_base}?key={self.api_key}&cx={self.cx_key}&q={escaped_query}"
        redacted_url_base = (
            f"{self.google_url_base}?key={redact_api_key(self.api_key)}"
            f"&cx={redact_api_key(self.cx_key)}&q={escaped_query}"
        )
        display_logger.debug(f"Google API request: {redacted_url_base}")

        base_paras = f"&safe=active{date_restrict}{target_site_filter}{image_search_flag}"

        url = f"{url_base}{base_paras}"
        redacted_url = f"{redacted_url_base}{base_paras}"

        return url, redacted_url

    def _retrieve(
        self,
        query: str,
        search_params: dict[str, Any],
        display_logger: EventLogger,
    ) -> list[SearchResult]:
        url_base, redacted_url_base = self._get_search_base_url(
            query, search_params, display_logger
        )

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
        _, max_results = validate_search_paras(
            days_limit=days_limit_in,
            max_results=max_results_in,
            max_results_cap=self.config.search_max_results_cap,
            display_logger=display_logger,
        )

        excluded_sites_value = config_utils.get_str_option_value(
            options=search_params,
            option_name=PARAM_EXCLUDED_SITES,
            default_value=None,
            display_logger=display_logger,
        )

        if excluded_sites_value is None:
            excluded_sites: list[str] = []
        else:
            if isinstance(excluded_sites_value, list):
                excluded_sites = excluded_sites_value
            elif isinstance(excluded_sites_value, str):
                excluded_sites = excluded_sites_value.split(",")
            else:
                raise exceptions.ConfigItemValueException(
                    config_item=f"search_params.{PARAM_EXCLUDED_SITES}",
                    value=excluded_sites_value,
                )

        max_iteration = config_utils.get_int_option_value(
            options=search_params,
            option_name=PARAM_SEARCH_ITERATION,
            default_value=3,
            display_logger=display_logger,
        )

        if max_iteration == 0:
            display_logger.warning(
                "Max iteration is set to 0, which means no search will be performed."
                "Setting it to default value 3."
            )
            max_iteration = 3

        start = 1
        iteration = 0
        search_results: list[SearchResult] = []
        last_iteration_filled = True

        display_logger.debug(f"Google API request: {redacted_url_base}")

        while (
            len(search_results) < max_results
            and iteration < max_iteration
            and last_iteration_filled
        ):
            iteration += 1

            extra_url_paras = f"&start={start}"

            url = f"{url_base}{extra_url_paras}"
            redacted_url = f"{redacted_url_base}{extra_url_paras}"

            if not self.config.do_real_web_search:
                display_logger.debug(
                    "Skipping real Google API request as do_real_web_search is False."
                )
                results = [
                    {
                        "link": "https://www.google.com",
                        "title": "Google dummy result",
                        "snippet": "Google dummy result for testing",
                    }
                ]
            elif search_params.get("flow_type", None) == "dummy":
                display_logger.debug(
                    "Using dummy Google API request as search_params.flow_type is dummy."
                )
                results = [
                    {
                        "link": "https://www.google.com",
                        "title": "Google dummy result",
                        "snippet": "Google dummy result for testing",
                    }
                ]
            else:
                results = self._process_url(url, redacted_url, display_logger)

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
                    display_logger.warning(f"Search result link missing: {result}")
                    continue

                self._save_result_to_db(href, result)

                if "youtube.com" in href or "youtu.be" in href:
                    display_logger.debug(f"Youtube search result link skipped: {href}")
                    continue

                base_domain = file_utils.get_base_domain(href)
                if excluded_sites is not None and base_domain in excluded_sites:
                    display_logger.debug(f"{href} in excluded site: {base_domain}")
                    continue

                display_logger.debug(f"Search result link: {href}")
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

    def _process_url(
        self, url: str, redacted_url: str, display_logger: EventLogger
    ) -> list[dict[str, Any]] | None:
        """Issue the Google CSE request and return the parsed ``items`` list."""
        resp = requests.get(url)

        if resp is None:
            display_logger.warning(f"No response from Google API for request {redacted_url}.")
            return None

        display_logger.debug(f"Google API response: {resp.text[:500]}...")

        search_results_dict = None
        try:
            search_results_dict = json.loads(resp.text)
            if search_results_dict is not None:
                if "error" in search_results_dict:
                    display_logger.warning(
                        f"Error in Google API response {search_results_dict['error']}"
                    )
                    return None
                if "searchInformation" in search_results_dict:
                    total_results = search_results_dict["searchInformation"].get("totalResults", 0)
                    display_logger.debug(f"Total search results: {total_results}")
                    if total_results == 0:
                        display_logger.warning("Search returned 0 results.")
                        return None
        except Exception as e:
            display_logger.error(f"Error parsing Google API response: {e}")
            display_logger.error(f"Google API request url: {redacted_url}")
            display_logger.error(f"Google API response: {resp.text}")
            return None
        if search_results_dict is None or len(search_results_dict) == 0:
            display_logger.warning("search_results_dict is None or empty, which should not happen.")
            return None

        results = search_results_dict.get("items", [])
        if results is None or len(results) == 0:
            display_logger.warning("No 'items' field in resp.text.")
            return None
        return results
