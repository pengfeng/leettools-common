import requests
from firecrawl import FirecrawlApp

from leettools.common.logging import logger
from leettools.common.logging.event_logger import EventLogger
from leettools.common.utils import file_utils
from leettools.common.consts.return_code import ReturnCode
from leettools.common.web.schemas.scrape_result import ScrapeResult
from leettools.common.web.scrapers.scraper import AbstractScraper
from leettools.common.web.scrapers.scraper_utils import (
    check_existing_file,
    save_url_content_to_file,
)

DEFAULT_FIRECRAWL_API_URL = "https://api.firecrawl.dev"


class FirecrawlScraper(AbstractScraper):
    """
    Firecrawl Scraper
    """

    def __init__(
        self,
        session: requests.Session = None,
        display_logger: EventLogger | None = None,
        api_key: str | None = None,
        api_url: str | None = None,
    ):
        self.session = session
        if display_logger is not None:
            self.display_logger = display_logger
        else:
            self.display_logger = logger()
        self.api_key = api_key
        self.api_url = api_url or DEFAULT_FIRECRAWL_API_URL
        self.app = FirecrawlApp(api_key=self.api_key, api_url=self.api_url)

    def scraper_type(self) -> str:
        return "firecrawl"

    def scrape_content_to_str(self, url: str) -> str:
        data = self.app.scrape_url(url)
        if data is not None:
            if isinstance(data, dict):
                metadata = data.get("metadata", {})
                status_code = metadata.get("statusCode", None)
                markdown = data.get("markdown", None)
                if status_code == 200:
                    if markdown is not None:
                        return markdown
                    else:
                        self.display_logger.debug(f"Failed to FireCrawl {url}: no markdown content")
                else:
                    self.display_logger.debug(
                        f"Failed to FireCrawl {url}: status code {status_code}"
                    )
            else:
                self.display_logger.debug(
                    f"Failed to FireCrawl {url}: unexpected data type {type(data)}"
                )
        else:
            self.display_logger.debug(f"Failed to FireCrawl {url}: no data")
        return ""

    def scrape_to_file(self, url: str, dir: str) -> ScrapeResult:
        file_path = ""

        try:
            filename_prefix = file_utils.extract_filename_from_uri(url)
            suffix = file_utils.extract_file_suffix_from_url(url)
            if suffix != "":
                existing_scrape_result = check_existing_file(
                    url=url,
                    dir=dir,
                    filename_prefix=filename_prefix,
                    suffix=suffix,
                    display_logger=self.display_logger,
                )
                if existing_scrape_result is not None:
                    return existing_scrape_result
                else:
                    self.display_logger.debug(
                        f"No previous result found, need to scrape: {url} "
                        f"prefix {filename_prefix} suffix {suffix}"
                    )
            else:
                self.display_logger.debug(f"No suffix found, need to crawl first: {url}.")

            content = self.scrape_content_to_str(url)
            if content == "":
                return ScrapeResult(
                    url=url,
                    file_path=None,
                    content=None,
                    reused=False,
                    rtn_code=ReturnCode.FAILURE_ABORT,
                )

            return save_url_content_to_file(
                url=url,
                dir=dir,
                content_type="markdown",
                content=content,
                display_logger=self.display_logger,
            )
        except Exception as e:
            self.display_logger.warning(f"Exception scrape_to_file {url} {file_path}: {e}")
            return ScrapeResult(
                url=url,
                file_path=None,
                content=None,
                reused=False,
                rtn_code=ReturnCode.FAILURE_ABORT,
            )
