import httpx
import pytest

import config
from database import db
from services import monitoring_service, scheduler
from services.alert_service import find_problems, notify


def ok(latency_ms=100.0):
    return {"status_code": 200, "latency_ms": latency_ms, "success": True, "error": None}


def failed(status_code=500, error=None):
    return {"status_code": status_code, "latency_ms": 100.0, "success": False, "error": error}


def judge(results, latency_limit=1500, error_limit=20):
    return find_problems(results, latency_limit, error_limit)


# ------------------------------------------------- the rules (no database)

def test_no_results_decides_nothing():
    assert judge([]) == {}


def test_two_failures_are_not_downtime():
    assert "downtime" not in judge([failed(), failed()])


def test_three_failures_are_downtime():
    problems = judge([failed(None, "Timeout"), failed(), failed()])
    assert problems["downtime"] == "Last 3 checks failed (Timeout)"


def test_one_success_ends_downtime():
    assert judge([ok(), failed(), failed(), failed()])["downtime"] is None


def test_latency_needs_three_slow_responses():
    assert "latency" not in judge([ok(2000), ok(2000), ok(100)])
    assert "averaged 2000 ms" in judge([ok(2000)] * 3)["latency"]


def test_latency_clears_after_three_normal_responses():
    assert judge([ok(100)] * 3)["latency"] is None


def test_latency_uses_the_endpoint_limit():
    assert judge([ok(300)] * 3, latency_limit=200)["latency"] is not None


def test_latency_skips_checks_without_a_response():
    timeout = {"status_code": None, "latency_ms": 5000.0, "success": False, "error": "Timeout"}
    assert judge([ok(), timeout, ok(), ok()])["latency"] is None


def test_error_rate_needs_ten_checks():
    assert "error_rate" not in judge([ok(), failed()] * 4)


def test_error_rate_above_and_at_the_limit():
    assert judge([ok(), failed()] * 5)["error_rate"] is not None
    assert judge(([ok()] * 4 + [failed()]) * 2)["error_rate"] is None  # exactly 20%


# ------------------------------------------------- the full incident lifecycle

@pytest.fixture
def api(monkeypatch):
    """A pretend API. Set api["success"] to choose what the next check sees."""
    state = {"success": True}

    def fake_check(url, threshold_ms=1500):
        return {
            "url": url, "latency_ms": 50.0, "latency_status": "Normal", "error": None,
            "success": state["success"], "status_code": 200 if state["success"] else 503,
        }

    monkeypatch.setattr(monitoring_service, "check_endpoint", fake_check)
    return state


def test_incident_opens_once_and_clears(api):
    endpoint = db.add_endpoint("https://example.com/", "Example", 60, 1500, 100)

    api["success"] = False
    for _ in range(5):
        monitoring_service.check_registered_endpoint(endpoint)

    incidents = db.get_incidents("open")
    assert len(incidents) == 1
    assert incidents[0]["incident_type"] == "downtime"

    api["success"] = True
    monitoring_service.check_registered_endpoint(endpoint)

    assert db.get_incidents("open") == []
    incident = db.get_incidents("cleared")[0]
    assert incident["cleared_at"] > incident["detected_at"]


def test_scheduler_checks_only_due_endpoints(api):
    db.add_endpoint("https://example.com/", "Example", 60, 1500, 20)

    assert scheduler.run_due_checks() == 1
    assert scheduler.run_due_checks() == 0  # just checked, so no longer due


def test_one_broken_check_does_not_stop_the_others(monkeypatch, api):
    good = db.add_endpoint("https://good.com/", "Good", 60, 1500, 20)
    db.add_endpoint("https://bad.com/", "Bad", 60, 1500, 20)
    original = monitoring_service.check_endpoint

    def sometimes_crash(url, threshold_ms=1500):
        if "bad" in url:
            raise RuntimeError("unexpected")
        return original(url, threshold_ms)

    monkeypatch.setattr(monitoring_service, "check_endpoint", sometimes_crash)
    scheduler.run_due_checks()

    assert len(db.get_recent_results(good["endpoint_id"], 10)) == 1


def test_scheduler_survives_a_database_error(monkeypatch):
    def broken():
        raise ConnectionError("database is down")

    monkeypatch.setattr(db, "get_due_endpoints", broken)
    assert scheduler.run_due_checks() == 0


def test_webhook_gets_the_message_and_may_fail(monkeypatch):
    sent = []

    def fake_post(url, json, timeout):
        sent.append(json["text"])
        raise httpx.ConnectError("webhook is down")

    monkeypatch.setattr(config, "ALERT_WEBHOOK_URL", "https://hooks.example.com/x")
    monkeypatch.setattr(httpx, "post", fake_post)

    notify("ALERT: test")  # must not raise
    assert sent == ["ALERT: test"]
