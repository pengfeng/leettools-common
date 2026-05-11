import os
from pathlib import Path
from threading import Lock
from typing import Any, ClassVar

import duckdb

from leettools.common import exceptions
from leettools.common.db.duckdb.file_based_singleton_meta import FileBasedSingletonMeta
from leettools.common.logging import logger
from leettools.common.settings import CommonSettings


class DuckDBClient(metaclass=FileBasedSingletonMeta):
    """Process-local DuckDB client with schema normalization and table caching.

    Interface conventions:
    - Schema-management methods accept `db_schema_name` and `table_name`
      separately and normalize them before issuing DDL.
    - Row-oriented CRUD methods accept a table reference exactly as DuckDB
      should see it, which is typically the fully qualified name returned by
      :meth:`create_table_if_not_exists`.
    """

    # mapping from defined data schema to existing stored type if different
    # see [Readme.md](./Readme.md) for more details
    TYPE_MAP: ClassVar[dict[str, str]] = {
        "TEXT": "VARCHAR",
        "INT": "INTEGER",
        "CHAR": "VARCHAR",
        "CHARACTER": "VARCHAR",
        "STRING": "VARCHAR",
        "TINYINT": "INTEGER",
        "SMALLINT": "INTEGER",
        "INT2": "INTEGER",
        "INT4": "INTEGER",
        "BIGINT": "BIGINT",
        "UINT64": "UBIGINT",
        "INT8": "BIGINT",
        "FLOAT": "REAL",
        "REAL": "REAL",
        "DOUBLE": "DOUBLE",
        "DOUBLE PRECISION": "DOUBLE",
        "DECIMAL": "DECIMAL",
        "NUMERIC": "DECIMAL",
        "DATETIME": "TIMESTAMP",
    }

    @staticmethod
    def normalize_table_name(table_name: str) -> str:
        new_table_name = table_name.lower().replace("-", "_")
        if new_table_name[0].isdigit():
            new_table_name = "t__" + new_table_name
        return new_table_name

    @staticmethod
    def normalize_db_schema_name(db_schema_name: str) -> str:
        return db_schema_name.lower().replace("-", "_")

    def _get_db_file(self, db_name: str) -> Path:
        if self.settings.is_test:
            file_name = f"duckdb_{db_name}_test.db"
        else:
            file_name = f"duckdb_{db_name}.db"

        path = Path(self.settings.DUCKDB_PATH) / file_name
        logger().debug(f"Using DuckDB for {db_name}: {path}")
        return path

    def _prepare_db_file(self, db_name: str) -> None:
        """Ensure DuckDB parent directory and db file are writable before connecting."""
        probe_path = self.db_path.parent / f".write-probe.{os.getpid()}"
        try:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            probe_path.write_text("", encoding="utf-8")
            probe_path.unlink()
        except Exception as e:
            try:
                probe_path.unlink(missing_ok=True)
            except OSError:
                pass
            self.logger.error(f"Error preparing DuckDB file for {db_name} at {self.db_path}: {e}")
            raise exceptions.UnexpectedOperationFailureException(
                operation_desc=f"Error preparing DuckDB file for {db_name} at {self.db_path}",
                error=(
                    f"{e}. Ensure the DuckDB path is writable "
                    "(check LEET_HOME/EDS_DATA_ROOT/EDS_DUCKDB_PATH mount permissions)."
                ),
            ) from e

    def _resolve_existing_db_path_for_test(self, db_name: str) -> Path:
        """Prefer an existing non-test DB when tests point at an explicit shared file."""
        if not self.settings.is_test or self.db_path.exists():
            return self.db_path

        fallback_path = Path(self.settings.DUCKDB_PATH) / f"duckdb_{db_name}.db"
        if fallback_path.exists():
            logger().debug(f"Using existing non-test DuckDB file for test context: {fallback_path}")
            return fallback_path
        return self.db_path

    def _bootstrap_db_file_from_temp(self) -> None:
        """Create a valid DuckDB file via a temp path, then move it into place."""
        bootstrap_path = self.db_path.parent / f".duckdb_bootstrap_{self.db_path.name}"

        # Best-effort cleanup of stale bootstrap artifact.
        if bootstrap_path.exists():
            bootstrap_path.unlink()

        bootstrap_conn = duckdb.connect(str(bootstrap_path), read_only=False)
        bootstrap_conn.close()
        bootstrap_path.replace(self.db_path)

    def _execute(
        self,
        cursor: duckdb.DuckDBPyConnection,
        query: str,
        parameters: object | None = None,
        description: str = "",
        log_level: str = "debug",
        noop_lvl: int = 1,
        expecting_error: bool = False,
        use_transaction: bool = False,
    ) -> duckdb.DuckDBPyConnection:
        log_message = f"Executing SQL [{description}] {query} \nparameters: {parameters}"
        if log_level == "noop":
            self.logger.noop(message=log_message, noop_lvl=noop_lvl)
        else:
            self.logger.log_to_level(log_level, log_message)

        if use_transaction:
            self.conn.execute("BEGIN TRANSACTION")
            self.logger.debug("Transaction begun")
        try:
            if parameters is not None:
                rtn_cursor = cursor.execute(query, parameters)
            else:
                rtn_cursor = cursor.execute(query)
            if use_transaction:
                self.conn.execute("COMMIT")
                self.logger.debug("Transaction committed")
            return rtn_cursor
        except Exception as e:
            if expecting_error:
                log_message = f"Executing SQL with expected error: {e}"
                if log_level == "noop":
                    self.logger.noop(message=log_message, noop_lvl=noop_lvl)
                else:
                    self.logger.log_to_level(log_level, log_message)
            else:
                log_message = f"Error executing SQL [{description}] {query}: {e}"
                self.logger.error(log_message)
            if use_transaction:
                self.logger.info("Rolling back transaction due to error")
                self.conn.execute("ROLLBACK")
            raise e

    def __init__(self, settings: CommonSettings, db_name: str | None = None):
        if not hasattr(self, "initialized"):  # This ensures __init__ is only called once
            self.initialized = True
            self.settings = settings
            self.logger = logger()
            self.created_tables: dict[str, str] = {}
            self._lock = Lock()
            self.table_locks = {}

            # Use provided db_file or default from settings
            if db_name is None:
                self.logger.info(
                    f"No db_name provided, using default from settings: {self.settings.DB_CORE}"
                )
                db_name = settings.DB_CORE
            self.db_path = self._get_db_file(db_name)
            self.db_path = self._resolve_existing_db_path_for_test(db_name)

            self._prepare_db_file(db_name)

            self.logger.info(f"Connecting to DuckDB {db_name} at {self.db_path}")

            try:
                self.conn = duckdb.connect(str(self.db_path), read_only=False)
            except Exception as e:
                # On some mounted filesystems, opening a not-yet-existing db file
                # can intermittently raise ENOENT even when the parent exists.
                # Retry once after re-ensuring the parent directory, and if still
                # missing, bootstrap a valid DB file via temp+move.
                if "No such file or directory" in str(e):
                    self.db_path.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        self.conn = duckdb.connect(str(self.db_path), read_only=False)
                        return
                    except Exception as retry_error:
                        if (
                            "No such file or directory" in str(retry_error)
                            and not self.db_path.exists()
                        ):
                            try:
                                self._bootstrap_db_file_from_temp()
                                self.conn = duckdb.connect(str(self.db_path), read_only=False)
                                return
                            except Exception as bootstrap_error:
                                e = bootstrap_error
                        else:
                            e = retry_error

                self.logger.error(f"Error connecting to DuckDB {db_name} at {self.db_path}: {e}")
                raise exceptions.UnexpectedOperationFailureException(
                    operation_desc=f"Error connecting to DuckDB {db_name} at {self.db_path}",
                    error=str(e),
                ) from e

    def _get_table_lock(self, internal_table_name: str) -> Lock:
        """Retrieve or create a lock for the specified table, ensuring thread safety."""
        with self._lock:
            if internal_table_name not in self.table_locks:
                self.table_locks[internal_table_name] = Lock()
            return self.table_locks[internal_table_name]

    @classmethod
    def _get_table_lock_key(cls, table_name: str) -> str:
        """Normalize lock keys so CRUD and DDL share the same table-level lock."""
        base_table_name = table_name.rsplit(".", 1)[-1].strip('"')
        return cls.normalize_table_name(base_table_name)

    def batch_insert_into_table(
        self, table_name: str, column_list: list[str], values: list[list[Any]]
    ) -> None:
        """
        Insert multiple rows into a table.

        Args:
        - table_name: The table name.
        - column_list: The list of column names.
        - values: The list of values as dictionaries to insert.

        Returns:
        - None
        """
        if not values:
            return

        if not column_list:
            raise exceptions.UnexpectedCaseException(
                "column_list cannot be empty when inserting values"
            )

        internal_table_name = self.normalize_table_name(table_name)

        with self.conn.cursor() as cursor:
            # Create a string of placeholders for each row
            placeholders = ",".join(["(" + ",".join(["?"] * len(column_list)) + ")"] * len(values))
            # Flatten the list of values for the executemany function
            flattened_values: list[Any] = []
            for sublist in values:
                for item in sublist:
                    flattened_values.append(item)
            insert_sql = f"""
                INSERT INTO {internal_table_name} ({",".join(column_list)})
                VALUES {placeholders}
            """
            with self._get_table_lock(internal_table_name):
                self._execute(
                    cursor,
                    insert_sql,
                    flattened_values,
                    "batch insert into table",
                    "debug",
                )

    def get_table_from_cache(
        self,
        db_schema_name: str,
        table_name: str,
    ) -> str | None:
        internal_db_schema_name = self.normalize_db_schema_name(db_schema_name)
        internal_table_name = self.normalize_table_name(table_name)

        table_key = f"{internal_db_schema_name}.{internal_table_name}"
        with self._get_table_lock(self._get_table_lock_key(internal_table_name)):
            table_name_in_db = self.created_tables.get(table_key)
            if table_name_in_db is not None:
                return table_name_in_db
            return None

    def show_table_create(self, table_name: str) -> str:
        """
        Return the ouput of "SHOW CREATE TABLE".

        Args:
            table_name: the table name

        Returns:
            the output of the "SHOW CREATE TABLE".
        """
        internal_table_name = self.normalize_table_name(table_name)

        with self.conn.cursor() as cursor:
            # table_name should be the actual name as stored in DuckDB,
            # including db_schema_name and any necessary quoting (e.g., "my-table" or db_schema_name."my-table").
            sql_query = f"DESCRIBE {internal_table_name}"

            # If the table does not exist, DuckDB's cursor.execute() will raise a CatalogException.
            # This exception is allowed to propagate.
            result_rows = self._execute(
                cursor,
                sql_query,
                None,
                "describe table",
                "noop",
                2,
                expecting_error=True,
            ).fetchall()

            # SHOW CREATE TABLE is expected to return one row with one column ('sql')
            # containing the CREATE TABLE statement.
            if result_rows and len(result_rows) > 0:
                return "\n".join(str(row) for row in result_rows)
            else:
                # This path indicates an unexpected response from DuckDB (e.g., successful execution
                # but no rows returned, or the row format is not as expected).
                raise exceptions.UnexpectedCaseException(
                    f"DESCRIBE {table_name} yielded an unexpected result: {result_rows}"
                )

    def table_exists(self, db_schema_name: str, table_name: str) -> bool:
        internal_db_schema_name = self.normalize_db_schema_name(db_schema_name)
        internal_table_name = self.normalize_table_name(table_name)
        table_key = f"{internal_db_schema_name}.{internal_table_name}"

        # Since multiple threads will be creating tables at the same time,
        # we need to gurantee that only one thread will be creating the table.
        with self._get_table_lock(self._get_table_lock_key(internal_table_name)):
            table_name_in_db = self.created_tables.get(table_key)
            if table_name_in_db is not None:
                return True

            with self.conn.cursor() as cursor:
                # Check if table exists
                query = f"""
                        SELECT name, type
                        FROM pragma_table_info('{internal_db_schema_name}.{internal_table_name}')
                        """
                try:
                    existing_db_schema = self._execute(
                        cursor,
                        query,
                        None,
                        "check table exists",
                        "noop",
                        2,
                        expecting_error=True,
                    ).fetchall()
                except Exception:
                    existing_db_schema = None

                if existing_db_schema is None or len(existing_db_schema) == 0:
                    return False
                else:
                    return True

    def create_table_if_not_exists(
        self,
        db_schema_name: str,
        table_name: str,
        columns: dict[str, str],
        create_sequence_sql: str | None = None,
    ) -> str:
        """
        Create a table if it does not exist.

        Args:
        - db_schema_name: The db schema name.
        - table_name: The table name.
        - columns: The columns of the table as a name-type dictionary.
        - create_sequence_sql: The SQL to create a sequence after the table is created.

        Returns:
        - The actually created table name. We perform some normalization on the table name.
        """
        err_msgs = []
        if db_schema_name is None:
            err_msgs.append("db_schema_name cannot be None")
        if table_name is None:
            err_msgs.append("table_name cannot be None")
        if err_msgs:
            raise exceptions.ParametersValidationException(err_msgs)

        internal_db_schema_name = self.normalize_db_schema_name(db_schema_name)
        internal_table_name = self.normalize_table_name(table_name)
        table_key = f"{internal_db_schema_name}.{internal_table_name}"

        # Since multiple threads will be creating tables at the same time,
        # we need to gurantee that only one thread will be creating the table.
        with self._get_table_lock(self._get_table_lock_key(internal_table_name)):
            table_name_in_db = self.created_tables.get(table_key)
            if table_name_in_db is not None:
                return table_name_in_db

            with self.conn.cursor() as cursor:
                # Check if table exists
                query = f"""
                        SELECT name, type
                        FROM pragma_table_info('{internal_db_schema_name}.{internal_table_name}')
                        """
                try:
                    existing_table_schema = self._execute(
                        cursor,
                        query,
                        None,
                        "get existing tableschema",
                        "noop",
                        2,
                        expecting_error=True,
                    ).fetchall()
                except Exception:
                    existing_table_schema = None

                if existing_table_schema is None or len(existing_table_schema) == 0:
                    # Create new table if it doesn't exist
                    if create_sequence_sql is not None:
                        self._execute(
                            cursor,
                            create_sequence_sql,
                            None,
                            "create sequence",
                            "debug",
                        )

                    # Create DB schema first
                    create_db_schema_sql = f"CREATE SCHEMA IF NOT EXISTS {internal_db_schema_name}"
                    self._execute(
                        cursor,
                        create_db_schema_sql,
                        None,
                        "create db schema",
                        "noop",
                        2,
                    )

                    # Then create table
                    create_table_sql = self._get_create_table_sql(
                        internal_db_schema_name, internal_table_name, columns
                    )
                    self._execute(cursor, create_table_sql, None, "create table", "noop", 2)

                    # Create indexes after table creation
                    for name, definition in columns.items():
                        if name.startswith("INDEX_"):
                            # Replace table name only when it appears after "ON " (table reference in index)
                            index_sql = definition.replace(
                                f" ON {internal_table_name}(",
                                f" ON {internal_db_schema_name}.{internal_table_name}(",
                            )
                            self._execute(cursor, index_sql, None, "create index", "noop", 2)
                else:
                    self.logger.debug(
                        f"Table {internal_db_schema_name}.{internal_table_name} already exists. "
                        f"Checking the table schema of the table",
                    )
                    self.logger.debug(f"Existing table schema: {existing_table_schema}")
                    existing_columns = {col[0]: col[1] for col in existing_table_schema}

                    # Check for column type mismatches
                    for col_name, col_type in columns.items():
                        self.logger.noop(
                            f"Checking column {col_name} with type {col_type}",
                            noop_lvl=3,
                        )
                        # Skip adding PRIMARY KEY and INDEX entries as columns - we'll handle them separately
                        if col_name == "PRIMARY KEY" or col_name.startswith("INDEX_"):
                            continue

                        if col_name in existing_columns:
                            # Extract base type by taking the first word, ignoring constraints
                            existing_base_type = existing_columns[col_name].upper().split()[0]
                            new_base_type = col_type.upper().split()[0]

                            if existing_base_type != new_base_type:
                                if self.TYPE_MAP.get(new_base_type) == existing_base_type:
                                    continue

                                if existing_base_type == "BIGINT" and new_base_type == "INTEGER":
                                    # Allow widening from INTEGER to BIGINT
                                    # TOREMOVE
                                    continue

                                raise exceptions.UnexpectedCaseException(
                                    f"Column base type mismatch for {col_name} in {table_key}: "
                                    f"existing {existing_base_type} vs new {new_base_type}. "
                                    f"Please check the TYPE_MAP to see if the types are correctly mapped."
                                )
                        else:
                            # Add new column
                            alter_sql = f"""
                            ALTER TABLE {internal_db_schema_name}.{internal_table_name}
                            ADD COLUMN {col_name} {col_type}
                            """
                            self._execute(cursor, alter_sql, None, "add column", "info")

                    # Handle PRIMARY KEY constraint separately after all columns are added
                    if "PRIMARY KEY" in columns:
                        # pk_constraint = columns["PRIMARY KEY"]
                        # TODO: do a show table create and check if primary key changed
                        # but duckdb does not support changing primary key and
                        # does not enforce primary key constraint so we will just
                        # ignore it for now.
                        pass

                self.created_tables[table_key] = f"{internal_db_schema_name}.{internal_table_name}"
                return self.created_tables[table_key]

    def delete_from_table(
        self,
        table_name: str,
        where_clause: str | None = None,
        value_list: list[Any] | None = None,
    ) -> None:
        """Delete rows from a table.

        Args:
            table_name: DuckDB-visible table reference, usually schema-qualified.
            where_clause: Optional SQL suffix beginning with `WHERE`.
            value_list: Parameter values for `where_clause`.
        """
        internal_table_name = self.normalize_table_name(table_name)
        with self.conn.cursor() as cursor:
            delete_sql = f"DELETE FROM {internal_table_name}"
            if where_clause is not None:
                delete_sql += f" {where_clause}"
            with self._get_table_lock(self._get_table_lock_key(table_name)):
                self._execute(cursor, delete_sql, value_list, "delete from table", "noop", 2)

    def _get_create_table_sql(
        self,
        internal_db_schema_name: str,
        internal_table_name: str,
        columns: dict[str, str],
    ) -> str:
        """
        Generate SQL to create a table with the specified columns.

        Args:
            internal_db_schema_name: The db schema name
            internal_table_name: The table name
            columns: Dictionary mapping column names to their types

        Returns:
            str: SQL statement for creating the table
        """
        # Extract primary key constraint if it exists, and filter out index definitions
        pk_constraint = None
        column_defs = []

        for name, type_ in columns.items():
            if name == "PRIMARY KEY":
                pk_constraint = type_
            elif name.startswith("INDEX_"):
                # Skip index definitions - they should be created separately
                continue
            else:
                column_defs.append(f"{name} {type_}")

        # Add primary key constraint to the table definition if it exists
        if pk_constraint:
            column_defs.append(f"PRIMARY KEY {pk_constraint}")

        return f"CREATE TABLE IF NOT EXISTS {internal_db_schema_name}.{internal_table_name} ({','.join(column_defs)})"

    def execute_sql_direct(self, sql: str, value_list: list[Any] | None = None) -> None:
        """Execute arbitrary SQL without transforming the statement."""
        with self.conn.cursor() as cursor:
            self._execute(cursor, sql, value_list, "execute sql", "debug")

    def execute_and_fetch_all(
        self, sql: str, value_list: list[Any] | None = None
    ) -> list[dict[str, Any]]:
        """
        Execute a SQL statement and fetch all the results.

        Args:
        - sql: The SQL statement to execute.
        - value_list: The list of values to substitute in the SQL statement.

        Returns:
        - The list of records.
        """
        with self.conn.cursor() as cursor:
            results = self._execute(
                cursor, sql, value_list, "execute and fetch all", "debug"
            ).fetchall()
            if cursor.description:
                column_names = [desc[0] for desc in cursor.description]
                value = [dict(zip(column_names, row)) for row in results]
                return value
            raise exceptions.UnexpectedCaseException(
                "Cannot get column names since cursor.description is None."
            )

    def fetch_all_from_table(
        self,
        table_name: str,
        column_list: list[str] | None = None,
        value_list: list[Any] | None = None,
        where_clause: str | None = None,
        distinct_on_fields: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        """
        Fetch all the records from a table.

        Args:
        - table_name: The name of the table.
        - column_list: The list of column names.
        - value_list: The list of values to filter the records.
        - where_clause: The where clause to filter the records, usually we put order by and limit here.
        - distinct_on_fields: The list of fields to distinct on.

        Returns:
        - The list of records.
        """
        if column_list is None:
            column_str = "*"
        else:
            column_str = ",".join(column_list)

        if where_clause is None:
            where_clause = ""

        if distinct_on_fields is not None and len(distinct_on_fields) > 0:
            distinct_on_clause = f"DISTINCT ON ({', '.join(distinct_on_fields)})"
        else:
            distinct_on_clause = ""

        with self.conn.cursor() as cursor:
            select_sql = f"""
                SELECT {distinct_on_clause} {column_str} FROM {table_name}
                {where_clause}
                """

            with self._get_table_lock(self._get_table_lock_key(table_name)):
                results = self._execute(
                    cursor,
                    select_sql,
                    value_list,
                    "fetch all from table",
                    "noop",
                    3,
                ).fetchall()

            if cursor.description:
                column_names = [desc[0] for desc in cursor.description]
                value = [dict(zip(column_names, row)) for row in results]
                return value
            raise exceptions.UnexpectedCaseException(
                "Cannot get column names because cursor.description is None."
            )

    def fetch_one_from_table(
        self,
        table_name: str,
        column_list: list[str] | None = None,
        value_list: list[Any] | None = None,
        where_clause: str | None = None,
        distinct_on_fields: list[str] | None = None,
    ) -> dict[str, Any] | None:
        """
        Fetch one record from a table.

        Args:
        - table_name: The name of the table.
        - column_list: The list of column names.
        - value_list: The list of values to filter the records.
        - where_clause: The where clause to filter the records, usually we put order by and limit here.
        - distinct_on_fields: The list of fields to distinct on.

        Returns:
        - The record.
        """

        if column_list is None:
            column_str = "*"
        else:
            column_str = ",".join(column_list)

        if where_clause is None:
            where_clause = ""

        if distinct_on_fields is not None and len(distinct_on_fields) > 0:
            distinct_on_clause = f"DISTINCT ON ({', '.join(distinct_on_fields)})"
        else:
            distinct_on_clause = ""

        with self.conn.cursor() as cursor:
            select_sql = f"""
                SELECT {distinct_on_clause} {column_str} FROM {table_name}
                {where_clause}
                """

            with self._get_table_lock(self._get_table_lock_key(table_name)):
                result = self._execute(
                    cursor,
                    select_sql,
                    value_list,
                    "fetch one from table",
                    "noop",
                    3,
                ).fetchone()

            if cursor.description:
                column_names = [desc[0] for desc in cursor.description]
                value = dict(zip(column_names, result)) if result else None
                return value
            raise exceptions.UnexpectedCaseException(
                "Cannot get column names because cursor.description is None."
            )

    def fetch_sequence_current_value(self, sequence_name: str) -> int:
        """
        Fetch the current value of a sequence.

        Args:
        - sequence_name: The name of the sequence.

        Returns:
        - The current value of the sequence.
        """
        with self.conn.cursor() as cursor:
            query = f"SELECT currval('{sequence_name}') as currval"
            results = self._execute(
                cursor=cursor,
                query=query,
                parameters=None,
                description="fetch sequence current value",
                log_level="noop",
                noop_lvl=3,
            ).fetchone()
            if results:
                return results[0]
            raise exceptions.UnexpectedCaseException(
                f"fetchone returned empty results for query: {query}"
            )

    def insert_into_table(
        self, table_name: str, column_list: list[str], value_list: list[Any]
    ) -> None:
        """
        Insert a single row into a table.

        Args:
        - table_name: The table name.
        - column_list: The list of column names.
        - value_list: The list of values to insert.

        Returns:
        - None
        """
        with self.conn.cursor() as cursor:
            query = f"""
                INSERT INTO {table_name} ({",".join(column_list)})
                VALUES ({",".join(["?"] * len(column_list))})
                """
            with self._get_table_lock(self._get_table_lock_key(table_name)):
                self._execute(
                    cursor=cursor,
                    query=query,
                    parameters=value_list,
                    description="insert into table",
                    log_level="noop",
                    noop_lvl=2,
                )

    def update_table(
        self,
        table_name: str,
        column_list: list[str],
        value_list: list[Any],
        where_clause: str | None = None,
    ) -> None:
        """
        Update a table with the given column names and values.

        Args:
        - table_name: The name of the table.
        - column_list: The list of column names to update.
        - value_list: The list of values to update the columns.
        - where_clause: The where clause to filter the records to update.

        Returns:
        - None
        """
        with self.conn.cursor() as cursor:
            set_clause = ",".join([f"{k} = ?" for k in column_list])
            update_sql = f"UPDATE {table_name} SET {set_clause} "
            if where_clause is not None:
                update_sql += f"{where_clause}"
            with self._get_table_lock(self._get_table_lock_key(table_name)):
                self._execute(cursor, update_sql, value_list, "update table", "noop", 2)

    def rename_table(self, db_schema_name: str, old_table_name: str, new_table_name: str) -> None:
        """Rename a table within the specified db schema.

        Args:
            db_schema_name: The db schema where the table resides.
            old_table_name: The current table name.
            new_table_name: The desired new table name.

        Returns:
            None

        Raises:
            EntityNotFoundException: If the old table does not exist.
        """
        internal_db_schema_name = self.normalize_db_schema_name(db_schema_name)
        internal_old_table_name = self.normalize_table_name(old_table_name)
        internal_new_table_name = self.normalize_table_name(new_table_name)

        if not self.table_exists(internal_db_schema_name, internal_old_table_name):
            raise exceptions.EntityNotFoundException(
                entity_name=f"{internal_db_schema_name}.{internal_old_table_name}",
                entity_type="duckdb table",
            )

        # Use lock on the old table name to serialize rename
        with self._get_table_lock(self._get_table_lock_key(internal_old_table_name)):
            with self.conn.cursor() as cursor:
                sql = (
                    f"ALTER TABLE {internal_db_schema_name}.{internal_old_table_name} "
                    f"RENAME TO {internal_new_table_name}"
                )
                self._execute(cursor, sql, None, "rename table", "info")

        # Update internal cache mapping
        old_key = f"{internal_db_schema_name}.{internal_old_table_name}"
        new_key = f"{internal_db_schema_name}.{internal_new_table_name}"
        with self._lock:
            if old_key in self.created_tables:
                del self.created_tables[old_key]
            self.created_tables[new_key] = new_key
