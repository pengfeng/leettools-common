"""Helpers for composing recent search queries."""

from __future__ import annotations

from collections.abc import Iterable

from .twitter_client_exceptions import TwitterConfigurationException


def quote_phrase(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise TwitterConfigurationException("search phrase cannot be empty")
    escaped = cleaned.replace('"', '\\"')
    return f'"{escaped}"'


def normalize_username(username: str) -> str:
    cleaned = username.strip().lstrip("@")
    if not cleaned:
        raise TwitterConfigurationException("username cannot be empty")
    if len(cleaned) > 15 or not all(ch.isalnum() or ch == "_" for ch in cleaned):
        raise TwitterConfigurationException(f"invalid X username: {username}")
    return cleaned


def normalize_hashtag(hashtag: str) -> str:
    cleaned = hashtag.strip().lstrip("#")
    if not cleaned:
        raise TwitterConfigurationException("hashtag cannot be empty")
    if any(ch.isspace() for ch in cleaned):
        raise TwitterConfigurationException(f"invalid hashtag: {hashtag}")
    return f"#{cleaned}"


def _normalize_term(term: str) -> str:
    cleaned = term.strip()
    if not cleaned:
        raise TwitterConfigurationException("search term cannot be empty")
    if any(ch.isspace() for ch in cleaned):
        return quote_phrase(cleaned)
    return cleaned


def _iter_values(values: Iterable[str] | None) -> list[str]:
    if values is None:
        return []
    normalized: list[str] = []
    for value in values:
        if value is None:
            continue
        cleaned = str(value).strip()
        if cleaned:
            normalized.append(cleaned)
    return normalized


def build_search_query(
    *,
    all_terms: Iterable[str] | None = None,
    any_terms: Iterable[str] | None = None,
    exact_phrases: Iterable[str] | None = None,
    exclude_terms: Iterable[str] | None = None,
    hashtags: Iterable[str] | None = None,
    from_users: Iterable[str] | None = None,
    to_users: Iterable[str] | None = None,
    mentions_users: Iterable[str] | None = None,
    lang: str | None = None,
    has_links: bool | None = None,
    is_reply: bool | None = None,
    is_quote: bool | None = None,
    is_retweet: bool | None = None,
    raw_clauses: Iterable[str] | None = None,
) -> str:
    """Build a valid X recent-search query string from common feed filters."""

    clauses: list[str] = []
    clauses.extend(_normalize_term(term) for term in _iter_values(all_terms))

    any_terms_list = [_normalize_term(term) for term in _iter_values(any_terms)]
    if any_terms_list:
        clauses.append(
            any_terms_list[0] if len(any_terms_list) == 1 else f"({' OR '.join(any_terms_list)})"
        )

    clauses.extend(quote_phrase(value) for value in _iter_values(exact_phrases))
    clauses.extend(f"-{_normalize_term(value)}" for value in _iter_values(exclude_terms))
    clauses.extend(normalize_hashtag(value) for value in _iter_values(hashtags))
    clauses.extend(f"from:{normalize_username(value)}" for value in _iter_values(from_users))
    clauses.extend(f"to:{normalize_username(value)}" for value in _iter_values(to_users))
    clauses.extend(f"@{normalize_username(value)}" for value in _iter_values(mentions_users))

    if lang is not None:
        cleaned_lang = lang.strip()
        if cleaned_lang:
            clauses.append(f"lang:{cleaned_lang}")
    if has_links is True:
        clauses.append("has:links")
    if has_links is False:
        clauses.append("-has:links")
    if is_reply is True:
        clauses.append("is:reply")
    if is_reply is False:
        clauses.append("-is:reply")
    if is_quote is True:
        clauses.append("is:quote")
    if is_quote is False:
        clauses.append("-is:quote")
    if is_retweet is True:
        clauses.append("is:retweet")
    if is_retweet is False:
        clauses.append("-is:retweet")

    clauses.extend(value.strip() for value in _iter_values(raw_clauses))
    query = " ".join(part for part in clauses if part)
    if not query:
        raise TwitterConfigurationException("search query cannot be empty")
    return query
