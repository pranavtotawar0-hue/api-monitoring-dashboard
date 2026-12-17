"""Decides when a problem starts and when it is over.

find_problems() is a pure function: results in, decision out. It touches neither
the database nor the network, so every rule can be tested with a plain list.
"""

import logging

import httpx

import config
from database import db

logger = logging.getLogger(__name__)

# One bad check is often just noise, so a rule needs several in a row.
CONSECUTIVE_CHECKS = 3

# The error rate is measured over the last 20 checks, and needs at least 10.
ERROR_RATE_WINDOW = 20
ERROR_RATE_MINIMUM = 10


def find_problems(results, latency_threshold_ms, error_rate_threshold):
    """Look at recent results (newest first) and judge each rule.

    Returns {rule: message} for a problem, {rule: None} for "this is fine now".
    A rule that is missing from the answer means "not sure, change nothing".
    """
    problems = {}

    # Downtime: the last 3 checks all failed. One success means it is back.
    latest = results[:CONSECUTIVE_CHECKS]
    if latest and latest[0]["success"]:
        problems["downtime"] = None
    elif len(latest) == CONSECUTIVE_CHECKS and not any(r["success"] for r in latest):
        reason = latest[0]["error"] or f"HTTP {latest[0]['status_code']}"
        problems["downtime"] = f"Last {CONSECUTIVE_CHECKS} checks failed ({reason})"

    # Latency: the last 3 responses were all slow, or all fine.
    # A mixture leaves the incident as it is, so it does not flicker on and off.
    answered = [r for r in results if r["status_code"] is not None][:CONSECUTIVE_CHECKS]
    if len(answered) == CONSECUTIVE_CHECKS:
        slow = [r["latency_ms"] > latency_threshold_ms for r in answered]
        if all(slow):
            average = sum(r["latency_ms"] for r in answered) / len(answered)
            problems["latency"] = (
                f"Last {CONSECUTIVE_CHECKS} responses averaged {average:.0f} ms "
                f"(limit {latency_threshold_ms} ms)"
            )
        elif not any(slow):
            problems["latency"] = None

    # Error rate: catches an API that fails now and then, never 3 times in a row.
    window = results[:ERROR_RATE_WINDOW]
    if len(window) >= ERROR_RATE_MINIMUM:
        failed = sum(1 for r in window if not r["success"])
        rate = failed / len(window) * 100
        if rate > error_rate_threshold:
            problems["error_rate"] = (
                f"{failed} of the last {len(window)} checks failed "
                f"({rate:.0f}%, limit {error_rate_threshold:.0f}%)"
            )
        else:
            problems["error_rate"] = None

    return problems


def evaluate_alerts(endpoint):
    """Open or clear incidents for one endpoint, based on its latest results."""
    endpoint_id = endpoint["endpoint_id"]
    results = db.get_recent_results(endpoint_id, ERROR_RATE_WINDOW)
    problems = find_problems(
        results, endpoint["latency_threshold_ms"], endpoint["error_rate_threshold"]
    )

    label = endpoint["name"] or endpoint["url"]
    for incident_type, message in problems.items():
        if message:
            if db.open_incident(endpoint_id, incident_type, message):
                notify(f"ALERT: {label}: {message}")
        elif db.clear_incident(endpoint_id, incident_type):
            notify(f"RECOVERED: {label}: {incident_type.replace('_', ' ')} is back to normal")


def notify(text):
    """Log the alert, and post it to a webhook if one is configured."""
    logger.warning(text)

    if not config.ALERT_WEBHOOK_URL:
        return

    try:
        # Slack reads "text" and Discord reads "content". Each ignores the other.
        httpx.post(
            config.ALERT_WEBHOOK_URL, json={"text": text, "content": text}, timeout=5.0
        ).raise_for_status()
    except httpx.HTTPError as error:
        # The incident is already saved. A broken webhook must not stop monitoring.
        logger.error("Could not send alert: %s", type(error).__name__)
