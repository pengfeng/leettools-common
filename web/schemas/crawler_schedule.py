from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar
from uuid import uuid4

from pydantic import BaseModel, Field

from leettools.common.db.table_schema import AbstractTableSchema
from leettools.common.utils import time_utils
from leettools.common.utils.obj_utils import add_fieldname_constants


@add_fieldname_constants
class CrawlerSchedule(BaseModel):
    """
    Crawler schedule record for URL scheduling information.
    """

    schedule_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="The unique identifier of the schedule",
    )
    url_id: str = Field(
        ...,
        description="The URL ID this schedule is for",
    )
    scheduled_at: datetime = Field(
        ...,
        description="When the URL is scheduled to be crawled",
    )
    priority: int = Field(
        default=0,
        description="Priority for crawling (higher = more priority)",
    )
    max_retries: int = Field(
        default=3,
        description="Maximum number of retry attempts",
    )
    retry_delay: int = Field(
        default=60,
        description="Delay between retries in seconds",
    )
    conditions: dict[str, Any] = Field(
        default_factory=dict,
        description="Conditions for scheduling",
    )
    created_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the schedule was created",
    )
    updated_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the schedule was last updated",
    )
    is_deleted: bool = Field(
        default=False,
        description="Whether the schedule is deleted",
    )


@dataclass
class BaseCrawlerScheduleSchema(AbstractTableSchema):
    """Base schema for crawler schedule table."""

    TABLE_NAME: ClassVar[str] = "crawler_schedules"
    DB_MODEL_CLASS: ClassVar[type[BaseModel]] = CrawlerSchedule
