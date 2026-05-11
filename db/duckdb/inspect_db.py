#!/usr/bin/env python3
"""
Standalone DuckDB database inspector utility.

Run as a module so imports resolve the same way in every consuming repository:

    python -m leettools.common.db.duckdb.inspect_db <duckdb_file_path>
"""

from leettools.common.db.duckdb.duckdb_inspector import main

if __name__ == "__main__":
    main()
