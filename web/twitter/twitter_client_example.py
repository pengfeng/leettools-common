"""Manual CLI for exercising the feed-oriented X client helpers."""

from __future__ import annotations

import signal
import time
from collections.abc import Callable, Sequence

import click

from .twitter_client import TwitterClient
from .twitter_client_exceptions import (
    TwitterApiException,
    TwitterException,
    TwitterRateLimitException,
)
from .twitter_client_models import TwitterApiResult, TwitterPost, TwitterUser
from .twitter_client_query import build_search_query, normalize_username

_PROJECT_REQUIRED_FRAGMENT = "attached to a project"
_CLIENT_NOT_ENROLLED_REASON = "client-not-enrolled"
_stop_requested = False


def _handle_sigint(signum: int, frame: object) -> None:
    del signum, frame
    global _stop_requested
    _stop_requested = True
    click.echo("\nShutting down gracefully...")


def _prepare_command() -> None:
    global _stop_requested
    _stop_requested = False
    signal.signal(signal.SIGINT, _handle_sigint)


def _format_twitter_error(exc: TwitterException) -> str:
    if isinstance(exc, TwitterRateLimitException):
        reset_suffix = (
            f" Rate limit resets at unix timestamp {exc.rate_limit_reset}."
            if exc.rate_limit_reset is not None
            else ""
        )
        return f"{exc}{reset_suffix}"

    if isinstance(exc, TwitterApiException):
        detail = exc.detail.lower()
        reason = str(exc.response_body.get("reason") or "").strip().lower()
        client_id = str(exc.response_body.get("client_id") or "").strip()
        required_enrollment = str(exc.response_body.get("required_enrollment") or "").strip()

        if exc.status_code == 401:
            return (
                "X rejected the user-context credentials for this command. "
                "For list writes, make sure TWITTER_CONSUMER_KEY, TWITTER_CONSUMER_SECRET, "
                "TWITTER_ACCESS_TOKEN, and TWITTER_ACCESS_TOKEN_SECRET all come from the same "
                "developer App, that the App permission is Read and write or Read, write, and "
                "Direct Messages, and regenerate the access token + secret after any permission "
                "change."
            )

        if exc.status_code == 403 and reason == _CLIENT_NOT_ENROLLED_REASON:
            enrollment_suffix = (
                f" X reports required enrollment: {required_enrollment}."
                if required_enrollment
                else ""
            )
            client_suffix = f" for client {client_id}" if client_id else ""
            return (
                f"X API v2 rejected the bearer token{client_suffix}: app is not enrolled for API "
                f"access ({reason}). Enable API access or billing for that app in the Developer "
                f"Console, regenerate TWITTER_BEARER_TOKEN, and retry.{enrollment_suffix}"
            )

        if exc.status_code == 403 and _PROJECT_REQUIRED_FRAGMENT in detail:
            return (
                "X API v2 rejected the credentials for this command. "
                "Use keys and tokens from a developer App attached to a Project "
                "and update TWITTER_BEARER_TOKEN before retrying."
            )

    return str(exc)


def _abort_for_twitter_error(exc: TwitterException, *, context: str | None = None) -> None:
    message = _format_twitter_error(exc)
    if context:
        click.echo(f"{context}: {message}", err=True)
    else:
        click.echo(message, err=True)
    raise SystemExit(2)


def _is_global_api_error(exc: TwitterException) -> bool:
    if not isinstance(exc, TwitterApiException):
        return True
    reason = str(exc.response_body.get("reason") or "").strip().lower()
    return exc.status_code == 401 or (
        exc.status_code == 403
        and (
            reason == _CLIENT_NOT_ENROLLED_REASON
            or _PROJECT_REQUIRED_FRAGMENT in exc.detail.lower()
        )
    )


def _remaining_events(max_events: int | None, total_printed: int) -> int | None:
    if max_events is None:
        return None
    return max(max_events - total_printed, 0)


def _describe_user(user: TwitterUser) -> str:
    if user.username:
        return f"@{user.username}"
    return f"user:{user.id}"


def _normalize_source_usernames(usernames: Sequence[str]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for username in usernames:
        candidate = normalize_username(username)
        if not candidate:
            continue
        key = candidate.casefold()
        if key in seen:
            continue
        seen.add(key)
        normalized.append(candidate)
    return normalized


def _should_abort_batch_operation(exc: TwitterException) -> bool:
    return isinstance(exc, TwitterRateLimitException) or _is_global_api_error(exc)


def _format_post(post: TwitterPost, result: TwitterApiResult[list[TwitterPost]]) -> str:
    author = result.includes.resolve_author(post)
    author_str = f"@{author.username}" if author else f"user:{post.author_id}"
    created = post.created_at.isoformat() if post.created_at else "unknown-time"
    text = post.full_text.replace("\n", " ")
    metrics = post.public_metrics or {}
    likes = metrics.get("like_count", 0)
    reposts = metrics.get("retweet_count", 0) or metrics.get("repost_count", 0)
    replies = metrics.get("reply_count", 0)
    return f"[{created}] {author_str}: {text}\n    likes={likes} rt={reposts} replies={replies}"


def _print_posts(
    posts: Sequence[TwitterPost],
    result: TwitterApiResult[list[TwitterPost]],
    *,
    limit: int | None = None,
) -> int:
    printed = 0
    for post in posts:
        if limit is not None and printed >= limit:
            break
        click.echo(_format_post(post, result))
        click.echo()
        printed += 1
    return printed


def _stream_single_source(
    *,
    label: str,
    fetch_initial: Callable[[], TwitterApiResult[list[TwitterPost]]],
    fetch_updates: Callable[[str | None], TwitterApiResult[list[TwitterPost]]],
    max_events: int | None,
    interval: int,
) -> None:
    total_printed = 0
    since_id: str | None = None

    result = fetch_initial()
    if result.data:
        click.echo(label)
        total_printed += _print_posts(
            result.data,
            result,
            limit=_remaining_events(max_events, total_printed),
        )
        since_id = result.meta.newest_id or (result.data[0].id if result.data else None)
        if max_events is not None and total_printed >= max_events:
            return

    while not _stop_requested:
        time.sleep(interval)
        if _stop_requested:
            return

        result = fetch_updates(since_id)
        if result.data:
            total_printed += _print_posts(
                list(reversed(result.data)),
                result,
                limit=_remaining_events(max_events, total_printed),
            )
            since_id = result.meta.newest_id or (result.data[0].id if result.data else since_id)
            if max_events is not None and total_printed >= max_events:
                return


def _stream_user_timelines(
    client: TwitterClient,
    users: Sequence[TwitterUser],
    *,
    max_events: int | None,
    interval: int,
) -> None:
    tracked_users = {user.id: user for user in users}
    since_ids: dict[str, str | None] = {user.id: None for user in users}
    total_printed = 0

    for user in list(tracked_users.values()):
        if _stop_requested:
            return
        try:
            result = client.user_posts(user.id, limit=10)
        except TwitterException as exc:
            if _is_global_api_error(exc):
                _abort_for_twitter_error(exc, context=f"Error fetching {_describe_user(user)}")
            click.echo(f"Skipping {_describe_user(user)}: {_format_twitter_error(exc)}", err=True)
            tracked_users.pop(user.id, None)
            continue

        if result.data:
            click.echo(f"--- Recent tweets from {_describe_user(user)} ---")
            total_printed += _print_posts(
                result.data,
                result,
                limit=_remaining_events(max_events, total_printed),
            )
            since_ids[user.id] = result.meta.newest_id or result.data[0].id
            if max_events is not None and total_printed >= max_events:
                return

    while tracked_users and not _stop_requested:
        time.sleep(interval)
        if _stop_requested:
            return

        for user_id, user in list(tracked_users.items()):
            if _stop_requested:
                return
            try:
                result = client.user_posts(user_id, limit=100, since_id=since_ids[user_id])
            except TwitterException as exc:
                if _is_global_api_error(exc):
                    _abort_for_twitter_error(exc, context=f"Error fetching {_describe_user(user)}")
                click.echo(
                    f"Skipping {_describe_user(user)}: {_format_twitter_error(exc)}", err=True
                )
                tracked_users.pop(user_id, None)
                continue

            if result.data:
                total_printed += _print_posts(
                    list(reversed(result.data)),
                    result,
                    limit=_remaining_events(max_events, total_printed),
                )
                since_ids[user_id] = result.meta.newest_id or result.data[0].id
                if max_events is not None and total_printed >= max_events:
                    return


@click.group()
@click.option(
    "--env-var",
    default="TWITTER_BEARER_TOKEN",
    help="Environment variable containing the bearer token.",
)
@click.option(
    "--max-events",
    type=int,
    default=None,
    help="Stop after receiving this many tweets. Default: unlimited.",
)
@click.option(
    "--interval",
    type=int,
    default=30,
    show_default=True,
    help="Polling interval in seconds between API calls.",
)
@click.pass_context
def cli(ctx: click.Context, env_var: str, max_events: int | None, interval: int) -> None:
    """Feed-oriented polling examples using the official X Python SDK."""
    ctx.ensure_object(dict)
    ctx.obj["env_var"] = env_var
    ctx.obj["max_events"] = max_events
    ctx.obj["interval"] = interval


@cli.command()
@click.option(
    "--following-of",
    required=True,
    help="Username whose followed accounts should be tracked (without @).",
)
@click.option(
    "--max-following",
    type=int,
    default=25,
    show_default=True,
    help="Maximum number of followed accounts to poll.",
)
@click.pass_context
def stream(ctx: click.Context, following_of: str, max_following: int) -> None:
    """Stream tweets from the accounts followed by a given user."""
    _prepare_command()

    if max_following <= 0:
        click.echo("Error: --max-following must be positive.", err=True)
        raise SystemExit(1)

    try:
        client = TwitterClient.from_env(env_var=ctx.obj["env_var"])
        source_user, followed_users = client.get_following_by_username(
            following_of,
            limit=max_following,
            page_size=min(max_following, 1000),
        )
    except TwitterException as exc:
        _abort_for_twitter_error(exc)

    if source_user is None:
        click.echo(f"Error: user @{following_of.lstrip('@')} was not found.", err=True)
        raise SystemExit(1)

    click.echo(f"Fetching up to {max_following} followed account(s) for @{source_user.username}...")
    accessible_users = [user for user in followed_users if user.protected is not True]
    skipped_protected = len(followed_users) - len(accessible_users)

    if not accessible_users:
        click.echo("Error: no accessible followed accounts were found.", err=True)
        raise SystemExit(1)

    if skipped_protected:
        click.echo(f"Skipping {skipped_protected} protected account(s).")
    click.echo(
        f"Tracking {len(accessible_users)} followed account(s). "
        f"Polling every {ctx.obj['interval']}s..."
    )

    _stream_user_timelines(
        client,
        accessible_users,
        max_events=ctx.obj["max_events"],
        interval=ctx.obj["interval"],
    )


@cli.command("create-list-from-user-following")
@click.argument("list_name")
@click.argument("usernames", nargs=-1, required=True)
@click.option(
    "--description",
    default=None,
    help="Optional description for the created list.",
)
@click.option(
    "--max-following-per-user",
    type=int,
    default=None,
    help="Optional cap on how many followed accounts to load per source user.",
)
@click.option(
    "--private/--public",
    "private_list",
    default=True,
    show_default=True,
    help="Whether the created list should be private.",
)
@click.pass_context
def create_list_from_user_following(
    ctx: click.Context,
    list_name: str,
    usernames: tuple[str, ...],
    description: str | None,
    max_following_per_user: int | None,
    private_list: bool,
) -> None:
    """Create one list from the combined following graph of one or more users."""
    normalized_sources = _normalize_source_usernames(usernames)
    if not normalized_sources:
        click.echo("Error: provide at least one valid username.", err=True)
        raise SystemExit(1)
    if max_following_per_user is not None and max_following_per_user <= 0:
        click.echo("Error: --max-following-per-user must be positive.", err=True)
        raise SystemExit(1)

    try:
        client = TwitterClient.from_env(env_var=ctx.obj["env_var"])
    except TwitterException as exc:
        _abort_for_twitter_error(exc)

    followed_by_id: dict[str, TwitterUser] = {}
    missing_sources: list[str] = []
    loaded_sources: list[str] = []
    duplicate_count = 0

    click.echo(
        f"Loading followed accounts from {len(normalized_sources)} source user(s): "
        + ", ".join(f"@{username}" for username in normalized_sources)
    )

    for username in normalized_sources:
        try:
            source_user, followed_users = client.get_following_by_username(
                username,
                limit=max_following_per_user,
                page_size=min(max_following_per_user or 1000, 1000),
            )
        except TwitterException as exc:
            if _should_abort_batch_operation(exc):
                _abort_for_twitter_error(exc, context=f"Error loading following for @{username}")
            click.echo(
                f"Skipping @{username}: {_format_twitter_error(exc)}",
                err=True,
            )
            continue

        if source_user is None:
            missing_sources.append(username)
            click.echo(f"Skipping @{username}: user not found.", err=True)
            continue

        source_label = _describe_user(source_user)
        loaded_sources.append(source_label)
        click.echo(f"Loaded {len(followed_users)} followed account(s) from {source_label}.")

        for followed_user in followed_users:
            if not followed_user.id:
                continue
            if followed_user.id in followed_by_id:
                duplicate_count += 1
                continue
            followed_by_id[followed_user.id] = followed_user

    if not followed_by_id:
        click.echo("Error: no followed accounts were found to add to the new list.", err=True)
        raise SystemExit(1)

    try:
        created_list = client.create_list(
            list_name,
            description=description,
            private=private_list,
        ).data
    except TwitterException as exc:
        _abort_for_twitter_error(exc, context=f"Error creating list {list_name!r}")

    if created_list is None or not created_list.id:
        click.echo("Error: X did not return a list ID for the created list.", err=True)
        raise SystemExit(1)

    click.echo(
        f"Created list {created_list.name or list_name!r} ({created_list.id}). "
        f"Adding {len(followed_by_id)} unique member(s)..."
    )

    added_count = 0
    failed_members: list[str] = []
    for user in followed_by_id.values():
        try:
            added = client.add_list_member(created_list.id, user.id)
        except TwitterException as exc:
            if _should_abort_batch_operation(exc):
                _abort_for_twitter_error(exc, context=f"Error adding {_describe_user(user)}")
            failed_members.append(f"{_describe_user(user)}: {_format_twitter_error(exc)}")
            continue
        if added:
            added_count += 1
        else:
            failed_members.append(f"{_describe_user(user)}: X did not confirm membership")

    click.echo(
        f"Finished list creation. Added {added_count}/{len(followed_by_id)} unique member(s)."
    )
    if loaded_sources:
        click.echo("Sources: " + ", ".join(loaded_sources))
    if duplicate_count:
        click.echo(f"Skipped {duplicate_count} duplicate followed account(s) across sources.")
    if missing_sources:
        click.echo(
            "Missing source user(s): " + ", ".join(f"@{username}" for username in missing_sources),
            err=True,
        )
    if failed_members:
        click.echo("Failed members:", err=True)
        for item in failed_members:
            click.echo(f"  {item}", err=True)


@cli.command("stream-list")
@click.option("--list-id", required=True, help="Twitter list ID to stream tweets from.")
@click.pass_context
def stream_list(ctx: click.Context, list_id: str) -> None:
    """Stream tweets from a list timeline."""
    _prepare_command()

    try:
        client = TwitterClient.from_env(env_var=ctx.obj["env_var"])
        click.echo(f"Streaming tweets from list {list_id}. Polling every {ctx.obj['interval']}s...")
        _stream_single_source(
            label=f"--- Recent tweets from list {list_id} ---",
            fetch_initial=lambda: client.list_posts(list_id, limit=10),
            fetch_updates=lambda since_id: client.list_posts(list_id, limit=100, since_id=since_id),
            max_events=ctx.obj["max_events"],
            interval=ctx.obj["interval"],
        )
    except TwitterException as exc:
        _abort_for_twitter_error(exc)


@cli.command("stream-search")
@click.option("--query", "-q", required=True, help="Search query string.")
@click.option("--lang", default=None, help="Filter by language code (for example en, ja).")
@click.option("--no-retweets", is_flag=True, help="Exclude retweets.")
@click.pass_context
def stream_search(
    ctx: click.Context,
    query: str,
    lang: str | None,
    no_retweets: bool,
) -> None:
    """Stream tweets matching a search query by polling recent search."""
    _prepare_command()

    search_query = build_search_query(
        raw_clauses=[query],
        lang=lang,
        is_retweet=False if no_retweets else None,
    )

    try:
        client = TwitterClient.from_env(env_var=ctx.obj["env_var"])
        click.echo(f"Polling tweets matching: {search_query}")
        click.echo(f"Polling every {ctx.obj['interval']}s...")
        _stream_single_source(
            label="--- Recent matching tweets ---",
            fetch_initial=lambda: client.search_recent_posts(search_query, limit=10),
            fetch_updates=lambda since_id: client.search_recent_posts(
                search_query,
                limit=100,
                since_id=since_id,
                sort_order="recency",
            ),
            max_events=ctx.obj["max_events"],
            interval=ctx.obj["interval"],
        )
    except TwitterException as exc:
        _abort_for_twitter_error(exc)


if __name__ == "__main__":
    cli()
