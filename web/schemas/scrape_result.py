from pydantic import BaseModel, Field

from leettools.common.consts.return_code import ReturnCode


class ScrapeResult(BaseModel):
    """
    Scrape result item from web scrapers.
    """

    url: str = Field(
        ...,
        description="The URL of the scraped page.",
    )
    file_path: str | None = Field(
        None,
        description="The file path of the scraped page.",
    )
    content: str | None = Field(
        None,
        description="The content of the scraped page.",
    )
    reused: bool | None = Field(
        None,
        description="The flag indicating whether the content is reused.",
    )
    rtn_code: ReturnCode | None = Field(
        None,
        description="The return code of the scraping job.",
    )
