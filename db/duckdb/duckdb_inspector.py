#!/usr/bin/env python3
"""
DuckDB Database Inspector Utility

This utility connects to a DuckDB database file and prints out:
- All schemas in the database
- All tables within each schema
- All fields/columns within each table with their types and constraints

Usage:
    python duckdb_inspector.py <duckdb_file_path>

Example:
    python duckdb_inspector.py /path/to/database.db
"""

import argparse
import sys
from pathlib import Path
from typing import Any

import duckdb

from leettools.common.logging import logger


class DuckDBInspector:
    """Utility class to inspect DuckDB database structure."""

    def __init__(self, db_path: str, include_system_schemas: bool = False):
        """Initialize the inspector with a database path.

        Args:
            db_path: Path to the DuckDB database file
            include_system_schemas: Whether to include system schemas in output
        """
        self.db_path = Path(db_path)
        if not self.db_path.exists():
            raise FileNotFoundError(f"Database file not found: {db_path}")

        self.include_system_schemas = include_system_schemas
        self.conn = None

    def connect(self) -> None:
        """Connect to the DuckDB database."""
        try:
            self.conn = duckdb.connect(str(self.db_path))
            logger().info(f"Connected to DuckDB at {self.db_path}")
        except Exception as e:
            logger().error(f"Failed to connect to DuckDB: {e}")
            raise

    def disconnect(self) -> None:
        """Disconnect from the DuckDB database."""
        if self.conn:
            self.conn.close()
            self.conn = None

    def get_schemas(self) -> list[str]:
        """Get all schema names in the database.

        Returns:
            List of schema names
        """
        query = "SELECT DISTINCT schema_name FROM information_schema.schemata ORDER BY schema_name"
        result = self.conn.execute(query).fetchall()

        if self.include_system_schemas:
            return [row[0] for row in result]

        # Filter out system schemas that are typically empty or not user-relevant
        system_schemas = {"information_schema", "pg_catalog"}
        schemas = [
            row[0]
            for row in result
            if row[0] not in system_schemas or self._has_user_tables(row[0])
        ]
        return schemas

    def _has_user_tables(self, schema_name: str) -> bool:
        """Check if a schema has any user tables.

        Args:
            schema_name: Name of the schema to check

        Returns:
            True if schema has user tables, False otherwise
        """
        query = """
        SELECT COUNT(*)
        FROM information_schema.tables
        WHERE table_schema = ? AND table_type = 'BASE TABLE'
        """
        result = self.conn.execute(query, [schema_name]).fetchone()
        return result[0] > 0 if result else False

    def get_tables_in_schema(self, schema_name: str) -> list[str]:
        """Get all table names in a specific schema.

        Args:
            schema_name: Name of the schema

        Returns:
            List of table names
        """
        query = """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = ?
        ORDER BY table_name
        """
        result = self.conn.execute(query, [schema_name]).fetchall()
        return [row[0] for row in result]

    def get_table_columns(self, schema_name: str, table_name: str) -> list[dict[str, Any]]:
        """Get column information for a specific table.

        Args:
            schema_name: Name of the schema
            table_name: Name of the table

        Returns:
            List of dictionaries containing column information
        """
        query = """
        SELECT
            column_name,
            data_type,
            is_nullable,
            column_default
        FROM information_schema.columns
        WHERE table_schema = ? AND table_name = ?
        ORDER BY ordinal_position
        """
        result = self.conn.execute(query, [schema_name, table_name]).fetchall()

        columns = []
        for row in result:
            columns.append(
                {
                    "name": row[0],
                    "type": row[1],
                    "nullable": row[2] == "YES",
                    "default": row[3],
                }
            )
        return columns

    def get_table_constraints(self, schema_name: str, table_name: str) -> list[dict[str, Any]]:
        """Get constraint information for a specific table.

        Args:
            schema_name: Name of the schema
            table_name: Name of the table

        Returns:
            List of dictionaries containing constraint information
        """
        try:
            query = """
            SELECT
                constraint_name,
                constraint_type
            FROM information_schema.table_constraints
            WHERE table_schema = ? AND table_name = ?
            ORDER BY constraint_name
            """
            result = self.conn.execute(query, [schema_name, table_name]).fetchall()

            constraints = []
            for row in result:
                constraints.append({"name": row[0], "type": row[1]})
            return constraints
        except Exception:
            # Some DuckDB versions might not support this query
            return []

    def get_table_row_count(self, schema_name: str, table_name: str) -> int:
        """Get the number of rows in a table.

        Args:
            schema_name: Name of the schema
            table_name: Name of the table

        Returns:
            Number of rows in the table
        """
        try:
            full_table_name = f'"{schema_name}"."{table_name}"'
            query = f"SELECT COUNT(*) FROM {full_table_name}"
            result = self.conn.execute(query).fetchone()
            return result[0] if result else 0
        except Exception as e:
            logger().warning(f"Could not get row count for {schema_name}.{table_name}: {e}")
            return -1

    def inspect_database(self) -> None:
        """Inspect and print the complete database structure."""
        print("\n🔍 DuckDB Database Inspector")
        print(f"📁 Database: {self.db_path}")
        print(f"📊 File Size: {self.db_path.stat().st_size:,} bytes")
        print("=" * 80)

        db_filename = self.db_path.name

        schemas = self.get_schemas()
        if not schemas:
            print("❌ No schemas found in the database")
            return

        print(f"📋 Found {len(schemas)} schema(s)")

        for schema_name in schemas:
            print(f"\n📂 Schema: {schema_name}")
            print("-" * 60)

            tables = self.get_tables_in_schema(schema_name)
            if not tables:
                print("   ❌ No tables found in this schema")
                continue

            print(f"   📊 {len(tables)} table(s) found:")

            for table_name in tables:
                row_count = self.get_table_row_count(schema_name, table_name)
                row_info = f" ({row_count:,} rows)" if row_count >= 0 else " (row count unknown)"
                print(f"\n   📋 Table: {db_filename}\t{schema_name}.{table_name}{row_info}")

                # Get table columns
                columns = self.get_table_columns(schema_name, table_name)
                if columns:
                    print("      🏷️  Columns:")
                    for col in columns:
                        nullable_str = "" if col["nullable"] else " NOT NULL"
                        default_str = f" DEFAULT {col['default']}" if col["default"] else ""
                        print(f"         • {col['name']}: {col['type']}{nullable_str}{default_str}")
                else:
                    print("      ❌ No columns found")

                # Get table constraints
                constraints = self.get_table_constraints(schema_name, table_name)
                if constraints:
                    print("      🔒 Constraints:")
                    for constraint in constraints:
                        print(f"         • {constraint['name']}: {constraint['type']}")


def main():
    """Main function to run the DuckDB inspector."""
    parser = argparse.ArgumentParser(
        description="Inspect DuckDB database structure",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
    python duckdb_inspector.py /path/to/database.db
    python duckdb_inspector.py ../data/my_duckdb.db
        """,
    )
    parser.add_argument("db_path", help="Path to the DuckDB database file")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument(
        "-s",
        "--include-system",
        action="store_true",
        help="Include system schemas (information_schema, pg_catalog)",
    )

    args = parser.parse_args()

    # Validate database file
    db_path = Path(args.db_path)
    if not db_path.exists():
        print(f"❌ Error: Database file not found: {args.db_path}")
        sys.exit(1)

    if not db_path.is_file():
        print(f"❌ Error: Path is not a file: {args.db_path}")
        sys.exit(1)

    # Initialize and run inspector
    inspector = DuckDBInspector(args.db_path, include_system_schemas=args.include_system)

    try:
        inspector.connect()
        inspector.inspect_database()
    except Exception as e:
        print(f"❌ Error during inspection: {e}")
        sys.exit(1)
    finally:
        inspector.disconnect()

    print("\n✅ Database inspection completed!")


if __name__ == "__main__":
    main()
