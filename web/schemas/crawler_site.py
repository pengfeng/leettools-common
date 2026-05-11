from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar
from uuid import uuid4

from pydantic import BaseModel, Field

from leettools.common.db.table_schema import AbstractTableSchema
from leettools.common.utils import time_utils
from leettools.common.utils.obj_utils import add_fieldname_constants


@add_fieldname_constants
class CrawlerSite(BaseModel):
    """
    Crawler site/domain information with metadata.
    """

    site_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="The unique identifier of the site",
    )
    domain: str = Field(
        ...,
        description="The domain name of the site",
    )
    robots_txt_url: str | None = Field(
        None,
        description="The URL of the robots.txt file",
    )
    robots_txt_content: str | None = Field(
        None,
        description="The content of the robots.txt file",
    )
    rate_limit_delay: float = Field(
        default=3.0,
        description="The minimum delay between requests to this domain in seconds",
    )
    user_agent: str = Field(
        default="Agent Crawler",
        description="The user agent string to use for requests",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata for the site",
    )
    created_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the site was created",
    )
    updated_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the site was last updated",
    )
    is_deleted: bool = Field(
        default=False,
        description="Whether the site is deleted",
    )


@dataclass
class BaseCrawlerSiteSchema(AbstractTableSchema):
    """Base schema for crawler site table."""

    TABLE_NAME: ClassVar[str] = "crawler_sites"
    DB_MODEL_CLASS: ClassVar[type[BaseModel]] = CrawlerSite
