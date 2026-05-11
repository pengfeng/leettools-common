"""Configuration for generic web retrievers.

This module defines a plain dataclass that captures the runtime parameters a
retriever needs (API keys, base URLs, behavior flags) without binding to any
llmeds-specific concept (Context, Org, KB, User, flow options). The
leettools-side adapters at ``leettools.common.web.retrievers`` build a
:class:`RetrieverConfig` from those higher-level objects and pass it into the
common retrievers.

Search-time parameters (days_limit, max_results, target_site, ...) are passed
to ``retrieve_search_result`` via a generic ``search_params: dict[str, Any]``.
The keys defined below have the same string values as the corresponding
``leettools.core.consts.flow_option.FLOW_OPTION_*`` constants so callers can
pass flow_options dictionaries through unchanged.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

# Search-parameter dictionary keys (values match flow_option.FLOW_OPTION_*
# strings so that flow_option-shaped dicts can be passed through unchanged).
PARAM_DAYS_LIMIT = "days_limit"
PARAM_SEARCH_LANGUAGE = "search_language"
PARAM_SEARCH_MAX_RESULTS = "search_max_results"
PARAM_SEARCH_ITERATION = "search_iteration"
PARAM_TARGET_SITE = "target_site"
PARAM_IMAGE_SEARCH = "image_search"
PARAM_EXCLUDED_SITES = "excluded_sites"


@dataclass
class RetrieverConfig:
    """Runtime configuration for a web retriever.

    Attributes:
        retriever_type: The retriever implementation to instantiate. Either a
            short name (resolved as ``leettools.common.web.retrievers.<name>.<name>``)
            or a fully-qualified module path containing a single
            ``AbstractRetriever`` subclass.
        api_key: Primary API credential (Google API key, Tavily key, Firecrawl
            key, etc.). May be ``None`` for retrievers that do not require one.
        secondary_key: Secondary credential — used by Google for the custom
            search engine ``cx`` value.
        api_url: Service base URL. Used by Google (custom search endpoint),
            Searx (instance URL), Firecrawl (proxy/self-host URL), etc.
        bing_search_api_key: Dedicated Bing subscription key. Kept separate to
            avoid colliding with ``api_key`` when callers reuse a config.
        do_real_web_search: When ``False``, retrievers should return a small
            stub result instead of issuing real HTTP traffic. Used in tests
            and offline modes.
        search_max_results_cap: Upper bound for search-result counts coming
            from the user; matches ``SystemSettings.SEARCH_MAX_RESULTS_FROM_RETRIEVER``.
        save_result_callback: Optional hook invoked by retrievers that produce
            raw API payloads worth persisting (e.g. Google). Called as
            ``callback(href, raw_result_dict)``.
        extra: Free-form per-retriever escape hatch.
    """

    retriever_type: str
    api_key: str | None = None
    secondary_key: str | None = None
    api_url: str | None = None
    bing_search_api_key: str | None = None
    do_real_web_search: bool = True
    search_max_results_cap: int = 20
    save_result_callback: Callable[[str, dict[str, Any]], None] | None = None
    extra: dict[str, Any] = field(default_factory=dict)
