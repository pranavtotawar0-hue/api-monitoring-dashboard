"""Turns raw totals from the database into what the dashboard shows."""

from database import db


def build_summary(stats):
    """Add availability and error rate. Both are None when there were no checks,
    because 'no data' and '0%' mean very different things."""
    total = stats["total_checks"]
    summary = {
        key: round(value, 2) if isinstance(value, float) else value
        for key, value in stats.items()
    }
    summary["availability"] = round(stats["successful"] / total * 100, 2) if total else None
    summary["error_rate"] = round(stats["failed"] / total * 100, 2) if total else None
    return summary


def get_comparison(hours, endpoint_id=None):
    """The selected period next to the period of equal length before it."""
    return {
        "current": build_summary(db.get_stats(hours, endpoint_id)),
        "previous": build_summary(db.get_stats(hours, endpoint_id, periods_ago=1)),
    }


def get_endpoint_status(endpoint):
    """One word for the coloured badge in the endpoint list."""
    if endpoint["checked_at"] is None:
        return "pending"
    if not endpoint["success"]:
        return "down"
    if endpoint["latency_status"] == "Slow" or endpoint["open_incidents"]:
        return "degraded"
    return "up"
