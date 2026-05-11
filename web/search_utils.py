"""Generic search-parameter validation for web retrievers.

This is the no-llmeds-deps half of the search_utils split. The leettools-side
``leettools.common.web.search_utils`` reads flow_options + SystemSettings and then
delegates here.
"""

from leettools.common.logging.event_logger import EventLogger


def validate_search_paras(
    *,
    days_limit: int,
    max_results: int,
    max_results_cap: int,
    default_max_results: int = 10,
    display_logger: EventLogger,
) -> tuple[int, int]:
    """Clamp and sanity-check ``days_limit`` / ``max_results``.

    Args:
        days_limit: Days-back filter the caller wants; negative values are
            normalized to 0 (no limit).
        max_results: Number of results the caller wants. ``0`` or negative
            falls back to ``default_max_results``.
        max_results_cap: Hard upper bound enforced by system settings.
        default_max_results: Used when the caller does not specify a value.
        display_logger: Used to surface clamping decisions back to the user.

    Returns:
        ``(days_limit, max_results)`` after clamping.
    """
    if days_limit is None or days_limit < 0:
        days_limit = 0

    if max_results is None or max_results <= 0:
        max_results = default_max_results

    if max_results > max_results_cap:
        display_logger.info(
            f"Requested max_results {max_results} exceeds cap {max_results_cap}; "
            f"clamping to {max_results_cap}."
        )
        max_results = max_results_cap

    return days_limit, max_results
