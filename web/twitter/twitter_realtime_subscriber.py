"""Realtime X stream helpers backed by the official Python XDK."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from xdk import StreamConfig, StreamError
from xdk.stream.models import UpdateRulesRequest

from .twitter_client import (
    TwitterClient,
    _fields,
    _normalize_items,
    _payload_from_sdk,
    _payload_from_text,
    _raise_api_error,
    _raise_sdk_exception,
)
from .twitter_client_constants import (
    API_BASE_URL,
    DEFAULT_MEDIA_FIELDS,
    DEFAULT_PLACE_FIELDS,
    DEFAULT_POLL_FIELDS,
    DEFAULT_POST_EXPANSIONS,
    DEFAULT_POST_FIELDS,
    DEFAULT_USER_AGENT,
    DEFAULT_USER_FIELDS,
)
from .twitter_client_exceptions import (
    TwitterAuthenticationException,
    TwitterConfigurationException,
    TwitterRateLimitException,
    TwitterTransportException,
)
from .twitter_client_models import TwitterIncludes, TwitterPost, format_rfc3339


@dataclass
class TwitterStreamRule:
    value: str
    tag: str = ""
    id: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TwitterStreamRule:
        return cls(
            value=str(payload.get("value") or ""),
            tag=str(payload.get("tag") or ""),
            id=str(payload.get("id")) if payload.get("id") is not None else None,
            raw=dict(payload),
        )

    def to_request_dict(self) -> dict[str, str]:
        value = self.value.strip()
        if not value:
            raise TwitterConfigurationException("filtered stream rule value cannot be empty")

        payload = {"value": value}
        if self.tag.strip():
            payload["tag"] = self.tag.strip()
        return payload


@dataclass
class TwitterStreamMatch:
    id: str
    tag: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TwitterStreamMatch:
        return cls(
            id=str(payload.get("id") or ""),
            tag=str(payload.get("tag") or ""),
            raw=dict(payload),
        )


@dataclass
class TwitterRuleMutationResult:
    data: list[TwitterStreamRule] = field(default_factory=list)
    meta: dict[str, Any] = field(default_factory=dict)
    errors: list[dict[str, Any]] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> TwitterRuleMutationResult:
        return cls(
            data=[
                TwitterStreamRule.from_dict(item)
                for item in payload.get("data", [])
                if isinstance(item, dict)
            ],
            meta=dict(payload.get("meta") or {}),
            errors=[item for item in payload.get("errors", []) if isinstance(item, dict)],
            raw=dict(payload),
        )


@dataclass
class TwitterStreamEvent:
    post: TwitterPost | None = None
    includes: TwitterIncludes = field(default_factory=TwitterIncludes)
    matching_rules: list[TwitterStreamMatch] = field(default_factory=list)
    errors: list[dict[str, Any]] = field(default_factory=list)
    keepalive: bool = False
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> TwitterStreamEvent:
        data = payload.get("data")
        post = TwitterPost.from_dict(data) if isinstance(data, dict) else None
        return cls(
            post=post,
            includes=TwitterIncludes.from_dict(payload.get("includes")),
            matching_rules=[
                TwitterStreamMatch.from_dict(item)
                for item in payload.get("matching_rules", [])
                if isinstance(item, dict)
            ],
            errors=[item for item in payload.get("errors", []) if isinstance(item, dict)],
            raw=dict(payload),
        )


def _coerce_rules(
    rules: Sequence[TwitterStreamRule | dict[str, Any] | str],
) -> list[dict[str, str]]:
    normalized: list[dict[str, str]] = []
    for rule in rules:
        if isinstance(rule, TwitterStreamRule):
            normalized.append(rule.to_request_dict())
            continue
        if isinstance(rule, str):
            normalized.append(TwitterStreamRule(value=rule).to_request_dict())
            continue
        if isinstance(rule, dict):
            normalized.append(TwitterStreamRule.from_dict(rule).to_request_dict())
            continue
        raise TwitterConfigurationException(
            f"unsupported filtered stream rule payload: {type(rule)}"
        )
    if not normalized:
        raise TwitterConfigurationException("at least one filtered stream rule is required")
    return normalized


def _raise_stream_exception(operation: str, exc: StreamError) -> None:
    payload = _payload_from_text(exc.response_body)
    if exc.status_code is not None:
        _raise_api_error(
            operation,
            status_code=exc.status_code,
            payload=payload,
            fallback_detail=str(exc),
        )
    raise TwitterTransportException(operation, str(exc)) from exc


class TwitterStreamClient:
    """Rule management and streaming helpers for filtered and sampled streams."""

    def __init__(
        self,
        bearer_token: str | None = None,
        *,
        client: TwitterClient | None = None,
        sdk_client: Any | None = None,
        base_url: str = API_BASE_URL,
        user_agent: str = DEFAULT_USER_AGENT,
        connect_timeout: float = 15.0,
        read_timeout: float = 90.0,
        api_call_log_path: str | Path | None = None,
    ):
        if client is None:
            client = TwitterClient(
                bearer_token,
                sdk_client=sdk_client,
                base_url=base_url,
                user_agent=user_agent,
                api_call_log_path=api_call_log_path,
            )
        self._client = client
        self.connect_timeout = connect_timeout
        self.read_timeout = read_timeout

    @classmethod
    def from_env(
        cls,
        *,
        env_var: str = "TWITTER_BEARER_TOKEN",
        **kwargs: Any,
    ) -> TwitterStreamClient:
        import os

        token = os.getenv(env_var, "").strip()
        if not token:
            raise TwitterAuthenticationException(f"environment variable {env_var} is not set")
        return cls(token, **kwargs)

    @classmethod
    def from_client(
        cls,
        client: TwitterClient,
        *,
        connect_timeout: float = 15.0,
        read_timeout: float = 90.0,
    ) -> TwitterStreamClient:
        return cls(
            client=client,
            connect_timeout=connect_timeout,
            read_timeout=read_timeout,
        )

    @property
    def client(self) -> TwitterClient:
        return self._client

    @property
    def sdk(self) -> Any:
        return self._client.sdk

    def list_rules(self) -> list[TwitterStreamRule]:
        rules: list[TwitterStreamRule] = []
        try:
            pages = self.client._recorded_sdk_iterable(
                "stream.get_rules",
                {},
                lambda: self.sdk.stream.get_rules(),
            )
            for page in pages:
                payload = _payload_from_sdk(page)
                rules.extend(
                    TwitterStreamRule.from_dict(item)
                    for item in payload.get("data", [])
                    if isinstance(item, dict)
                )
        except Exception as exc:
            _raise_sdk_exception("list filtered stream rules", exc)
        return rules

    def add_rules(
        self,
        rules: Sequence[TwitterStreamRule | dict[str, Any] | str],
        *,
        dry_run: bool = False,
    ) -> TwitterRuleMutationResult:
        body = UpdateRulesRequest.model_validate({"add": _coerce_rules(rules)})
        try:
            response = self.client._recorded_sdk_call(
                "stream.update_rules",
                {
                    "body": body.model_dump(exclude_none=True, by_alias=True),
                    "dry_run": dry_run,
                },
                lambda: self.sdk.stream.update_rules(body=body, dry_run=dry_run),
            )
        except Exception as exc:
            _raise_sdk_exception("add filtered stream rules", exc)
        return TwitterRuleMutationResult.from_payload(_payload_from_sdk(response))

    def delete_rules(
        self,
        rule_ids: Sequence[str] | str,
        *,
        dry_run: bool = False,
    ) -> TwitterRuleMutationResult:
        normalized_ids = _normalize_items(rule_ids)
        if not normalized_ids:
            raise TwitterConfigurationException("at least one rule id is required")

        body = UpdateRulesRequest.model_validate({"delete": {"ids": normalized_ids}})
        try:
            response = self.client._recorded_sdk_call(
                "stream.update_rules",
                {
                    "body": body.model_dump(exclude_none=True, by_alias=True),
                    "dry_run": dry_run,
                },
                lambda: self.sdk.stream.update_rules(body=body, dry_run=dry_run),
            )
        except Exception as exc:
            _raise_sdk_exception("delete filtered stream rules", exc)
        return TwitterRuleMutationResult.from_payload(_payload_from_sdk(response))

    def clear_rules(self, *, dry_run: bool = False) -> TwitterRuleMutationResult:
        rule_ids = [rule.id for rule in self.list_rules() if rule.id]
        if not rule_ids:
            return TwitterRuleMutationResult(raw={"data": [], "meta": {"deleted": 0}})
        return self.delete_rules(rule_ids, dry_run=dry_run)

    def replace_rules(
        self,
        rules: Sequence[TwitterStreamRule | dict[str, Any] | str],
        *,
        dry_run: bool = False,
    ) -> TwitterRuleMutationResult:
        existing_ids = [rule.id for rule in self.list_rules() if rule.id]
        if existing_ids:
            self.delete_rules(existing_ids, dry_run=dry_run)
        if not rules:
            return TwitterRuleMutationResult(raw={"data": [], "meta": {"added": 0}})
        return self.add_rules(rules, dry_run=dry_run)

    def iter_filtered(
        self,
        *,
        backfill_minutes: int | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        post_fields: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        media_fields: str | Sequence[str] | None = None,
        poll_fields: str | Sequence[str] | None = None,
        user_fields: str | Sequence[str] | None = None,
        place_fields: str | Sequence[str] | None = None,
    ) -> Iterator[TwitterStreamEvent]:
        if backfill_minutes is not None and (backfill_minutes < 1 or backfill_minutes > 5):
            raise TwitterConfigurationException("backfill_minutes must be between 1 and 5")

        request = {
            "backfill_minutes": backfill_minutes,
            "start_time": format_rfc3339(start_time),
            "end_time": format_rfc3339(end_time),
            "tweet_fields": _fields(tweet_fields or post_fields, DEFAULT_POST_FIELDS),
            "expansions": _fields(expansions, DEFAULT_POST_EXPANSIONS),
            "media_fields": _fields(media_fields, DEFAULT_MEDIA_FIELDS),
            "poll_fields": _fields(poll_fields, DEFAULT_POLL_FIELDS),
            "user_fields": _fields(user_fields, DEFAULT_USER_FIELDS),
            "place_fields": _fields(place_fields, DEFAULT_PLACE_FIELDS),
            "stream_config": self._stream_config(),
        }
        try:
            for event in self.client._recorded_sdk_iterable(
                "stream.posts",
                request,
                lambda: self.sdk.stream.posts(**request),
            ):
                yield TwitterStreamEvent.from_dict(_payload_from_sdk(event))
        except StreamError as exc:
            _raise_stream_exception("stream filtered posts", exc)
        except Exception as exc:
            _raise_sdk_exception("stream filtered posts", exc)

    def subscribe_filtered(
        self,
        on_event: Callable[[TwitterStreamEvent], Any],
        *,
        reconnect: bool = True,
        max_retries: int | None = None,
        max_events: int | None = None,
        initial_backoff_seconds: float = 1.0,
        max_backoff_seconds: float = 60.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        stop_condition: Callable[[], bool] | None = None,
        **stream_kwargs: Any,
    ) -> int:
        return self._subscribe(
            on_event=on_event,
            stream_factory=lambda: self.iter_filtered(**stream_kwargs),
            reconnect=reconnect,
            max_retries=max_retries,
            max_events=max_events,
            initial_backoff_seconds=initial_backoff_seconds,
            max_backoff_seconds=max_backoff_seconds,
            sleep_fn=sleep_fn,
            stop_condition=stop_condition,
        )

    def iter_sample(
        self,
        *,
        post_fields: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        media_fields: str | Sequence[str] | None = None,
        poll_fields: str | Sequence[str] | None = None,
        user_fields: str | Sequence[str] | None = None,
        place_fields: str | Sequence[str] | None = None,
    ) -> Iterator[TwitterStreamEvent]:
        request = {
            "tweet_fields": _fields(tweet_fields or post_fields, DEFAULT_POST_FIELDS),
            "expansions": _fields(expansions, DEFAULT_POST_EXPANSIONS),
            "media_fields": _fields(media_fields, DEFAULT_MEDIA_FIELDS),
            "poll_fields": _fields(poll_fields, DEFAULT_POLL_FIELDS),
            "user_fields": _fields(user_fields, DEFAULT_USER_FIELDS),
            "place_fields": _fields(place_fields, DEFAULT_PLACE_FIELDS),
            "stream_config": self._stream_config(),
        }
        try:
            for event in self.client._recorded_sdk_iterable(
                "stream.posts_sample",
                request,
                lambda: self.sdk.stream.posts_sample(**request),
            ):
                yield TwitterStreamEvent.from_dict(_payload_from_sdk(event))
        except StreamError as exc:
            _raise_stream_exception("stream sampled posts", exc)
        except Exception as exc:
            _raise_sdk_exception("stream sampled posts", exc)

    def subscribe_sample(
        self,
        on_event: Callable[[TwitterStreamEvent], Any],
        *,
        reconnect: bool = True,
        max_retries: int | None = None,
        max_events: int | None = None,
        initial_backoff_seconds: float = 1.0,
        max_backoff_seconds: float = 60.0,
        sleep_fn: Callable[[float], None] = time.sleep,
        stop_condition: Callable[[], bool] | None = None,
        **stream_kwargs: Any,
    ) -> int:
        return self._subscribe(
            on_event=on_event,
            stream_factory=lambda: self.iter_sample(**stream_kwargs),
            reconnect=reconnect,
            max_retries=max_retries,
            max_events=max_events,
            initial_backoff_seconds=initial_backoff_seconds,
            max_backoff_seconds=max_backoff_seconds,
            sleep_fn=sleep_fn,
            stop_condition=stop_condition,
        )

    def _subscribe(
        self,
        *,
        on_event: Callable[[TwitterStreamEvent], Any],
        stream_factory: Callable[[], Iterator[TwitterStreamEvent]],
        reconnect: bool,
        max_retries: int | None,
        max_events: int | None,
        initial_backoff_seconds: float,
        max_backoff_seconds: float,
        sleep_fn: Callable[[float], None],
        stop_condition: Callable[[], bool] | None,
    ) -> int:
        processed = 0
        retry_count = 0
        backoff_seconds = max(initial_backoff_seconds, 0.0)

        while True:
            if stop_condition and stop_condition():
                return processed

            try:
                for event in stream_factory():
                    if stop_condition and stop_condition():
                        return processed
                    on_event(event)
                    processed += 1
                    retry_count = 0
                    backoff_seconds = max(initial_backoff_seconds, 0.0)
                    if max_events is not None and processed >= max_events:
                        return processed
            except (TwitterTransportException, TwitterRateLimitException) as exc:
                if not reconnect:
                    raise
                retry_count += 1
                if max_retries is not None and retry_count > max_retries:
                    raise
                wait_seconds = backoff_seconds
                if isinstance(exc, TwitterRateLimitException) and exc.rate_limit_reset:
                    wait_seconds = max(wait_seconds, exc.rate_limit_reset - time.time())
                if wait_seconds > 0:
                    sleep_fn(wait_seconds)
                backoff_seconds = min(max(wait_seconds * 2, 1.0), max_backoff_seconds)
                continue

            if not reconnect or (max_events is not None and processed >= max_events):
                return processed
            if stop_condition and stop_condition():
                return processed
            if backoff_seconds > 0:
                sleep_fn(backoff_seconds)
            backoff_seconds = min(max(backoff_seconds * 2, 1.0), max_backoff_seconds)

    def _stream_config(self) -> StreamConfig:
        return StreamConfig(
            max_retries=0,
            initial_backoff=1.0,
            max_backoff=1.0,
            jitter=False,
            timeout=(self.connect_timeout, self.read_timeout),
        )


TwitterRealtimeSubscriber = TwitterStreamClient
