"""Generic, no-llmeds-deps web scraper orchestrator.

This module provides a :class:`WebScraper` that runs the per-URL scraper
selection from :func:`leettools.common.web.scrapers.scraper.get_scraper`
across a list of URLs and writes their content to disk under a caller-
supplied output root.

The leettools-side ``leettools.common.web.web_scraper.WebScraper`` is a thin
façade that builds the required kwargs (output root, default/fallback
scraper types, per-scraper init kwargs like Firecrawl API key) from a
``Context`` and delegates to this class.
"""

import os
import traceback
from concurrent.futures.thread import ThreadPoolExecutor
from functools import partial

import requests

from leettools.common.consts.return_code import ReturnCode
from leettools.common.logging import logger
from leettools.common.logging.event_logger import EventLogger
from leettools.common.utils import url_utils
from leettools.common.web.schemas.scrape_result import ScrapeResult
from leettools.common.web.scrapers.scraper import get_scraper


class WebScraper:
    """Scraper orchestrator: per-URL get_scraper + retry-with-fallback + save to disk."""

    def __init__(
        self,
        *,
        output_root: str,
        default_scraper_type: str,
        fallback_scraper_type: str | None = None,
        user_agent: str | None = None,
        scraper_init_kwargs: dict[str, dict] | None = None,
        display_logger: EventLogger | None = None,
    ) -> None:
        """Initialize the orchestrator.

        Args:
            output_root: Root directory under which per-domain subfolders
                are created and content is written.
            default_scraper_type: Scraper to use when no URL-specific
                rule matches.
            fallback_scraper_type: Scraper to retry with when the default
                returns a non-SUCCESS rtn_code. Skipped when ``None``.
            user_agent: User-Agent header for the underlying ``requests`` session.
            scraper_init_kwargs: Per-scraper-type extra keyword arguments
                forwarded to scraper constructors (e.g. firecrawl API key).
            display_logger: Logger surfaced by all scrape operations.
        """
        self.output_root = output_root
        self.default_scraper_type = default_scraper_type
        self.fallback_scraper_type = fallback_scraper_type
        self.scraper_init_kwargs = scraper_init_kwargs

        self.session = requests.Session()
        self.user_agent = user_agent or url_utils.DEFAULT_USER_AGENT
        self.session.headers.update({"User-Agent": self.user_agent})

        self.display_logger = display_logger if display_logger is not None else logger()

    def scrape_urls_to_file(self, urls: list[str]) -> list[ScrapeResult]:
        """Scrape ``urls`` concurrently and return successfully written results."""
        partial_extract = partial(self._save_data_from_link)
        with ThreadPoolExecutor(max_workers=20) as executor:
            results = executor.map(partial_extract, urls)
        return [result for result in results if result.file_path is not None]

    def scrape_url_to_content(self, url: str) -> str | None:
        """Scrape ``url`` and return its content as a string (no disk write)."""
        display_logger = self.display_logger
        try:
            scraper = get_scraper(
                url=url,
                session=self.session,
                default_type=self.default_scraper_type,
                display_logger=self.display_logger,
                scraper_init_kwargs=self.scraper_init_kwargs,
            )
            return scraper.scrape_content_to_str(url)
        except Exception as e:
            trace = traceback.format_exc()
            display_logger.debug(f"Error scraping (failure): {url} to content, exception: {e}")
            display_logger.debug(f"Detailed error: {trace}")
            return None

    def _get_dir_for_url(self, url: str) -> str:
        tld = url_utils.get_first_level_domain_from_url(url)
        target_dir = os.path.join(self.output_root, tld)
        if not os.path.exists(target_dir):
            os.makedirs(target_dir, exist_ok=True)
        return target_dir

    def _save_data_from_link(self, url: str) -> ScrapeResult:
        """Scrape one URL: pick scraper, retry with fallback on failure, save to disk."""
        display_logger = self.display_logger
        try:
            display_logger.debug(f"🔍 Getting scraper for: {url}")
            scraper = get_scraper(
                url=url,
                session=self.session,
                default_type=self.default_scraper_type,
                display_logger=display_logger,
                scraper_init_kwargs=self.scraper_init_kwargs,
            )
            dir_ = self._get_dir_for_url(url)
            display_logger.info(f"🔍 Trying to scrape: {url} to dir {dir_}")
            scrape_result = scraper.scrape_to_file(url, dir_)

            if scrape_result is None or scrape_result.rtn_code != ReturnCode.SUCCESS:
                if scrape_result is None:
                    display_logger.debug(f"Initial scraper returned null result for: {url} ")
                else:
                    display_logger.debug(
                        f"Initial scraper failed with rtn_code: {scrape_result.rtn_code}."
                    )

                if (
                    self.fallback_scraper_type
                    and scraper.scraper_type() != self.fallback_scraper_type
                ):
                    display_logger.debug(f"Trying fallback scraper {self.fallback_scraper_type}")
                    scraper = get_scraper(
                        url=url,
                        session=self.session,
                        default_type=self.fallback_scraper_type,
                        display_logger=display_logger,
                        scraper_init_kwargs=self.scraper_init_kwargs,
                    )
                    scrape_result = scraper.scrape_to_file(url, dir_)
                    display_logger.debug(
                        f"Fallback scraper returned null result for: {url} "
                        f"or failed rtn_code: {scrape_result.rtn_code}."
                    )

            if scrape_result is None:
                display_logger.debug(f"Returning an empty scrape result for {url}")
                return ScrapeResult(url=url, file_path=None, rtn_code=ReturnCode.FAILURE_RETRY)

            if scrape_result.rtn_code != ReturnCode.SUCCESS:
                display_logger.debug(f"Returing the failed scrape result for: {url}")
                return scrape_result

            if scrape_result.reused:
                display_logger.info(f"🔄 Reused previously saved data: {url}")
            else:
                display_logger.info(f"✅ Scraped content from: {url}")
            return scrape_result
        except Exception as e:
            trace = traceback.format_exc()
            display_logger.debug(f"Error scraping (failure): {url} exception: {e}")
            display_logger.debug(f"Detailed error: {trace}")
            return ScrapeResult(url=url, file_path=None, rtn_code=ReturnCode.FAILURE_RETRY)
