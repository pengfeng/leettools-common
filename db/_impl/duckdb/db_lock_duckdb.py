import time
from datetime import timedelta

from leettools.common.db.db_lock import DBLock
from leettools.common.db.duckdb.duckdb_client import DuckDBClient
from leettools.common.logging import logger
from leettools.common.settings import CommonSettings
from leettools.common.utils import time_utils


class DuckDBLock(DBLock):
    def __init__(self, settings: CommonSettings) -> None:
        self.settings = settings
        self.display_logger = logger()

        self._duckdb_client = None

        self.schema_name = settings.DB_CORE
        self.table_name = settings.COLLECTION_LOCKS
        self._ensure_locks_table()

    @property
    def duckdb_client(self) -> DuckDBClient:
        """Lazy initialization of DuckDB client."""
        if self._duckdb_client is None:
            self._duckdb_client = DuckDBClient(self.settings, self.settings.DB_CORE)
        return self._duckdb_client

    def _ensure_locks_table(self) -> None:
        """
        Ensure the locks table exists with proper schema.
        """
        columns = {
            "lock_name": "VARCHAR PRIMARY KEY",
            "expire_at": "TIMESTAMP",
            "created_at": "TIMESTAMP DEFAULT CURRENT_TIMESTAMP",
        }
        self.full_table_name = self.duckdb_client.create_table_if_not_exists(
            self.schema_name, self.table_name, columns
        )

    def acquire(self, lock_name: str, expire_time: int = 10) -> bool:
        """
        Acquires a lock on the given lock name.

        Args:
            lock_name: The name of the lock to acquire.
            expire_time: The time in seconds for the lock to expire.

        Returns:
            True if the lock was acquired, False otherwise.
        """
        expire_at = time_utils.current_datetime() + timedelta(seconds=expire_time)
        current_time = time_utils.current_datetime()

        while True:
            try:
                # Try to insert a new lock or update an expired one atomically
                # First, clean up expired locks
                cleanup_sql = f"""
                DELETE FROM {self.full_table_name}
                WHERE lock_name = ? AND expire_at < ?
                """
                self.duckdb_client.execute_sql_direct(cleanup_sql, [lock_name, current_time])

                # Try to insert the new lock
                insert_sql = f"""
                INSERT INTO {self.full_table_name} (lock_name, expire_at)
                VALUES (?, ?)
                """
                try:
                    self.duckdb_client.execute_sql_direct(insert_sql, [lock_name, expire_at])
                    return True
                except Exception:
                    # Lock already exists and is not expired, continue retrying
                    pass

            except Exception:
                # Handle any unexpected errors by continuing to retry
                pass

            time.sleep(0.1)

    def release(self, lock_name: str) -> None:
        """
        Releases a lock on the given lock name.

        Args:
            lock_name: The name of the lock to release.
        """
        delete_sql = f"DELETE FROM {self.full_table_name} WHERE lock_name = ?"
        self.duckdb_client.execute_sql_direct(delete_sql, [lock_name])
