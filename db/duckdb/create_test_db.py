#!/usr/bin/env python3
"""
Create a test DuckDB database for demonstrating the inspector utility.
"""

from pathlib import Path

import duckdb


def create_test_database():
    """Create a test database with sample data."""
    db_path = Path(__file__).parent / "test_database.db"

    # Remove existing database
    if db_path.exists():
        db_path.unlink()

    conn = duckdb.connect(str(db_path))

    try:
        # Create schemas
        conn.execute("CREATE SCHEMA IF NOT EXISTS company")
        conn.execute("CREATE SCHEMA IF NOT EXISTS analytics")

        # Create company tables
        conn.execute("""
            CREATE TABLE company.employees (
                id INTEGER PRIMARY KEY,
                name VARCHAR NOT NULL,
                email VARCHAR UNIQUE,
                department VARCHAR,
                salary DECIMAL(10,2),
                hire_date DATE,
                is_active BOOLEAN DEFAULT TRUE,
                metadata JSON
            )
        """)

        conn.execute("""
            CREATE TABLE company.departments (
                dept_id INTEGER PRIMARY KEY,
                dept_name VARCHAR NOT NULL,
                budget DECIMAL(12,2),
                manager_id INTEGER
            )
        """)

        # Create analytics tables
        conn.execute("""
            CREATE TABLE analytics.user_events (
                event_id BIGINT PRIMARY KEY,
                user_id INTEGER,
                event_type VARCHAR,
                timestamp TIMESTAMP,
                properties JSON
            )
        """)

        conn.execute("""
            CREATE TABLE analytics.metrics (
                metric_id INTEGER PRIMARY KEY,
                metric_name VARCHAR NOT NULL,
                value DOUBLE,
                recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Insert sample data
        conn.execute("""
            INSERT INTO company.employees VALUES
            (1, 'John Doe', 'john@company.com', 'Engineering', 75000.00, '2023-01-15', true, '{"skills": ["Python", "SQL"]}'),
            (2, 'Jane Smith', 'jane@company.com', 'Marketing', 65000.00, '2023-02-01', true, '{"skills": ["Marketing", "Analytics"]}'),
            (3, 'Bob Wilson', 'bob@company.com', 'Engineering', 80000.00, '2022-11-10', false, '{"skills": ["Java", "Kubernetes"]}'),
            (4, 'Alice Johnson', 'alice@company.com', 'Sales', 70000.00, '2023-03-20', true, '{"skills": ["Sales", "CRM"]}')
        """)

        conn.execute("""
            INSERT INTO company.departments VALUES
            (1, 'Engineering', 500000.00, 1),
            (2, 'Marketing', 250000.00, 2),
            (3, 'Sales', 300000.00, 4)
        """)

        conn.execute("""
            INSERT INTO analytics.user_events VALUES
            (1001, 1, 'login', '2024-01-15 09:00:00', '{"ip": "192.168.1.1"}'),
            (1002, 1, 'page_view', '2024-01-15 09:05:00', '{"page": "/dashboard"}'),
            (1003, 2, 'login', '2024-01-15 10:00:00', '{"ip": "192.168.1.2"}'),
            (1004, 2, 'logout', '2024-01-15 11:00:00', '{"ip": "192.168.1.2"}'),
            (1005, 3, 'login', '2024-01-16 08:30:00', '{"ip": "192.168.1.3"}')
        """)

        conn.execute("""
            INSERT INTO analytics.metrics VALUES
            (1, 'daily_active_users', 15.0, '2024-01-15 23:59:59'),
            (2, 'page_views', 142.0, '2024-01-15 23:59:59'),
            (3, 'daily_active_users', 18.0, '2024-01-16 23:59:59'),
            (4, 'page_views', 156.0, '2024-01-16 23:59:59')
        """)

        print(f"✅ Test database created successfully at: {db_path}")
        print(f"📊 Database size: {db_path.stat().st_size:,} bytes")

    finally:
        conn.close()


if __name__ == "__main__":
    create_test_database()
