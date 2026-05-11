"""Constants for the feed-oriented X client."""

# The official XDK expects the API host root and appends endpoint paths internally.
API_BASE_URL = "https://api.x.com"
DEFAULT_USER_AGENT = "leettools-twitter-client/1.0"

# Feed-oriented defaults based on the X API v2 Posts, User lookup, and recent search docs.
DEFAULT_POST_FIELDS = (
    "attachments",
    "author_id",
    "conversation_id",
    "created_at",
    "entities",
    "in_reply_to_user_id",
    "lang",
    "note_tweet",
    "public_metrics",
    "referenced_tweets",
    "source",
)
DEFAULT_TWEET_FIELDS = DEFAULT_POST_FIELDS

DEFAULT_USER_FIELDS = (
    "created_at",
    "description",
    "entities",
    "location",
    "name",
    "pinned_tweet_id",
    "profile_image_url",
    "protected",
    "public_metrics",
    "url",
    "username",
    "verified",
    "verified_type",
)

DEFAULT_MEDIA_FIELDS = (
    "alt_text",
    "duration_ms",
    "height",
    "media_key",
    "preview_image_url",
    "public_metrics",
    "type",
    "url",
    "width",
)

DEFAULT_POLL_FIELDS = (
    "duration_minutes",
    "end_datetime",
    "id",
    "options",
    "voting_status",
)

DEFAULT_PLACE_FIELDS = (
    "country",
    "country_code",
    "full_name",
    "geo",
    "id",
    "name",
    "place_type",
)

DEFAULT_POST_EXPANSIONS = (
    "attachments.media_keys",
    "author_id",
    "in_reply_to_user_id",
    "referenced_tweets.id",
    "referenced_tweets.id.author_id",
)
DEFAULT_TWEET_EXPANSIONS = DEFAULT_POST_EXPANSIONS
