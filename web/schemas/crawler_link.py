from dataclasses import dataclass
from datetime import datetime
from typing import ClassVar
from uuid import uuid4

from pydantic import BaseModel, Field

from leettools.common.db.table_schema import AbstractTableSchema
from leettools.common.utils import time_utils
from leettools.common.utils.obj_utils import add_fieldname_constants


@add_fieldname_constants
class CrawlerLink(BaseModel):
    """
    Crawler link relationship between URLs.
    """

    link_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="The unique identifier of the link",
    )
    source_url_id: str = Field(
        ...,
        description="The URL ID of the source page",
    )
    target_url_id: str = Field(
        ...,
        description="The URL ID of the target page",
    )
    link_text: str | None = Field(
        None,
        description="The text content of the link",
    )
    link_context: str | None = Field(
        None,
        description="The surrounding context of the link",
    )
    discovered_at: datetime = Field(
        default_factory=time_utils.now,
        description="When this link was discovered",
    )
    created_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the link was created",
    )
    is_deleted: bool = Field(
        default=False,
        description="Whether the link is deleted",
    )


@dataclass
class BaseCrawlerLinkSchema(AbstractTableSchema):
    """Base schema for crawler link table."""

    TABLE_NAME: ClassVar[str] = "crawler_links"
    DB_MODEL_CLASS: ClassVar[type[BaseModel]] = CrawlerLink
