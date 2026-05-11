"""Utilities for loading dotenv files with optional secret companions."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import dotenv_values


def companion_secret_env_file(env_file: str | Path) -> Path:
    """Return the conventional secret companion path for ``env_file``."""

    path = Path(env_file).expanduser()
    if path.name.endswith(".secret"):
        return path
    return path.with_name(f"{path.name}.secret")


def dotenv_candidate_files(
    env_file: str | Path,
    *,
    include_secret_companion: bool = True,
    explicit_secret_file: str | Path | None = None,
) -> list[Path]:
    """Return dotenv files to consider in load order."""

    base_file = Path(env_file).expanduser()
    candidates = [base_file]

    if explicit_secret_file is not None:
        secret_file = Path(explicit_secret_file).expanduser()
        if secret_file != base_file:
            candidates.append(secret_file)
        return candidates

    if include_secret_companion:
        secret_file = companion_secret_env_file(base_file)
        if secret_file != base_file:
            candidates.append(secret_file)

    return candidates


def merged_dotenv_values(
    env_file: str | Path,
    *,
    include_secret_companion: bool = True,
    explicit_secret_file: str | Path | None = None,
) -> dict[str, str]:
    """Return merged dotenv values with later files overriding earlier ones."""

    merged: dict[str, str] = {}
    for candidate in dotenv_candidate_files(
        env_file,
        include_secret_companion=include_secret_companion,
        explicit_secret_file=explicit_secret_file,
    ):
        if not candidate.exists():
            continue
        for key, value in dotenv_values(candidate).items():
            if key is None or value is None:
                continue
            merged[key] = value
    return merged


def load_dotenv_chain(
    env_file: str | Path,
    *,
    override: bool = False,
    include_secret_companion: bool = True,
    explicit_secret_file: str | Path | None = None,
) -> dict[str, str]:
    """Load dotenv values into ``os.environ``.

    Load order is ``env_file`` first and then its secret companion so the
    secret file can override values from the regular file. When ``override`` is
    false, pre-existing process environment values still win over both files.
    """

    original_env_keys = set() if override else set(os.environ.keys())
    loaded: dict[str, str] = {}

    for candidate in dotenv_candidate_files(
        env_file,
        include_secret_companion=include_secret_companion,
        explicit_secret_file=explicit_secret_file,
    ):
        if not candidate.exists():
            continue

        for key, value in dotenv_values(candidate).items():
            if key is None or value is None:
                continue
            if override or key not in original_env_keys:
                os.environ[key] = value
            loaded[key] = value

    return loaded
