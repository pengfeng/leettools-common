"""Typed response models for the X API v2 client."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    try:
        return datetime.fromisoformat(normalized)
    except ValueError:
        return None


def format_rfc3339(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


@dataclass
class RateLimitStatus:
    limit: int | None = None
    remaining: int | None = None
    reset_at: int | None = None

    @classmethod
    def from_headers(cls, headers: Mapping[str, Any] | None) -> RateLimitStatus:
        if not headers:
            return cls()
        return cls(
            limit=_as_int(headers.get("x-rate-limit-limit")),
            remaining=_as_int(headers.get("x-rate-limit-remaining")),
            reset_at=_as_int(headers.get("x-rate-limit-reset")),
        )


@dataclass
class TwitterUser:
    id: str
    username: str = ""
    name: str = ""
    description: str = ""
    created_at: datetime | None = None
    location: str = ""
    pinned_tweet_id: str | None = None
    profile_image_url: str = ""
    protected: bool | None = None
    public_metrics: dict[str, Any] = field(default_factory=dict)
    url: str = ""
    verified: bool | None = None
    verified_type: str | None = None
    entities: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TwitterUser:
        return cls(
            id=str(payload.get("id", "")),
            username=payload.get("username") or "",
            name=payload.get("name") or "",
            description=payload.get("description") or "",
            created_at=_parse_datetime(payload.get("created_at")),
            location=payload.get("location") or "",
            pinned_tweet_id=payload.get("pinned_tweet_id"),
            profile_image_url=payload.get("profile_image_url") or "",
            protected=payload.get("protected"),
            public_metrics=dict(payload.get("public_metrics") or {}),
            url=payload.get("url") or "",
            verified=payload.get("verified"),
            verified_type=payload.get("verified_type"),
            entities=dict(payload.get("entities") or {}),
            raw=dict(payload),
        )


@dataclass
class TwitterMedia:
    media_key: str
    type: str = ""
    alt_text: str = ""
    duration_ms: int | None = None
    height: int | None = None
    preview_image_url: str = ""
    public_metrics: dict[str, Any] = field(default_factory=dict)
    url: str = ""
    width: int | None = None
    variants: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TwitterMedia:
        return cls(
            media_key=str(payload.get("media_key", "")),
            type=payload.get("type") or "",
            alt_text=payload.get("alt_text") or "",
            duration_ms=_as_int(payload.get("duration_ms")),
            height=_as_int(payload.get("height")),
            preview_image_url=payload.get("preview_image_url") or "",
            public_metrics=dict(payload.get("public_metrics") or {}),
            url=payload.get("url") or "",
            width=_as_int(payload.get("width")),
            variants=list(payload.get("variants") or []),
            raw=dict(payload),
        )


@dataclass
class TwitterPost:
    id: str
    text: str = ""
    author_id: str | None = None
    conversation_id: str | None = None
    created_at: datetime | None = None
    in_reply_to_user_id: str | None = None
    lang: str | None = None
    public_metrics: dict[str, Any] = field(default_factory=dict)
    attachments: dict[str, Any] = field(default_factory=dict)
    entities: dict[str, Any] = field(default_factory=dict)
    note_tweet: dict[str, Any] = field(default_factory=dict)
    referenced_tweets: list[dict[str, Any]] = field(default_factory=list)
    source: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TwitterPost:
        return cls(
            id=str(payload.get("id", "")),
            text=payload.get("text") or "",
            author_id=payload.get("author_id"),
            conversation_id=payload.get("conversation_id"),
            created_at=_parse_datetime(payload.get("created_at")),
            in_reply_to_user_id=payload.get("in_reply_to_user_id"),
            lang=payload.get("lang"),
            public_metrics=dict(payload.get("public_metrics") or {}),
            attachments=dict(payload.get("attachments") or {}),
            entities=dict(payload.get("entities") or {}),
            note_tweet=dict(payload.get("note_tweet") or {}),
            referenced_tweets=list(payload.get("referenced_tweets") or []),
            source=payload.get("source"),
            raw=dict(payload),
        )

    @property
    def full_text(self) -> str:
        note_text = self.note_tweet.get("text")
        if isinstance(note_text, str) and note_text:
            return note_text
        return self.text

    @property
    def media_keys(self) -> list[str]:
        keys = self.attachments.get("media_keys") or []
        return [str(value) for value in keys if value]

    @property
    def referenced_post_ids(self) -> list[str]:
        ids: list[str] = []
        for item in self.referenced_tweets:
            value = item.get("id")
            if value:
                ids.append(str(value))
        return ids

    def web_url(self, author_username: str | None = None) -> str:
        if author_username:
            return f"https://x.com/{author_username}/status/{self.id}"
        return f"https://x.com/i/web/status/{self.id}"


@dataclass
class TwitterList:
    id: str
    name: str = ""
    description: str = ""
    created_at: datetime | None = None
    owner_id: str | None = None
    private: bool | None = None
    follower_count: int | None = None
    member_count: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TwitterList:
        return cls(
            id=str(payload.get("id", "")),
            name=payload.get("name") or "",
            description=payload.get("description") or "",
            created_at=_parse_datetime(payload.get("created_at")),
            owner_id=payload.get("owner_id"),
            private=payload.get("private"),
            follower_count=_as_int(payload.get("follower_count")),
            member_count=_as_int(payload.get("member_count")),
            raw=dict(payload),
        )


@dataclass
class TwitterIncludes:
    posts_by_id: dict[str, TwitterPost] = field(default_factory=dict)
    users_by_id: dict[str, TwitterUser] = field(default_factory=dict)
    media_by_key: dict[str, TwitterMedia] = field(default_factory=dict)
    polls_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    places_by_id: dict[str, dict[str, Any]] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any] | None) -> TwitterIncludes:
        payload = payload or {}
        posts = {
            str(item["id"]): TwitterPost.from_dict(item)
            for item in payload.get("tweets", []) or payload.get("posts", [])
            if item.get("id")
        }
        users = {
            str(item["id"]): TwitterUser.from_dict(item)
            for item in payload.get("users", [])
            if item.get("id")
        }
        media = {
            str(item["media_key"]): TwitterMedia.from_dict(item)
            for item in payload.get("media", [])
            if item.get("media_key")
        }
        polls = {str(item["id"]): dict(item) for item in payload.get("polls", []) if item.get("id")}
        places = {
            str(item["id"]): dict(item) for item in payload.get("places", []) if item.get("id")
        }
        return cls(
            posts_by_id=posts,
            users_by_id=users,
            media_by_key=media,
            polls_by_id=polls,
            places_by_id=places,
            raw=dict(payload),
        )

    def resolve_author(self, post: TwitterPost) -> TwitterUser | None:
        if not post.author_id:
            return None
        return self.users_by_id.get(post.author_id)

    def resolve_media(self, post: TwitterPost) -> list[TwitterMedia]:
        return [self.media_by_key[key] for key in post.media_keys if key in self.media_by_key]

    def resolve_referenced_posts(self, post: TwitterPost) -> list[TwitterPost]:
        return [
            self.posts_by_id[post_id]
            for post_id in post.referenced_post_ids
            if post_id in self.posts_by_id
        ]


@dataclass
class TwitterResponseMeta:
    newest_id: str | None = None
    oldest_id: str | None = None
    next_token: str | None = None
    previous_token: str | None = None
    result_count: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any] | None) -> TwitterResponseMeta:
        payload = payload or {}
        return cls(
            newest_id=payload.get("newest_id"),
            oldest_id=payload.get("oldest_id"),
            next_token=payload.get("next_token"),
            previous_token=payload.get("previous_token"),
            result_count=_as_int(payload.get("result_count")),
            raw=dict(payload),
        )


T = TypeVar("T")


@dataclass
class TwitterApiResult(Generic[T]):
    data: T
    includes: TwitterIncludes = field(default_factory=TwitterIncludes)
    meta: TwitterResponseMeta = field(default_factory=TwitterResponseMeta)
    errors: list[dict[str, Any]] = field(default_factory=list)
    rate_limit: RateLimitStatus = field(default_factory=RateLimitStatus)
    raw: dict[str, Any] = field(default_factory=dict)
