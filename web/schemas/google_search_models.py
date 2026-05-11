from typing import Any

from pydantic import BaseModel, Field


class GoogleThumbnail(BaseModel):
    """Thumbnail image information from pagemap."""

    src: str | None = Field(None, description="Thumbnail image URL")
    width: str | None = Field(None, description="Thumbnail width")
    height: str | None = Field(None, description="Thumbnail height")


class GooglePerson(BaseModel):
    """Person information from pagemap."""

    identifier: str | None = Field(None, description="Person identifier/ID")
    givenname: str | None = Field(None, description="Person's given name")
    additionalname: str | None = Field(None, description="Additional name (username, handle)")


class GoogleInteractionCounter(BaseModel):
    """Social media interaction counter from pagemap."""

    userinteractioncount: str | None = Field(None, description="Number of interactions")
    interactiontype: str | None = Field(None, description="Type of interaction (schema.org type)")
    name: str | None = Field(None, description="Name of the interaction")
    url: str | None = Field(None, description="URL for the interaction")


class GoogleMetaTags(BaseModel):
    """Meta tags information from pagemap."""

    # Common meta tags - all optional since they vary by page
    title: str | None = Field(None, description="Page title")
    description: str | None = Field(None, description="Page description")
    viewport: str | None = Field(None, description="Viewport meta tag")

    # Open Graph tags
    og_title: str | None = Field(None, alias="og:title", description="Open Graph title")
    og_description: str | None = Field(
        None, alias="og:description", description="Open Graph description"
    )
    og_image: str | None = Field(None, alias="og:image", description="Open Graph image")
    og_url: str | None = Field(None, alias="og:url", description="Open Graph URL")
    og_type: str | None = Field(None, alias="og:type", description="Open Graph type")
    og_site_name: str | None = Field(None, alias="og:site_name", description="Open Graph site name")

    # Twitter/X specific
    theme_color: str | None = Field(None, alias="theme-color", description="Theme color")
    apple_itunes_app: str | None = Field(
        None, alias="apple-itunes-app", description="iTunes app meta"
    )

    # App links
    al_ios_app_name: str | None = Field(None, alias="al:ios:app_name", description="iOS app name")
    al_ios_app_store_id: str | None = Field(
        None, alias="al:ios:app_store_id", description="iOS app store ID"
    )
    al_ios_url: str | None = Field(None, alias="al:ios:url", description="iOS app URL")
    al_android_app_name: str | None = Field(
        None, alias="al:android:app_name", description="Android app name"
    )
    al_android_package: str | None = Field(
        None, alias="al:android:package", description="Android package"
    )
    al_android_url: str | None = Field(None, alias="al:android:url", description="Android app URL")

    # Facebook
    fb_app_id: str | None = Field(None, alias="fb:app_id", description="Facebook app ID")
    facebook_domain_verification: str | None = Field(
        None,
        alias="facebook-domain-verification",
        description="Facebook domain verification",
    )

    # Additional fields to capture any other meta tags
    model_config = {"extra": "allow"}


class GoogleVideoObject(BaseModel):
    """Video object information from pagemap."""

    duration: str | None = Field(None, description="Video duration in ISO 8601 format")
    embedurl: str | None = Field(None, description="Video embed URL")
    contenturl: str | None = Field(None, description="Video content URL")
    uploaddate: str | None = Field(None, description="Video upload date")
    name: str | None = Field(None, description="Video name")
    description: str | None = Field(None, description="Video description")
    caption: str | None = Field(None, description="Video caption")
    thumbnailurl: str | None = Field(None, description="Video thumbnail URL")


class GoogleSocialMediaPosting(BaseModel):
    """Social media posting information from pagemap."""

    identifier: str | None = Field(None, description="Post identifier")
    commentcount: str | None = Field(None, description="Number of comments")
    articlebody: str | None = Field(None, description="Post content/body")
    position: str | None = Field(None, description="Post position")
    datecreated: str | None = Field(None, description="Date created")
    datepublished: str | None = Field(None, description="Date published")
    url: str | None = Field(None, description="Post URL")
    mainentityofpage: str | None = Field(None, description="Main entity of page URL")


class GoogleCreativeWork(BaseModel):
    """Creative work information from pagemap."""

    name: str | None = Field(None, description="Creative work name")
    url: str | None = Field(None, description="Creative work URL")


class GoogleCollection(BaseModel):
    """Collection information from pagemap."""

    name: str | None = Field(None, description="Collection name")


class GoogleCseImage(BaseModel):
    """CSE image information from pagemap."""

    src: str | None = Field(None, description="Image source URL")


class GooglePageMap(BaseModel):
    """PageMap contains structured data extracted from the page."""

    cse_thumbnail: list[GoogleThumbnail] | None = Field(None, description="Thumbnail images")
    person: list[GooglePerson] | None = Field(None, description="Person information")
    interactioncounter: list[GoogleInteractionCounter] | None = Field(
        None, description="Interaction counters"
    )
    metatags: list[GoogleMetaTags] | None = Field(None, description="Meta tags")
    videoobject: list[GoogleVideoObject] | None = Field(None, description="Video objects")
    socialmediaposting: list[GoogleSocialMediaPosting] | None = Field(
        None, description="Social media posts"
    )
    creativework: list[GoogleCreativeWork] | None = Field(None, description="Creative work")
    collection: list[GoogleCollection] | None = Field(None, description="Collections")
    cse_image: list[GoogleCseImage] | None = Field(None, description="CSE images")

    # Allow extra fields for any other pagemap data types not explicitly modeled
    model_config = {"extra": "allow"}


class GoogleSearchItem(BaseModel):
    """Individual search result item."""

    kind: str = Field(..., description="Item kind (e.g., 'customsearch#result')")
    title: str = Field(..., description="The title of the search result")
    htmlTitle: str | None = Field(None, description="HTML-formatted title")
    link: str = Field(..., description="The URL of the search result")
    displayLink: str = Field(..., description="The domain/display URL")
    snippet: str | None = Field(None, description="Text snippet from the page")
    htmlSnippet: str | None = Field(None, description="HTML-formatted snippet")
    formattedUrl: str | None = Field(None, description="Formatted URL")
    htmlFormattedUrl: str | None = Field(None, description="HTML-formatted URL")
    pagemap: GooglePageMap | None = Field(None, description="Structured page data")


class GoogleQueryRequest(BaseModel):
    """Individual query request information."""

    title: str = Field(..., description="Query title")
    totalResults: str | None = Field(None, description="Total number of results as string")
    searchTerms: str = Field(..., description="The search terms used")
    count: int = Field(..., description="Number of results requested")
    startIndex: int = Field(..., description="Starting index for results")
    inputEncoding: str = Field(..., description="Input encoding")
    outputEncoding: str = Field(..., description="Output encoding")
    safe: str | None = Field(None, description="Safe search setting")
    cx: str = Field(..., description="Custom search engine ID")
    dateRestrict: str | None = Field(None, description="Date restriction")
    siteSearch: str | None = Field(None, description="Site search filter")
    siteSearchFilter: str | None = Field(None, description="Site search filter type")


class GoogleQueries(BaseModel):
    """Query information including request and pagination."""

    request: list[GoogleQueryRequest] = Field(..., description="Current request parameters")
    nextPage: list[GoogleQueryRequest] | None = Field(None, description="Next page parameters")
    previousPage: list[GoogleQueryRequest] | None = Field(
        None, description="Previous page parameters"
    )


class GoogleSearchUrl(BaseModel):
    """URL template information."""

    type: str = Field(..., description="URL type (e.g., 'application/json')")
    template: str = Field(..., description="URL template with parameter placeholders")


class GoogleContext(BaseModel):
    """Search context information."""

    title: str = Field(..., description="Context title")


class GoogleSearchInformation(BaseModel):
    """Search metadata and timing information."""

    searchTime: float = Field(..., description="Search execution time in seconds")
    formattedSearchTime: str = Field(..., description="Formatted search time")
    totalResults: str = Field(..., description="Total number of results as string")
    formattedTotalResults: str = Field(..., description="Formatted total results")


class GoogleApiError(BaseModel):
    """Google API error information."""

    code: int = Field(..., description="Error code")
    message: str = Field(..., description="Error message")
    errors: list[dict[str, Any]] | None = Field(None, description="Detailed error information")


class GoogleCustomSearchResponse(BaseModel):
    """Complete Google Custom Search API response."""

    kind: str = Field(..., description="Response kind (e.g., 'customsearch#search')")
    url: GoogleSearchUrl = Field(..., description="URL template information")
    queries: GoogleQueries = Field(..., description="Query and pagination information")
    context: GoogleContext | None = Field(None, description="Search context")
    searchInformation: GoogleSearchInformation = Field(..., description="Search metadata")
    items: list[GoogleSearchItem] | None = Field(None, description="Search result items")
    error: GoogleApiError | None = Field(None, description="Error information if request failed")

    def has_results(self) -> bool:
        """Check if the response contains search results."""
        return self.items is not None and len(self.items) > 0

    def get_total_results_int(self) -> int:
        """Get total results as integer."""
        try:
            return int(self.searchInformation.totalResults)
        except (ValueError, AttributeError):
            return 0

    def has_next_page(self) -> bool:
        """Check if there's a next page of results."""
        return self.queries.nextPage is not None and len(self.queries.nextPage) > 0

    def is_error_response(self) -> bool:
        """Check if this is an error response."""
        return self.error is not None
