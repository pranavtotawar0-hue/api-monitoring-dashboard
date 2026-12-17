"""Everything that talks to PostgreSQL. No other file contains SQL."""

from pathlib import Path

import psycopg
from psycopg.rows import dict_row

import config

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection():
    # "with get_connection() as connection" commits if the block succeeds,
    # rolls back if it raises, and closes the connection either way.
    return psycopg.connect(
        config.DATABASE_URL, row_factory=dict_row, connect_timeout=5
    )


def create_tables():
    with get_connection() as connection:
        connection.execute(SCHEMA_PATH.read_text())


# ---------------------------------------------------------------- endpoints

def save_endpoint(url):
    """Return the id of a URL, adding it first if it is new.

    A URL added this way is not checked automatically.
    """
    with get_connection() as connection:
        return _save_endpoint(connection, url)


def _save_endpoint(connection, url):
    connection.execute(
        "INSERT INTO api_endpoints (url) VALUES (%s) ON CONFLICT (url) DO NOTHING",
        (url,),
    )
    row = connection.execute(
        "SELECT endpoint_id FROM api_endpoints WHERE url = %s", (url,)
    ).fetchone()
    return row["endpoint_id"]


def add_endpoint(url, name, interval_seconds, latency_threshold_ms, error_rate_threshold):
    """Register a URL for automatic checks. Returns None if already registered.

    A URL that was only checked by hand before is upgraded and keeps its history.
    """
    with get_connection() as connection:
        return connection.execute("""
            INSERT INTO api_endpoints
                (url, name, is_active, interval_seconds,
                 latency_threshold_ms, error_rate_threshold)
            VALUES (%s, %s, TRUE, %s, %s, %s)
            ON CONFLICT (url) DO UPDATE SET
                name = EXCLUDED.name,
                is_active = TRUE,
                interval_seconds = EXCLUDED.interval_seconds,
                latency_threshold_ms = EXCLUDED.latency_threshold_ms,
                error_rate_threshold = EXCLUDED.error_rate_threshold
            WHERE api_endpoints.is_active = FALSE
            RETURNING *
        """, (url, name, interval_seconds, latency_threshold_ms,
              error_rate_threshold)).fetchone()


EDITABLE_COLUMNS = {
    "name", "is_active", "interval_seconds",
    "latency_threshold_ms", "error_rate_threshold",
}


def update_endpoint(endpoint_id, changes):
    # Column names cannot be sent as %s parameters, so they are checked against
    # a fixed list. The values still go through parameters.
    unknown = set(changes) - EDITABLE_COLUMNS
    if unknown:
        raise ValueError(f"Cannot edit: {', '.join(sorted(unknown))}")

    if not changes:
        return get_endpoint(endpoint_id)

    assignments = ", ".join(f"{column} = %s" for column in changes)
    with get_connection() as connection:
        return connection.execute(
            f"UPDATE api_endpoints SET {assignments} WHERE endpoint_id = %s RETURNING *",
            (*changes.values(), endpoint_id),
        ).fetchone()


def delete_endpoint(endpoint_id):
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM api_endpoints WHERE endpoint_id = %s", (endpoint_id,)
        )
        return cursor.rowcount == 1


def get_endpoint(endpoint_id):
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM api_endpoints WHERE endpoint_id = %s", (endpoint_id,)
        ).fetchone()


def get_endpoints():
    """Every endpoint with its latest check and its number of open incidents."""
    with get_connection() as connection:
        return connection.execute("""
            SELECT e.*,
                   latest.status_code, latest.latency_ms, latest.latency_status,
                   latest.success, latest.error, latest.checked_at,
                   (SELECT COUNT(*) FROM incidents i
                     WHERE i.endpoint_id = e.endpoint_id
                       AND i.cleared_at IS NULL) AS open_incidents
            FROM api_endpoints e
            LEFT JOIN LATERAL (
                SELECT * FROM monitoring_results r
                WHERE r.endpoint_id = e.endpoint_id
                ORDER BY r.checked_at DESC, r.result_id DESC
                LIMIT 1
            ) latest ON TRUE
            ORDER BY e.endpoint_id
        """).fetchall()


def get_due_endpoints():
    """Active endpoints whose last check is older than their interval."""
    with get_connection() as connection:
        return connection.execute("""
            SELECT e.*
            FROM api_endpoints e
            WHERE e.is_active
              AND NOT EXISTS (
                  SELECT 1 FROM monitoring_results r
                  WHERE r.endpoint_id = e.endpoint_id
                    AND r.checked_at > now() - make_interval(secs => e.interval_seconds)
              )
        """).fetchall()


# ------------------------------------------------------------------ results

def save_monitoring_result(url, result):
    """Store one check and return the endpoint id.

    Both inserts share one connection, so they are one transaction:
    either the endpoint and its result are saved, or neither is.
    """
    with get_connection() as connection:
        endpoint_id = _save_endpoint(connection, url)
        connection.execute("""
            INSERT INTO monitoring_results
                (endpoint_id, status_code, latency_ms, latency_status, success, error)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (endpoint_id, result["status_code"], result["latency_ms"],
              result["latency_status"], result["success"], result["error"]))
        return endpoint_id


def get_monitoring_history(url, limit=10):
    with get_connection() as connection:
        return connection.execute("""
            SELECT e.url, r.status_code, r.latency_ms, r.latency_status,
                   r.success, r.error, r.checked_at
            FROM monitoring_results r
            JOIN api_endpoints e ON r.endpoint_id = e.endpoint_id
            WHERE e.url = %s
            ORDER BY r.checked_at DESC, r.result_id DESC
            LIMIT %s
        """, (url, limit)).fetchall()


def get_recent_results(endpoint_id, limit):
    """Newest first. Used by the alert rules and the status strip."""
    with get_connection() as connection:
        return connection.execute("""
            SELECT status_code, latency_ms, latency_status, success, error, checked_at
            FROM monitoring_results
            WHERE endpoint_id = %s
            ORDER BY checked_at DESC, result_id DESC
            LIMIT %s
        """, (endpoint_id, limit)).fetchall()


# ------------------------------------------------------------------ metrics

def get_stats(hours, endpoint_id=None, periods_ago=0):
    """Totals for one time window.

    periods_ago=0 is the last `hours` hours; periods_ago=1 is the window of the
    same length just before it. endpoint_id=None means all endpoints together.
    """
    with get_connection() as connection:
        return connection.execute("""
            SELECT COUNT(*)                          AS total_checks,
                   COUNT(*) FILTER (WHERE success)   AS successful,
                   COUNT(*) FILTER (WHERE NOT success) AS failed,
                   -- Latency only counts checks that got a response. A refused
                   -- connection fails in 2 ms and would look like a fast API.
                   AVG(latency_ms) FILTER (WHERE status_code IS NOT NULL) AS average_latency_ms,
                   MIN(latency_ms) FILTER (WHERE status_code IS NOT NULL) AS minimum_latency_ms,
                   MAX(latency_ms) FILTER (WHERE status_code IS NOT NULL) AS maximum_latency_ms,
                   percentile_disc(0.95) WITHIN GROUP (ORDER BY latency_ms)
                       FILTER (WHERE status_code IS NOT NULL) AS p95_latency_ms
            FROM monitoring_results
            WHERE checked_at >  now() - make_interval(hours => %(start)s)
              AND checked_at <= now() - make_interval(hours => %(end)s)
              AND (%(id)s::int IS NULL OR endpoint_id = %(id)s)
        """, {"start": hours * (periods_ago + 1), "end": hours * periods_ago,
              "id": endpoint_id}).fetchone()


CHART_POINTS = 48


def get_series(endpoint_id, hours):
    """The window cut into 48 equal time buckets, for the charts.

    generate_series makes every bucket, and the LEFT JOIN keeps the empty ones,
    so a period with no checks shows as a gap instead of a misleading line.
    """
    with get_connection() as connection:
        return connection.execute("""
            WITH settings AS (
                SELECT make_interval(secs => %(hours)s * 3600.0 / %(points)s) AS width,
                       now() - make_interval(hours => %(hours)s) AS start
            ),
            buckets AS (
                SELECT start + n * width AS bucket_start,
                       start + (n + 1) * width AS bucket_end
                FROM settings, generate_series(0, %(points)s - 1) AS n
            )
            SELECT b.bucket_start AS time,
                   COUNT(r.result_id) AS total_checks,
                   COUNT(*) FILTER (WHERE r.success) AS successful,
                   COUNT(*) FILTER (WHERE NOT r.success) AS failed,
                   AVG(r.latency_ms) FILTER (WHERE r.status_code IS NOT NULL) AS average_latency_ms,
                   percentile_disc(0.95) WITHIN GROUP (ORDER BY r.latency_ms)
                       FILTER (WHERE r.status_code IS NOT NULL) AS p95_latency_ms
            FROM buckets b
            LEFT JOIN monitoring_results r
                   ON r.endpoint_id = %(id)s
                  AND r.checked_at > b.bucket_start
                  AND r.checked_at <= b.bucket_end
            GROUP BY b.bucket_start
            ORDER BY b.bucket_start
        """, {"id": endpoint_id, "hours": hours, "points": CHART_POINTS}).fetchall()


# ---------------------------------------------------------------- incidents

def open_incident(endpoint_id, incident_type, message):
    """Returns the new incident, or None if one of this type is already open."""
    with get_connection() as connection:
        return connection.execute("""
            INSERT INTO incidents (endpoint_id, incident_type, message)
            VALUES (%s, %s, %s)
            ON CONFLICT (endpoint_id, incident_type) WHERE cleared_at IS NULL
            DO NOTHING
            RETURNING *
        """, (endpoint_id, incident_type, message)).fetchone()


def clear_incident(endpoint_id, incident_type):
    """Returns the cleared incident, or None if nothing was open."""
    with get_connection() as connection:
        return connection.execute("""
            UPDATE incidents SET cleared_at = now()
            WHERE endpoint_id = %s AND incident_type = %s AND cleared_at IS NULL
            RETURNING *
        """, (endpoint_id, incident_type)).fetchone()


def get_incidents(status="all", endpoint_id=None, limit=50):
    with get_connection() as connection:
        return connection.execute("""
            SELECT i.*, e.name, e.url
            FROM incidents i
            JOIN api_endpoints e ON e.endpoint_id = i.endpoint_id
            WHERE (%(status)s = 'all'
                   OR (%(status)s = 'open' AND i.cleared_at IS NULL)
                   OR (%(status)s = 'cleared' AND i.cleared_at IS NOT NULL))
              AND (%(id)s::int IS NULL OR i.endpoint_id = %(id)s)
            ORDER BY i.detected_at DESC, i.incident_id DESC
            LIMIT %(limit)s
        """, {"status": status, "id": endpoint_id, "limit": limit}).fetchall()
