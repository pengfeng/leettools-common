import json
from typing import Any

from pydantic import ValidationError

from leettools.common import exceptions
from leettools.common.logging.event_logger import logger
from leettools.common.web.schemas.google_search_models import GoogleCustomSearchResponse
from leettools.common.web.schemas.rich_data_models import (
    InteractionInfo,
    PersonInfo,
    RichData,
    SocialPostInfo,
    ThumbnailInfo,
    VideoInfo,
)
from leettools.common.web.schemas.search_result import SearchResult


class GoogleSearchResponseParser:
    """
    Parser for Google Custom Search API responses.

    This utility class automatically parses Google Custom Search JSON responses
    into structured Pydantic models, with automatic detection of response types
    and graceful error handling.
    """

    def __init__(self):
        """Initialize the parser."""
        self._response: GoogleCustomSearchResponse | None = None
        self._raw_data: dict[str, Any] | None = None

    def parse_response(self, json_data: Any) -> GoogleCustomSearchResponse:
        """
        Parse Google Custom Search API response into structured models.

        Args:
            json_data: Can be a JSON string, dict, or any JSON-serializable object

        Returns:
            GoogleCustomSearchResponse: Parsed and validated response

        Raises:
            exceptions.InvalidFormatException: If JSON is malformed or doesn't match expected schema
        """
        # Handle different input types
        if isinstance(json_data, str):
            try:
                data_dict = json.loads(json_data)
            except json.JSONDecodeError as e:
                raise exceptions.ParametersValidationException(
                    [f"Invalid JSON string provided to parser: {e}"]
                )
        elif isinstance(json_data, dict):
            data_dict = json_data
        else:
            # Try to convert to dict if it's another type
            try:
                data_dict = dict(json_data)
            except (TypeError, ValueError) as e:
                raise exceptions.ParametersValidationException(
                    [f"Cannot convert input to dictionary: {e}"]
                )

        # Store raw data for debugging
        self._raw_data = data_dict

        # Validate and parse using Pydantic
        try:
            self._response = GoogleCustomSearchResponse.model_validate(data_dict)
            logger().debug(
                f"Successfully parsed Google API response with {len(self._response.items or [])} items"
            )
            return self._response
        except ValidationError as e:
            logger().error(f"Failed to parse Google API response: {e}")
            logger().debug(f"Raw response data: {json.dumps(data_dict, indent=2)}")
            raise exceptions.ParametersValidationException(
                [f"Google API response doesn't match expected schema: {e}"]
            )

    def parse_from_string(self, json_string: str) -> GoogleCustomSearchResponse:
        """
        Convenience method to parse from JSON string.

        Args:
            json_string: JSON response as string

        Returns:
            GoogleCustomSearchResponse: Parsed response
        """
        return self.parse_response(json_string)

    def parse_from_dict(self, json_dict: dict[str, Any]) -> GoogleCustomSearchResponse:
        """
        Convenience method to parse from dictionary.

        Args:
            json_dict: JSON response as dictionary

        Returns:
            GoogleCustomSearchResponse: Parsed response
        """
        return self.parse_response(json_dict)

    @property
    def response(self) -> GoogleCustomSearchResponse | None:
        """Get the last parsed response."""
        return self._response

    @property
    def raw_data(self) -> dict[str, Any] | None:
        """Get the raw response data."""
        return self._raw_data

    def has_results(self) -> bool:
        """
        Check if the current response contains search results.

        Returns:
            bool: True if response has search items
        """
        if self._response is None:
            return False
        return self._response.has_results()

    def get_search_items(self) -> list[Any]:
        """
        Extract search items from the current response.

        Returns:
            List of GoogleSearchItem objects, or empty list if no results
        """
        if self._response is None or not self._response.has_results():
            return []
        return self._response.items

    def get_total_results(self) -> int:
        """
        Get total number of results from the current response.

        Returns:
            int: Total results count, or 0 if no response or results
        """
        if self._response is None:
            return 0
        return self._response.get_total_results_int()

    def has_next_page(self) -> bool:
        """
        Check if the current response indicates more pages are available.

        Returns:
            bool: True if next page is available
        """
        if self._response is None:
            return False
        return self._response.has_next_page()

    def is_error_response(self) -> bool:
        """
        Check if the current response is an error response.

        Returns:
            bool: True if response contains error information
        """
        if self._response is None:
            return False
        return self._response.is_error_response()

    def get_error_info(self) -> dict[str, Any] | None:
        """
        Get error information from the current response.

        Returns:
            Dictionary with error details, or None if no error
        """
        if self._response is None or not self.is_error_response():
            return None

        error = self._response.error
        return {"code": error.code, "message": error.message, "errors": error.errors}

    def to_legacy_search_results(self) -> list[SearchResult]:
        """
        Convert parsed response to legacy SearchResult format for backward compatibility.

        Returns:
            List[SearchResult]: Results in the existing format used by the codebase
        """
        if self._response is None or not self._response.has_results():
            return []

        legacy_results = []
        for item in self._response.items:
            search_result = SearchResult(
                href=item.link,
                title=item.title,
                snippet=item.snippet,
                # document_uuid is typically None for fresh search results
                document_uuid=None,
            )
            legacy_results.append(search_result)

        return legacy_results

    def get_search_metadata(self) -> dict[str, Any]:
        """
        Get search metadata including timing, result counts, and query info.

        Returns:
            Dictionary with search metadata
        """
        if self._response is None:
            return {}

        metadata = {
            "search_time": self._response.searchInformation.searchTime,
            "formatted_search_time": self._response.searchInformation.formattedSearchTime,
            "total_results": self.get_total_results(),
            "formatted_total_results": self._response.searchInformation.formattedTotalResults,
            "has_next_page": self.has_next_page(),
            "has_results": self.has_results(),
        }

        # Add query information
        if self._response.queries.request:
            request_info = self._response.queries.request[0]
            metadata.update(
                {
                    "search_terms": request_info.searchTerms,
                    "count": request_info.count,
                    "start_index": request_info.startIndex,
                    "safe_search": request_info.safe,
                    "date_restrict": request_info.dateRestrict,
                }
            )

        return metadata

    def extract_structured_rich_data(self, item_index: int = 0) -> RichData | None:
        """
        Extract rich structured data from a specific search item using Pydantic models.

        Args:
            item_index: Index of the search item to extract data from (default: 0)

        Returns:
            RichData model with structured data, or None if no data available
        """
        if (
            self._response is None
            or not self._response.has_results()
            or item_index >= len(self._response.items)
        ):
            return None

        item = self._response.items[item_index]
        if item.pagemap is None:
            return None

        # Extract person information
        persons = []
        if item.pagemap.person:
            for person in item.pagemap.person:
                # Skip completely empty person objects
                if person.identifier or person.givenname or person.additionalname:
                    persons.append(
                        PersonInfo(
                            identifier=person.identifier,
                            given_name=person.givenname,
                            additional_name=person.additionalname,
                        )
                    )

        # Extract interaction counters (social media stats)
        interactions = []
        if item.pagemap.interactioncounter:
            for counter in item.pagemap.interactioncounter:
                # Skip empty objects or objects without essential data
                if counter.userinteractioncount and counter.interactiontype:
                    interactions.append(
                        InteractionInfo(
                            count=counter.userinteractioncount,
                            type=counter.interactiontype,
                            name=counter.name,
                            url=counter.url,
                        )
                    )

        # Extract thumbnails
        thumbnails = []
        if item.pagemap.cse_thumbnail:
            for thumb in item.pagemap.cse_thumbnail:
                # Skip empty objects or objects without essential data
                if thumb.src:
                    thumbnails.append(
                        ThumbnailInfo(
                            src=thumb.src,
                            width=thumb.width,
                            height=thumb.height,
                        )
                    )

        # Extract video information
        videos = []
        if item.pagemap.videoobject:
            for video in item.pagemap.videoobject:
                videos.append(
                    VideoInfo(
                        duration=video.duration,
                        embed_url=video.embedurl,
                        content_url=video.contenturl,
                        upload_date=video.uploaddate,
                        name=video.name,
                        description=video.description,
                        thumbnail_url=video.thumbnailurl,
                    )
                )

        # Extract social media posting data
        social_posts = []
        if item.pagemap.socialmediaposting:
            for post in item.pagemap.socialmediaposting:
                social_posts.append(
                    SocialPostInfo(
                        identifier=post.identifier,
                        comment_count=post.commentcount,
                        content=post.articlebody,
                        date_created=post.datecreated,
                        date_published=post.datepublished,
                        url=post.url,
                    )
                )

        # Create and return structured rich data
        rich_data = RichData(
            persons=persons,
            interactions=interactions,
            thumbnails=thumbnails,
            videos=videos,
            social_posts=social_posts,
        )

        return rich_data if not rich_data.is_empty() else None

    @staticmethod
    def is_google_search_response(data: Any) -> bool:
        """
        Static method to quickly check if data looks like a Google Custom Search response.

        Args:
            data: Data to check (dict, string, etc.)

        Returns:
            bool: True if data appears to be a Google Custom Search response
        """
        try:
            if isinstance(data, str):
                data_dict = json.loads(data)
            elif isinstance(data, dict):
                data_dict = data
            else:
                return False

            # Check for required Google Custom Search fields
            required_fields = ["kind", "searchInformation"]
            has_required = all(field in data_dict for field in required_fields)

            # Check if kind indicates custom search
            if has_required and data_dict.get("kind", "").startswith("customsearch"):
                return True

            return False
        except (json.JSONDecodeError, TypeError, AttributeError):
            return False
