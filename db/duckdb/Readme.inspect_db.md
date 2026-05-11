| **Alias** | **Canonical Type** | **Notes** |
| --------------- | ------------------------ | --------------- |
| **TEXT** | VARCHAR | Often seen in SQL engines as `TEXT`. Internally mapped to a variable-length string. |
| **CHAR** ,**CHARACTER** | VARCHAR | If you specify `CHAR(n)`, DuckDB still treats it internally as a `VARCHAR`. |
| **VARCHAR** | VARCHAR | Already canonical. |
| **STRING** | VARCHAR | Recognized alias, same as `TEXT`/`CHAR`. |
| **BOOLEAN** | BOOLEAN | Same name internally. |
| **TINYINT** | INTEGER (INT8) | 8-bit integer range. |
| **SMALLINT** | INTEGER (INT16) | 16-bit integer range. |
| **INT2** | INTEGER (INT16) | Synonym for `SMALLINT`. |
| **INT** ,**INTEGER** | INTEGER (INT32) | 32-bit integer range. |
| **INT4** | INTEGER (INT32) | Another name for `INTEGER`. |
| **BIGINT** | BIGINT (INT64) | 64-bit integer range. |
| **INT8** | BIGINT (INT64) | Synonym for `BIGINT`. |
| **FLOAT** ,**REAL** | REAL (FLOAT4) | Single-precision 32-bit floating-point. |
| **DOUBLE** ,**DOUBLE PRECISION** | DOUBLE (FLOAT8) | Double-precision 64-bit floating-point. |
| **DECIMAL(p,s)** ,**NUMERIC(p,s)** | DECIMAL(p,s) | Alias for the standard decimal type (precision/scale). |
| **BLOB** | BLOB | Raw byte storage type. |
| **DATE** | DATE | Same name internally. |
| **TIME** | TIME | Same name internally. |
| **TIMESTAMP** ,**DATETIME** | TIMESTAMP | Timestamp without time zone. |
| **TIMESTAMPTZ** | TIMESTAMP WITH TIME ZONE | DuckDB currently treats time zones a bit differently; still recognized. |
| **INTERVAL** | INTERVAL | Same name internally (interval of days, months, microseconds, etc.). |
| **UUID** | UUID | 128-bit UUID. |

## DuckDB Inspector Utility

The `duckdb_inspector.py` utility provides a comprehensive way to inspect DuckDB database structures, including schemas, tables, and columns.

### Usage

**Basic inspection (excludes system schemas):**
```bash
python inspect_db.py /path/to/database.db
```

**Include system schemas:**
```bash
python inspect_db.py --include-system /path/to/database.db
```

**Help:**
```bash
python inspect_db.py --help
```

### Features

- **Schema Discovery**: Lists all schemas in the database
- **Table Listing**: Shows all tables within each schema with row counts
- **Column Details**: Displays column names, types, nullability, and defaults
- **Constraint Information**: Shows primary keys, unique constraints, and check constraints
- **System Schema Filtering**: By default excludes empty system schemas, option to include them
- **Formatted Output**: Clean, readable output with emojis and formatting

### Example Output

```
🔍 DuckDB Database Inspector
📁 Database: test_database.db
📊 File Size: 2,633,728 bytes
================================================================================
📋 Found 3 schema(s)

📂 Schema: company
------------------------------------------------------------
   📊 2 table(s) found:

   📋 Table: employees (4 rows)
      🏷️  Columns:
         • id: INTEGER NOT NULL
         • name: VARCHAR NOT NULL
         • email: VARCHAR
         • department: VARCHAR
         • salary: DECIMAL(10,2)
         • hire_date: DATE
         • is_active: BOOLEAN DEFAULT TRUE
         • metadata: JSON
      🔒 Constraints:
         • employees_email_key: UNIQUE
         • employees_id_pkey: PRIMARY KEY
```

### Creating Test Database

Use the included `create_test_db.py` script to create a sample database for testing:

```bash
python create_test_db.py
```

This creates `test_database.db` with sample company and analytics data across multiple schemas.
