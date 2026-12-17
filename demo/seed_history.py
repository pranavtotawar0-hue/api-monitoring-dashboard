"""Fills the dashboard with SIMULATED history so the charts have something to show.

Run:  python -m demo.seed_history
Undo: python -m demo.seed_history --remove

Every endpoint it makes has a name starting with "Demo:" and is paused, so the
simulated numbers are never mixed with real checks.
"""

import random
import sys
from datetime import datetime, timedelta, timezone

from database import db

HOURS = 48
MINUTES_BETWEEN_CHECKS = 5

# name, url, normal latency, slow period, failing period (hours ago: from, to)
SERVICES = [
    ("Demo: Payments API", "https://payments.demo.invalid/health", 180, (9, 5), None),
    ("Demo: Login API", "https://login.demo.invalid/health", 95, None, (14, 12.5)),
    ("Demo: Search API", "https://search.demo.invalid/health", 420, None, None),
]


def remove():
    with db.get_connection() as connection:
        connection.execute("DELETE FROM api_endpoints WHERE url LIKE '%.demo.invalid/%'")


def seed():
    remove()
    random.seed(7)
    now = datetime.now(timezone.utc)

    with db.get_connection() as connection:
        for name, url, normal_ms, slow, failing in SERVICES:
            endpoint_id = connection.execute("""
                INSERT INTO api_endpoints (url, name, is_active, interval_seconds)
                VALUES (%s, %s, FALSE, 300) RETURNING endpoint_id
            """, (url, name)).fetchone()["endpoint_id"]

            rows = []
            for step in range(HOURS * 60 // MINUTES_BETWEEN_CHECKS, 0, -1):
                hours_ago = step * MINUTES_BETWEEN_CHECKS / 60
                is_slow = slow and slow[0] >= hours_ago >= slow[1]
                fails = failing and failing[0] >= hours_ago >= failing[1]
                fails = fails or random.random() < 0.004
                latency = normal_ms * random.lognormvariate(0, 0.22) * (10 if is_slow else 1)
                rows.append((
                    endpoint_id, 503 if fails else 200, round(latency, 2),
                    "Slow" if latency > 1500 else "Normal", not fails,
                    now - timedelta(hours=hours_ago),
                ))
            with connection.cursor() as cursor:
                cursor.executemany("""
                    INSERT INTO monitoring_results
                        (endpoint_id, status_code, latency_ms, latency_status, success, checked_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, rows)

            for period, incident_type, message in (
                (slow, "latency", "Last 3 responses averaged 1800 ms (limit 1500 ms)"),
                (failing, "downtime", "Last 3 checks failed (HTTP 503)"),
            ):
                if period:
                    connection.execute("""
                        INSERT INTO incidents
                            (endpoint_id, incident_type, message, detected_at, cleared_at)
                        VALUES (%s, %s, %s, %s, %s)
                    """, (endpoint_id, incident_type, message,
                          now - timedelta(hours=period[0]), now - timedelta(hours=period[1])))


if __name__ == "__main__":
    db.create_tables()
    if "--remove" in sys.argv:
        remove()
        print("Demo endpoints removed.")
    else:
        seed()
        print("Simulated history added for 3 demo endpoints.")
