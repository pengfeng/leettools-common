from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import Any, ClassVar
from uuid import uuid4

from pydantic import BaseModel, Field

from leettools.common.db.table_schema import AbstractTableSchema
from leettools.common.utils import time_utils
from leettools.common.utils.obj_utils import add_fieldname_constants


class CrawlerActionType(str, Enum):
    """Types of crawler actions."""

    CRAWL = "crawl"
    SCRAPE = "scrape"
    ROBOTS_CHECK = "robots_check"
    RATE_LIMIT_CHECK = "rate_limit_check"


class CrawlerActionStatus(str, Enum):
    """Status of crawler actions."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


@add_fieldname_constants
class CrawlerAction(BaseModel):
    """
    Crawler action record for tracking crawl/scrape operations.
    """

    action_id: str = Field(
        default_factory=lambda: str(uuid4()),
        description="The unique identifier of the action",
    )
    url_id: str = Field(
        ...,
        description="The URL ID this action is for",
    )
    action_type: CrawlerActionType = Field(
        ...,
        description="The type of action",
    )
    status: CrawlerActionStatus = Field(
        default=CrawlerActionStatus.PENDING,
        description="The status of the action",
    )
    started_at: datetime | None = Field(
        None,
        description="When the action was started",
    )
    completed_at: datetime | None = Field(
        None,
        description="When the action was completed",
    )
    retry_count: int = Field(
        default=0,
        description="Number of retry attempts",
    )
    error_message: str | None = Field(
        None,
        description="Error message if the action failed",
    )
    result_data: dict[str, Any] = Field(
        default_factory=dict,
        description="Result data from the action",
    )
    created_at: datetime = Field(
        default_factory=time_utils.now,
        description="The timestamp when the action was created",
    )
    is_deleted: bool = Field(
        default=False,
        description="Whether the action is deleted",
    )


@dataclass
class BaseCrawlerActionSchema(AbstractTableSchema):
    """Base schema for crawler action table."""

    TABLE_NAME: ClassVar[str] = "crawler_actions"
    DB_MODEL_CLASS: ClassVar[type[BaseModel]] = CrawlerAction
