"""Feed-oriented X client built on top of the official Python XDK."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any, TypeVar
from uuid import uuid4

import requests
from xdk import Client as XdkClient
from xdk.oauth1_auth import OAuth1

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
    TwitterApiException,
    TwitterAuthenticationException,
    TwitterConfigurationException,
    TwitterRateLimitException,
    TwitterTransportException,
)
from .twitter_client_models import (
    RateLimitStatus,
    TwitterApiResult,
    TwitterIncludes,
    TwitterList,
    TwitterPost,
    TwitterResponseMeta,
    TwitterUser,
    format_rfc3339,
)
from .twitter_client_query import normalize_username

T = TypeVar("T")
_DEFAULT_API_CALL_LOG_PATH = Path("twitter.api_call.jsonl")


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, str | int | float | bool):
        return value
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set):
        return [_jsonable(item) for item in value]

    payload = _payload_from_sdk(value)
    if payload:
        return _jsonable(payload)

    if isinstance(value, Exception):
        return {"type": type(value).__name__, "message": str(value)}

    return repr(value)


class TwitterApiCallRecorder:
    def __init__(self, log_path: str | Path | None = None):
        import os

        resolved_path = (
            log_path or os.getenv("TWITTER_API_CALL_LOG_PATH") or _DEFAULT_API_CALL_LOG_PATH
        )
        self.log_path = Path(resolved_path).expanduser()
        self._lock = Lock()

    def _write(self, payload: dict[str, Any]) -> None:
        payload = {"timestamp": datetime.now(UTC).isoformat().replace("+00:00", "Z"), **payload}
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps(payload, ensure_ascii=True, sort_keys=True)
        with self._lock:
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write(f"{line}\n")

    def record_call(
        self,
        function: str,
        parameters: dict[str, Any],
        invoke: Callable[[], Any],
    ) -> Any:
        call_id = uuid4().hex
        try:
            result = invoke()
        except Exception as exc:
            self._write(
                {
                    "call_id": call_id,
                    "function": function,
                    "parameters": _jsonable(parameters),
                    "phase": "error",
                    "error": _jsonable(exc),
                }
            )
            raise

        self._write(
            {
                "call_id": call_id,
                "function": function,
                "parameters": _jsonable(parameters),
                "phase": "return",
                "result": _jsonable(result),
            }
        )
        return result

    def record_iterable(
        self,
        function: str,
        parameters: dict[str, Any],
        invoke: Callable[[], Iterable[Any]],
    ) -> Iterable[Any]:
        call_id = uuid4().hex
        self._write(
            {
                "call_id": call_id,
                "function": function,
                "parameters": _jsonable(parameters),
                "phase": "start",
            }
        )

        def _iterator() -> Iterable[Any]:
            item_count = 0
            completed = False
            try:
                for item in invoke():
                    self._write(
                        {
                            "call_id": call_id,
                            "function": function,
                            "index": item_count,
                            "phase": "yield",
                            "result": _jsonable(item),
                        }
                    )
                    item_count += 1
                    yield item
                completed = True
            except Exception as exc:
                self._write(
                    {
                        "call_id": call_id,
                        "function": function,
                        "phase": "error",
                        "error": _jsonable(exc),
                        "yield_count": item_count,
                    }
                )
                raise
            finally:
                self._write(
                    {
                        "call_id": call_id,
                        "function": function,
                        "phase": "complete" if completed else "closed",
                        "yield_count": item_count,
                    }
                )

        return _iterator()


def _normalize_items(values: str | Sequence[str] | None) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        raw_values = [part.strip() for part in values.split(",")]
    else:
        raw_values = [str(value).strip() for value in values if value is not None]

    items: list[str] = []
    seen: set[str] = set()
    for value in raw_values:
        if not value or value in seen:
            continue
        seen.add(value)
        items.append(value)
    return items


def _fields(values: str | Sequence[str] | None, default: Sequence[str]) -> list[str] | None:
    normalized = _normalize_items(values)
    if normalized:
        return normalized
    return list(default)


def _optional_fields(values: str | Sequence[str] | None) -> list[str] | None:
    normalized = _normalize_items(values)
    return normalized or None


def _validate_count(name: str, value: int | None, *, minimum: int, maximum: int) -> None:
    if value is None:
        return
    if value < minimum or value > maximum:
        raise TwitterConfigurationException(
            f"{name} must be between {minimum} and {maximum}, got {value}"
        )


def _payload_from_sdk(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return dict(value)

    model_dump = getattr(value, "model_dump", None)
    if callable(model_dump):
        payload = model_dump(exclude_none=True, by_alias=True)
        if isinstance(payload, dict):
            return dict(payload)

    as_dict = getattr(value, "dict", None)
    if callable(as_dict):
        payload = as_dict(exclude_none=True, by_alias=True)
        if isinstance(payload, dict):
            return dict(payload)

    return {}


def _payload_from_text(value: str | bytes | None) -> dict[str, Any]:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if not value:
        return {}
    try:
        payload = json.loads(value)
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _payload_from_response(response: requests.Response | None) -> dict[str, Any]:
    if response is None:
        return {}
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    return payload if isinstance(payload, dict) else {}


def _raise_api_error(
    operation: str,
    *,
    status_code: int | None,
    payload: dict[str, Any],
    headers: dict[str, Any] | None = None,
    fallback_detail: str | None = None,
) -> None:
    detail = payload.get("detail") or payload.get("title") or fallback_detail or operation
    rate_limit = RateLimitStatus.from_headers(headers)

    if status_code == 401:
        raise TwitterAuthenticationException(detail or "unauthorized")

    if status_code == 429:
        raise TwitterRateLimitException(
            detail=detail or "rate limit exceeded",
            title=payload.get("title"),
            errors=[item for item in payload.get("errors", []) if isinstance(item, dict)],
            response_body=payload,
            rate_limit_reset=rate_limit.reset_at,
            rate_limit_remaining=rate_limit.remaining,
        )

    if status_code is not None:
        raise TwitterApiException(
            status_code=status_code,
            detail=detail or operation,
            title=payload.get("title"),
            errors=[item for item in payload.get("errors", []) if isinstance(item, dict)],
            response_body=payload,
            rate_limit_reset=rate_limit.reset_at,
            rate_limit_remaining=rate_limit.remaining,
        )

    raise TwitterTransportException(operation, fallback_detail or "unknown transport error")


def _raise_sdk_exception(operation: str, exc: Exception) -> None:
    if isinstance(exc, ValueError) and "Authentication required for this endpoint" in str(exc):
        raise TwitterAuthenticationException(str(exc)) from exc

    if isinstance(exc, requests.HTTPError):
        response = exc.response
        _raise_api_error(
            operation,
            status_code=response.status_code if response is not None else None,
            payload=_payload_from_response(response),
            headers=dict(response.headers) if response is not None else None,
            fallback_detail=str(exc),
        )

    if isinstance(exc, requests.RequestException):
        raise TwitterTransportException(operation, str(exc)) from exc

    raise TwitterTransportException(operation, str(exc)) from exc


def _empty_result(data: T) -> TwitterApiResult[T]:
    return TwitterApiResult(
        data=data,
        includes=TwitterIncludes(),
        meta=TwitterResponseMeta(),
        errors=[],
        rate_limit=RateLimitStatus(),
        raw={},
    )


def _parse_single_result(
    payload: dict[str, Any],
    parser: Callable[[dict[str, Any]], T],
) -> TwitterApiResult[T | None]:
    data = payload.get("data")
    parsed = parser(data) if isinstance(data, dict) else None
    return TwitterApiResult(
        data=parsed,
        includes=TwitterIncludes.from_dict(payload.get("includes")),
        meta=TwitterResponseMeta.from_dict(payload.get("meta")),
        errors=[item for item in payload.get("errors", []) if isinstance(item, dict)],
        rate_limit=RateLimitStatus(),
        raw=payload,
    )


def _parse_list_result(
    payload: dict[str, Any],
    parser: Callable[[dict[str, Any]], T],
) -> TwitterApiResult[list[T]]:
    data = [parser(item) for item in payload.get("data", []) if isinstance(item, dict)]
    return TwitterApiResult(
        data=data,
        includes=TwitterIncludes.from_dict(payload.get("includes")),
        meta=TwitterResponseMeta.from_dict(payload.get("meta")),
        errors=[item for item in payload.get("errors", []) if isinstance(item, dict)],
        rate_limit=RateLimitStatus(),
        raw=payload,
    )


def _is_after_since_id(value: Any, since_id: str) -> bool:
    candidate = str(value or "").strip()
    if not candidate:
        return False
    try:
        return int(candidate) > int(since_id)
    except ValueError:
        return candidate > since_id


class TwitterClient:
    """Higher-level read client for feed and polling use cases."""

    def __init__(
        self,
        bearer_token: str | None = None,
        *,
        access_token: str | None = None,
        client_id: str | None = None,
        client_secret: str | None = None,
        auth: OAuth1 | None = None,
        sdk_client: Any | None = None,
        base_url: str = API_BASE_URL,
        user_agent: str = DEFAULT_USER_AGENT,
        api_call_log_path: str | Path | None = None,
        api_call_recorder: TwitterApiCallRecorder | None = None,
    ):
        if sdk_client is None:
            token = bearer_token.strip() if bearer_token else ""
            resolved_access_token = access_token.strip() if access_token else ""
            if not token and not resolved_access_token and auth is None:
                raise TwitterAuthenticationException(
                    "bearer token or user-context credentials are required"
                )
            sdk_client = XdkClient(
                base_url=base_url,
                bearer_token=token or None,
                access_token=resolved_access_token or None,
                client_id=client_id,
                client_secret=client_secret,
                auth=auth,
            )
        self._sdk = sdk_client
        self._api_call_recorder = api_call_recorder or TwitterApiCallRecorder(api_call_log_path)
        self.base_url = base_url.rstrip("/")
        self.user_agent = user_agent
        session = getattr(self._sdk, "session", None)
        if session is not None and hasattr(session, "headers"):
            session.headers["User-Agent"] = user_agent

    @classmethod
    def from_env(
        cls,
        *,
        env_var: str = "TWITTER_BEARER_TOKEN",
        **kwargs: Any,
    ) -> TwitterClient:
        import os

        token = os.getenv(env_var, "").strip()
        access_token = os.getenv("TWITTER_ACCESS_TOKEN", "").strip()
        client_id = os.getenv("TWITTER_CLIENT_ID", "").strip() or None
        client_secret = os.getenv("TWITTER_CLIENT_SECRET", "").strip() or None
        consumer_key = os.getenv("TWITTER_CONSUMER_KEY", "").strip()
        consumer_secret = os.getenv("TWITTER_CONSUMER_SECRET", "").strip()
        access_token_secret = os.getenv("TWITTER_ACCESS_TOKEN_SECRET", "").strip()

        auth: OAuth1 | None = None
        if consumer_key or consumer_secret or access_token_secret:
            if not all([consumer_key, consumer_secret, access_token, access_token_secret]):
                raise TwitterAuthenticationException(
                    "OAuth 1.0a user auth requires TWITTER_ACCESS_TOKEN, "
                    "TWITTER_ACCESS_TOKEN_SECRET, TWITTER_CONSUMER_KEY, "
                    "and TWITTER_CONSUMER_SECRET"
                )
            callback = os.getenv("TWITTER_OAUTH_CALLBACK", "oob").strip() or "oob"
            auth = OAuth1(
                api_key=consumer_key,
                api_secret=consumer_secret,
                callback=callback,
                access_token=access_token,
                access_token_secret=access_token_secret,
            )
            access_token = ""

        if not token and not access_token and auth is None:
            raise TwitterAuthenticationException(
                f"environment variable {env_var} is not set and no user-context credentials were found"
            )

        return cls(
            token or None,
            access_token=access_token or None,
            client_id=client_id,
            client_secret=client_secret,
            auth=auth,
            **kwargs,
        )

    @property
    def sdk(self) -> Any:
        return self._sdk

    @property
    def api_call_recorder(self) -> TwitterApiCallRecorder:
        return self._api_call_recorder

    def _recorded_sdk_call(
        self,
        function: str,
        parameters: dict[str, Any],
        invoke: Callable[[], Any],
    ) -> Any:
        return self._api_call_recorder.record_call(function, parameters, invoke)

    def _recorded_sdk_iterable(
        self,
        function: str,
        parameters: dict[str, Any],
        invoke: Callable[[], Iterable[Any]],
    ) -> Iterable[Any]:
        return self._api_call_recorder.record_iterable(function, parameters, invoke)

    def _recorded_sdk_first_page(
        self,
        function: str,
        parameters: dict[str, Any],
        invoke: Callable[[], Iterable[Any]],
    ) -> dict[str, Any]:
        iterator = iter(self._recorded_sdk_iterable(function, parameters, invoke))
        try:
            page = next(iterator)
        except StopIteration:
            return {}
        finally:
            close = getattr(iterator, "close", None)
            if callable(close):
                close()
        return _payload_from_sdk(page)

    @property
    def has_user_context_auth(self) -> bool:
        if getattr(self._sdk, "access_token", None):
            return True
        auth = getattr(self._sdk, "auth", None)
        return bool(getattr(auth, "access_token", None))

    def _ensure_user_context_auth(self) -> None:
        if self.has_user_context_auth:
            return
        raise TwitterAuthenticationException(
            "list write operations require user-context auth. "
            "Set TWITTER_ACCESS_TOKEN or OAuth 1.0a credentials "
            "(TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_TOKEN_SECRET, "
            "TWITTER_CONSUMER_KEY, and TWITTER_CONSUMER_SECRET)."
        )

    def lookup_user(
        self,
        username: str,
        *,
        user_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
    ) -> TwitterApiResult[TwitterUser | None]:
        normalized = normalize_username(username)
        request = {
            "username": normalized,
            "user_fields": _fields(user_fields, DEFAULT_USER_FIELDS),
            "expansions": _optional_fields(expansions),
            "tweet_fields": _fields(tweet_fields, DEFAULT_POST_FIELDS),
        }
        try:
            response = self._recorded_sdk_call(
                "users.get_by_username",
                request,
                lambda: self._sdk.users.get_by_username(
                    request["username"],
                    user_fields=request["user_fields"],
                    expansions=request["expansions"],
                    tweet_fields=request["tweet_fields"],
                ),
            )
        except Exception as exc:
            _raise_sdk_exception(f"lookup user @{normalized}", exc)
        return _parse_single_result(_payload_from_sdk(response), TwitterUser.from_dict)

    def get_user(self, username: str, **kwargs: Any) -> TwitterUser | None:
        return self.lookup_user(username, **kwargs).data

    def get_following(
        self,
        user_id: str,
        *,
        limit: int | None = None,
        page_size: int = 1000,
        user_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
    ) -> list[TwitterUser]:
        if limit is not None and limit <= 0:
            raise TwitterConfigurationException("limit must be positive")
        _validate_count("page_size", page_size, minimum=1, maximum=1000)
        if limit is not None:
            page_size = min(page_size, limit)

        users: list[TwitterUser] = []
        request = {
            "id": user_id,
            "max_results": page_size,
            "user_fields": _fields(user_fields, DEFAULT_USER_FIELDS),
            "expansions": _optional_fields(expansions),
            "tweet_fields": _fields(tweet_fields, DEFAULT_POST_FIELDS),
        }
        try:
            pages = self._recorded_sdk_iterable(
                "users.get_following",
                request,
                lambda: self._sdk.users.get_following(**request),
            )
            for page in pages:
                result = _parse_list_result(_payload_from_sdk(page), TwitterUser.from_dict)
                users.extend(result.data)
                if limit is not None and len(users) >= limit:
                    return users[:limit]
        except Exception as exc:
            _raise_sdk_exception(f"load following for user {user_id}", exc)
        return users

    def get_following_by_username(
        self,
        username: str,
        *,
        limit: int | None = 25,
        page_size: int = 1000,
        user_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
    ) -> tuple[TwitterUser | None, list[TwitterUser]]:
        user = self.get_user(
            username,
            user_fields=user_fields,
            expansions=expansions,
            tweet_fields=tweet_fields,
        )
        if user is None:
            return None, []
        return (
            user,
            self.get_following(
                user.id,
                limit=limit,
                page_size=page_size,
                user_fields=user_fields,
                expansions=expansions,
                tweet_fields=tweet_fields,
            ),
        )

    def user_posts(
        self,
        user_id: str,
        *,
        since_id: str | None = None,
        until_id: str | None = None,
        limit: int | None = None,
        pagination_token: str | None = None,
        exclude: str | Sequence[str] | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        post_fields: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        media_fields: str | Sequence[str] | None = None,
        poll_fields: str | Sequence[str] | None = None,
        user_fields: str | Sequence[str] | None = None,
        place_fields: str | Sequence[str] | None = None,
    ) -> TwitterApiResult[list[TwitterPost]]:
        _validate_count("limit", limit, minimum=5, maximum=100)
        request = {
            "id": user_id,
            "since_id": since_id,
            "until_id": until_id,
            "max_results": limit,
            "pagination_token": pagination_token,
            "exclude": _optional_fields(exclude),
            "start_time": format_rfc3339(start_time),
            "end_time": format_rfc3339(end_time),
            "tweet_fields": _fields(tweet_fields or post_fields, DEFAULT_POST_FIELDS),
            "expansions": _fields(expansions, DEFAULT_POST_EXPANSIONS),
            "media_fields": _fields(media_fields, DEFAULT_MEDIA_FIELDS),
            "poll_fields": _fields(poll_fields, DEFAULT_POLL_FIELDS),
            "user_fields": _fields(user_fields, DEFAULT_USER_FIELDS),
            "place_fields": _fields(place_fields, DEFAULT_PLACE_FIELDS),
        }
        try:
            page = self._recorded_sdk_first_page(
                "users.get_posts",
                request,
                lambda: self._sdk.users.get_posts(**request),
            )
        except Exception as exc:
            _raise_sdk_exception(f"load posts for user {user_id}", exc)
        if not page:
            return _empty_result([])
        return _parse_list_result(page, TwitterPost.from_dict)

    def list_posts(
        self,
        list_id: str,
        *,
        since_id: str | None = None,
        limit: int | None = None,
        pagination_token: str | None = None,
        post_fields: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        media_fields: str | Sequence[str] | None = None,
        poll_fields: str | Sequence[str] | None = None,
        user_fields: str | Sequence[str] | None = None,
        place_fields: str | Sequence[str] | None = None,
    ) -> TwitterApiResult[list[TwitterPost]]:
        _validate_count("limit", limit, minimum=1, maximum=100)
        request = {
            "id": list_id,
            "max_results": limit,
            "pagination_token": pagination_token,
            "tweet_fields": _fields(tweet_fields or post_fields, DEFAULT_POST_FIELDS),
            "expansions": _fields(expansions, DEFAULT_POST_EXPANSIONS),
            "media_fields": _fields(media_fields, DEFAULT_MEDIA_FIELDS),
            "poll_fields": _fields(poll_fields, DEFAULT_POLL_FIELDS),
            "user_fields": _fields(user_fields, DEFAULT_USER_FIELDS),
            "place_fields": _fields(place_fields, DEFAULT_PLACE_FIELDS),
        }
        try:
            page = self._recorded_sdk_first_page(
                "lists.get_posts",
                request,
                lambda: self._sdk.lists.get_posts(**request),
            )
        except Exception as exc:
            _raise_sdk_exception(f"load posts for list {list_id}", exc)

        if since_id and page:
            page["data"] = [
                item
                for item in page.get("data", [])
                if isinstance(item, dict) and _is_after_since_id(item.get("id"), since_id)
            ]
            meta = dict(page.get("meta") or {})
            meta["result_count"] = len(page["data"])
            page["meta"] = meta

        if not page:
            return _empty_result([])
        return _parse_list_result(page, TwitterPost.from_dict)

    def create_list(
        self,
        name: str,
        *,
        description: str | None = None,
        private: bool | None = None,
    ) -> TwitterApiResult[TwitterList | None]:
        normalized_name = name.strip()
        if not normalized_name:
            raise TwitterConfigurationException("list name cannot be empty")

        self._ensure_user_context_auth()

        body: dict[str, Any] = {"name": normalized_name}
        normalized_description = description.strip() if description is not None else None
        if normalized_description:
            body["description"] = normalized_description
        if private is not None:
            body["private"] = private

        try:
            response = self._recorded_sdk_call(
                "lists.create",
                {"body": body},
                lambda: self._sdk.lists.create(body=body),
            )
        except Exception as exc:
            _raise_sdk_exception(f"create list {normalized_name!r}", exc)
        return _parse_single_result(_payload_from_sdk(response), TwitterList.from_dict)

    def add_list_member(self, list_id: str, user_id: str) -> bool:
        normalized_list_id = str(list_id).strip()
        normalized_user_id = str(user_id).strip()
        if not normalized_list_id:
            raise TwitterConfigurationException("list_id is required")
        if not normalized_user_id:
            raise TwitterConfigurationException("user_id is required")

        self._ensure_user_context_auth()
        request = {"id": normalized_list_id, "body": {"user_id": normalized_user_id}}

        try:
            response = self._recorded_sdk_call(
                "lists.add_member",
                request,
                lambda: self._sdk.lists.add_member(
                    id=normalized_list_id,
                    body={"user_id": normalized_user_id},
                ),
            )
        except Exception as exc:
            _raise_sdk_exception(
                f"add user {normalized_user_id} to list {normalized_list_id}",
                exc,
            )

        payload = _payload_from_sdk(response)
        data = payload.get("data")
        if isinstance(data, dict):
            return bool(data.get("is_member"))
        return False

    def search_recent_posts(
        self,
        query: str,
        *,
        since_id: str | None = None,
        until_id: str | None = None,
        limit: int | None = None,
        next_token: str | None = None,
        pagination_token: str | None = None,
        sort_order: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        post_fields: str | Sequence[str] | None = None,
        tweet_fields: str | Sequence[str] | None = None,
        expansions: str | Sequence[str] | None = None,
        media_fields: str | Sequence[str] | None = None,
        poll_fields: str | Sequence[str] | None = None,
        user_fields: str | Sequence[str] | None = None,
        place_fields: str | Sequence[str] | None = None,
    ) -> TwitterApiResult[list[TwitterPost]]:
        normalized_query = query.strip()
        if not normalized_query:
            raise TwitterConfigurationException("search query cannot be empty")
        _validate_count("limit", limit, minimum=10, maximum=100)

        request = {
            "query": normalized_query,
            "start_time": format_rfc3339(start_time),
            "end_time": format_rfc3339(end_time),
            "since_id": since_id,
            "until_id": until_id,
            "max_results": limit,
            "next_token": next_token,
            "pagination_token": pagination_token,
            "sort_order": sort_order,
            "tweet_fields": _fields(tweet_fields or post_fields, DEFAULT_POST_FIELDS),
            "expansions": _fields(expansions, DEFAULT_POST_EXPANSIONS),
            "media_fields": _fields(media_fields, DEFAULT_MEDIA_FIELDS),
            "poll_fields": _fields(poll_fields, DEFAULT_POLL_FIELDS),
            "user_fields": _fields(user_fields, DEFAULT_USER_FIELDS),
            "place_fields": _fields(place_fields, DEFAULT_PLACE_FIELDS),
        }
        try:
            page = self._recorded_sdk_first_page(
                "posts.search_recent",
                request,
                lambda: self._sdk.posts.search_recent(**request),
            )
        except Exception as exc:
            _raise_sdk_exception(f"search recent posts for query {normalized_query!r}", exc)
        if not page:
            return _empty_result([])
        return _parse_list_result(page, TwitterPost.from_dict)


TwitterApiClient = TwitterClient
