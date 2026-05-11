"""
Pydantic models for rich data extracted from Google Search results.
Replaces dictionary-based extraction with structured models.
"""

from pydantic import BaseModel, Field


class PersonInfo(BaseModel):
    """Person information from pagemap data."""

    identifier: str | None = None
    given_name: str | None = None
    additional_name: str | None = Field(None, alias="username")  # Handle both field names

    class Config:
        populate_by_name = True


class InteractionInfo(BaseModel):
    """Interaction counter information from pagemap data."""

    count: str | None = None
    type: str | None = None
    name: str | None = None
    url: str | None = None


class ThumbnailInfo(BaseModel):
    """Thumbnail information from pagemap data."""

    src: str | None = None
    width: str | None = None
    height: str | None = None


class VideoInfo(BaseModel):
    """Video information from pagemap data."""

    duration: str | None = None
    embed_url: str | None = None
    content_url: str | None = None
    upload_date: str | None = None
    name: str | None = None
    description: str | None = None
    thumbnail_url: str | None = None


class SocialPostInfo(BaseModel):
    """Social media post information from pagemap data."""

    identifier: str | None = None
    comment_count: str | None = None
    content: str | None = None
    date_created: str | None = None
    date_published: str | None = None
    url: str | None = None


class RichData(BaseModel):
    """
    Complete rich data structure extracted from Google Search pagemap data.
    Replaces dictionary-based extraction with structured Pydantic model.
    """

    persons: list[PersonInfo] = Field(default_factory=list)
    interactions: list[InteractionInfo] = Field(default_factory=list)
    thumbnails: list[ThumbnailInfo] = Field(default_factory=list)
    videos: list[VideoInfo] = Field(default_factory=list)
    social_posts: list[SocialPostInfo] = Field(default_factory=list)

    def has_persons(self) -> bool:
        """Check if persons data is available."""
        return len(self.persons) > 0

    def has_interactions(self) -> bool:
        """Check if interactions data is available."""
        return len(self.interactions) > 0

    def has_thumbnails(self) -> bool:
        """Check if thumbnails data is available."""
        return len(self.thumbnails) > 0

    def has_videos(self) -> bool:
        """Check if videos data is available."""
        return len(self.videos) > 0

    def has_social_posts(self) -> bool:
        """Check if social posts data is available."""
        return len(self.social_posts) > 0

    def is_empty(self) -> bool:
        """Check if this rich data contains any information."""
        return not any(
            [
                self.has_persons(),
                self.has_interactions(),
                self.has_thumbnails(),
                self.has_videos(),
                self.has_social_posts(),
            ]
        )
