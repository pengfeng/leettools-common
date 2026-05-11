import threading
from abc import ABCMeta
from typing import Any


class FileBasedSingletonMeta(ABCMeta):
    """
    Metaclass that creates singleton instances based on file path.
    Each unique file path gets its own singleton instance.
    """

    _instances: dict[str, Any] = {}
    _lock: threading.Lock = threading.Lock()

    def __call__(cls, *args, **kwargs):
        from pathlib import Path

        # Extract db_name parameter to determine the singleton key
        settings: Any | None = kwargs.get("settings")
        if settings is None:
            settings = args[0]
            if not hasattr(settings, "DUCKDB_PATH"):
                raise Exception("The first args must be a SystemSettings")
            if len(args) > 2:
                raise Exception("Too many args, only allow settings and db_name")
            if len(args) == 1:
                db_name = getattr(settings, "DB_CORE", "core")
            else:
                db_name = args[1]
        else:
            if not hasattr(settings, "DUCKDB_PATH"):
                raise Exception("The settings kwarg must expose DUCKDB_PATH")
            db_name = kwargs.get("db_name")
            if db_name is None:
                # using the default value from settings
                db_name = getattr(settings, "DB_CORE", "core")

        # Generate the db file path using the same logic as DuckDBClient._get_db_file
        if bool(getattr(settings, "is_test", False)):
            file_name = f"duckdb_{db_name}_test.db"
        else:
            file_name = f"duckdb_{db_name}.db"

        db_file_path = Path(settings.DUCKDB_PATH) / file_name

        # Normalize the path to ensure consistent keys
        db_file_path_str = str(db_file_path.resolve())

        # Create singleton key based on class and db_file
        singleton_key = f"{cls.__name__}:{db_file_path_str}"

        with cls._lock:
            if singleton_key not in cls._instances:
                instance = super().__call__(*args, **kwargs)
                cls._instances[singleton_key] = instance
            return cls._instances[singleton_key]
