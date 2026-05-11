from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar
from uuid import uuid4

from pydantic import BaseModel, Field

from leettools.common.db.table_schema import AbstractTableSchema
from leettools.common.utils import time_utils
from leettools.common.utils.obj_utils import add_fieldname_constants


@add_fieldname_constants
class CrawlerUrl(BaseModel):
    """
    Crawler URL record with metadata and scheduling information.
    """

    url_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="The unique identifier of the URL",
    )
    site_id: str = Field(
        ...,
        description="The site ID this URL belongs to",
    )
    url: str = Field(
        ...,
        description="The full URL",
    )
    url_hash: str = Field(
        ...,
        description="Hash of the URL for indexing",
    )
    discovered_at: datetime = Field(
        default_factory=time_utils.now,
        description="When this URL was first discovered",
    )
    priority: int = Field(
        default=0,
        description="Priority for crawling (higher = more priority)",
    )
    depth: int = Field(
        default=0,
        description="Depth from the starting URL",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata for the URL",
    )
    created_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the URL was created",
    )
    updated_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the URL was last updated",
    )
    is_deleted: bool = Field(
        default=False,
        description="Whether the URL is deleted",
    )


@dataclass
class BaseCrawlerUrlSchema(AbstractTableSchema):
    """Base schema for crawler URL table."""

    TABLE_NAME: ClassVar[str] = "crawler_urls"
    DB_MODEL_CLASS: ClassVar[type[BaseModel]] = CrawlerUrl
