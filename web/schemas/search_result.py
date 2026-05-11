from dataclasses import dataclass
from datetime import datetime
from typing import Any, ClassVar

from pydantic import BaseModel, Field

from leettools.common.db.table_schema import AbstractTableSchema
from leettools.common.utils.obj_utils import add_fieldname_constants


class SearchResult(BaseModel):
    """
    Search result item from web retrievers, not the full web page.
    """

    href: str = Field(
        ...,
        description="The URL of the search result.",
    )
    title: str | None = Field(
        None,
        description="The title of the search result.",
    )
    snippet: str | None = Field(
        None,
        description="The snippet of the search result.",
    )
    document_uuid: str | None = Field(
        None,
        description="The document_uuid of the search result if exists.",
    )


@add_fieldname_constants
class RawSearchResult(BaseModel):
    """
    Raw search result item from web retrievers.
    """

    href: str = Field(
        ...,
        description="The URL of the search result.",
        json_schema_extra={"primary_key": True},
    )

    timestamp: datetime = Field(
        ...,
        description="The timestamp of the search result.",
        json_schema_extra={"primary_key": True},
    )

    search_data: dict[str, Any] = Field(
        ...,
        description="The search data of the search result.",
    )

    is_deleted: bool = Field(
        False,
        description="Whether the search result is deleted.",
    )


@dataclass
class BaseRawSearchResultSchema(AbstractTableSchema):
    TABLE_NAME: ClassVar[str] = "raw_search_result"
    DB_MODEL_CLASS: ClassVar[type[BaseModel]] = RawSearchResult
