"""Shared database contracts and schema helpers.

This package exposes the storage-agnostic building blocks that other repos can
share directly. Backend-specific implementations live in subpackages such as
`duckdb` and `mongo`.
"""

from .db_lock import DBLock, get_db_lock
from .filter import BaseCondition, Filter
from .table_schema import AbstractTableSchema, pydantic_to_db_schema

__all__ = [
    "AbstractTableSchema",
    "BaseCondition",
    "DBLock",
    "Filter",
    "get_db_lock",
    "pydantic_to_db_schema",
]
