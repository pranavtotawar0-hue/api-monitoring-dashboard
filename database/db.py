
import sqlite3
from pathlib import Path
from contextlib import closing


# Get the location of the database folder
DATABASE_DIR = Path(__file__).resolve().parent

# Database file location
DATABASE_PATH = DATABASE_DIR / "monitoring.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)

    # Return rows as dictionary-like objects
    connection.row_factory = sqlite3.Row

    # Enable foreign key enforcement
    connection.execute("PRAGMA foreign_keys = ON")

    return connection


def create_tables():
    with closing(get_connection()) as connection:
        with connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS api_endpoints (
                    endpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL UNIQUE,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS monitoring_results (
                    result_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    endpoint_id INTEGER NOT NULL,
                    status_code INTEGER,
                    latency_ms REAL NOT NULL,
                    latency_status TEXT NOT NULL,
                    success INTEGER NOT NULL CHECK(success IN (0, 1)),
                    error TEXT,
                    checked_at TEXT DEFAULT CURRENT_TIMESTAMP,

                    FOREIGN KEY (endpoint_id)
                        REFERENCES api_endpoints(endpoint_id)
                        ON DELETE CASCADE
                )
            """)





def save_endpoint(url):
    with closing(get_connection()) as connection:
        with connection:
            # Insert endpoint if it does not already exist
            connection.execute("""
                INSERT OR IGNORE INTO api_endpoints (url)
                VALUES (?)
            """, (url,))

            # Retrieve the endpoint ID
            result = connection.execute("""
                SELECT endpoint_id
                FROM api_endpoints
                WHERE url = ?
            """, (url,)).fetchone()

    return result["endpoint_id"]


def save_monitoring_result(url, result):
    # First, get the endpoint ID
    endpoint_id = save_endpoint(url)

    with closing(get_connection()) as connection:
        with connection:
            connection.execute("""
                INSERT INTO monitoring_results (
                    endpoint_id,
                    status_code,
                    latency_ms,
                    latency_status,
                    success,
                    error
                )
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                endpoint_id,
                result["status_code"],
                result["latency_ms"],
                result["latency_status"],
                int(result["success"]),
                result["error"]
            ))


def get_monitoring_history(url, limit=10):
    with closing(get_connection()) as connection:
        rows = connection.execute("""
            SELECT
                api_endpoints.url,
                monitoring_results.status_code,
                monitoring_results.latency_ms,
                monitoring_results.latency_status,
                monitoring_results.success,
                monitoring_results.error,
                monitoring_results.checked_at
            FROM monitoring_results
            JOIN api_endpoints
            ON monitoring_results.endpoint_id = api_endpoints.endpoint_id
            WHERE api_endpoints.url = ?
            ORDER BY monitoring_results.result_id DESC
            LIMIT ?
        """, (url, limit)).fetchall()

        return [dict(row) for row in rows]

    connection.close()

    return [dict(row) for row in rows]
