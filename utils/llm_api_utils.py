import os
import re
import traceback
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI, OpenAI

from leettools.common import exceptions
from leettools.common.logging import EventLogger, logger

_DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"


def _ensure_protocol(url: str) -> str:
    """Ensure a base URL has an http:// or https:// protocol prefix."""
    normalized = url.strip()
    if not normalized:
        return normalized
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", normalized):
        return normalized
    return f"https://{normalized}"


def _resolve_base_url(base_url: str | None) -> str:
    """Resolve base_url from arg/env and normalize empty values."""
    raw_value = base_url
    if raw_value is None:
        raw_value = os.environ.get("EDS_LLM_BASE_URL")
    normalized = str(raw_value).strip() if raw_value is not None else ""
    if not normalized:
        return _DEFAULT_OPENAI_BASE_URL
    return _ensure_protocol(normalized)


def create_async_api_client(
    api_key: str | None = None,
    base_url: str | None = None,
    display_logger: EventLogger = logger(),
    *args: Any,
    **kwargs: Any,
) -> AsyncOpenAI:
    """Create an async OpenAI client.

    Args:
        api_key: The API key to use, default to EDS_LLM_API_KEY environment variable
        base_url: The base URL to use, default to EDS_LLM_BASE_URL environment variable, if not set, use OpenAI's default base URL
        display_logger: The event logger for the client creation.
        *args: Additional arguments for the OpenAI client
        **kwargs: Additional keyword arguments for the OpenAI client
    """
    if api_key is None:
        api_key = os.environ.get("EDS_LLM_API_KEY")
        if not api_key:
            raise ValueError("No API key provided and EDS_LLM_API_KEY environment variable not set")

    base_url = _resolve_base_url(base_url)

    trace = traceback.format_stack()
    display_logger.debug(
        f"Creating OpenAI-compatible async client with base_url: {base_url} "
        f"and api_key: {api_key[:5]}******{api_key[-5:]}"
    )
    # related_files = extract_leettools_files_from_stacktrace(trace)
    # display_logger.debug(f"Calling Trace: {related_files}")
    display_logger.noop(f"Calling Trace: {trace}", noop_lvl=3)

    return AsyncOpenAI(
        api_key=api_key,
        base_url=base_url,
        *args,
        **kwargs,
    )


def create_api_client(
    api_key: str | None = None,
    base_url: str | None = None,
    display_logger: EventLogger = logger(),
    *args: Any,
    **kwargs: Any,
) -> OpenAI:
    """Create an async OpenAI client.

    Args:
        api_key: The API key to use, default to EDS_LLM_API_KEY environment variable
        base_url: The base URL to use, default to EDS_LLM_BASE_URL environment variable, if not set, use OpenAI's default base URL
        display_logger: The event logger for the client creation.
        *args: Additional arguments for the OpenAI client
        **kwargs: Additional keyword arguments for the OpenAI client
    """
    if api_key is None:
        api_key = os.environ.get("EDS_LLM_API_KEY")
        if not api_key:
            raise ValueError("No API key provided and EDS_LLM_API_KEY environment variable not set")

    base_url = _resolve_base_url(base_url)

    trace = traceback.format_stack()
    display_logger.debug(
        f"Creating OpenAI-compatible sync client with base_url: {base_url} "
        f"and api_key: {api_key[:5]}******{api_key[-5:]}"
    )
    display_logger.noop(f"Calling Trace: {trace}", noop_lvl=3)
    return OpenAI(base_url=base_url, api_key=api_key)


def extract_repo_python_files_from_stacktrace(
    trace: list[str],
    package_roots: tuple[str, ...] = ("src/leettools", "/tests/"),
) -> list[str]:
    """
    Extract Python file paths under repo-owned package roots from a stacktrace.

    Args:
        trace: List of stack trace lines
        package_roots: Path fragments that identify repo-owned files.

    Returns:
        List of matching Python file paths from the trace.
    """
    repo_files: list[str] = []

    for line in trace:
        # Look for file paths in the format: File "/path/to/file.py"
        match = re.search(r'File "([^"]+\.py)"', line)
        if match:
            file_path = match.group(1)
            if any(root in file_path for root in package_roots):
                repo_files.append(file_path)

    return repo_files


def extract_leettools_files_from_stacktrace(trace: list[str]) -> list[str]:
    """Backward-compatible alias for historical call sites."""
    return extract_repo_python_files_from_stacktrace(trace)


SUPPORTED_MIME_TYPES = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def get_mime_type(file_path: Path) -> str:
    """Determine the MIME type of a file based on its extension.

    Args:
        file_path: Path to the file

    Returns:
        str: MIME type of the file

    Raises:
        click.ClickException: If file type is not supported
    """
    file_ext = file_path.suffix.lower()
    if file_ext not in SUPPORTED_MIME_TYPES:
        supported_extensions = ", ".join(SUPPORTED_MIME_TYPES.keys())
        raise exceptions.UnexpectedCaseException(
            f"Unsupported file type: {file_ext}. Supported file types are: {supported_extensions}"
        )
    return SUPPORTED_MIME_TYPES[file_ext]
