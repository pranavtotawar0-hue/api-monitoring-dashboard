
import psycopg
import pytest

import database.db as db


def test_save_endpoint():
    endpoint_id = db.save_endpoint("https://example.com")

    assert endpoint_id == 1


def test_duplicate_endpoint():
    first_id = db.save_endpoint("https://example.com")
    second_id = db.save_endpoint("https://example.com")

    assert first_id == second_id


def test_save_and_retrieve_history():
    url = "https://example.com"

    result = {
        "status_code": 200,
        "latency_ms": 120.5,
        "latency_status": "Normal",
        "success": True,
        "error": None
    }

    db.save_monitoring_result(url, result)

    history = db.get_monitoring_history(url, limit=5)

    assert len(history) == 1
    assert history[0]["url"] == url
    assert history[0]["status_code"] == 200
    assert history[0]["success"] is True


def test_history_for_unknown_endpoint():
    history = db.get_monitoring_history(
        "https://never-monitored.com",
        limit=5
    )

    assert history == []


def test_history_returns_newest_first():
    url = "https://example.com"

    first_result = {
        "status_code": 200,
        "latency_ms": 100.0,
        "latency_status": "Normal",
        "success": True,
        "error": None
    }

    second_result = {
        "status_code": 200,
        "latency_ms": 250.0,
        "latency_status": "Normal",
        "success": True,
        "error": None
    }

    third_result = {
        "status_code": 500,
        "latency_ms": 500.0,
        "latency_status": "Normal",
        "success": False,
        "error": None
    }

    db.save_monitoring_result(url, first_result)
    db.save_monitoring_result(url, second_result)
    db.save_monitoring_result(url, third_result)

    history = db.get_monitoring_history(url, limit=3)

    assert len(history) == 3
    assert history[0]["latency_ms"] == 500.0
    assert history[1]["latency_ms"] == 250.0
    assert history[2]["latency_ms"] == 100.0


def test_history_respects_limit():
    url = "https://example.com"

    for latency in [100.0, 200.0, 300.0, 400.0, 500.0]:
        result = {
            "status_code": 200,
            "latency_ms": latency,
            "latency_status": "Normal",
            "success": True,
            "error": None
        }

        db.save_monitoring_result(url, result)

    history = db.get_monitoring_history(url, limit=2)

    assert len(history) == 2
    assert history[0]["latency_ms"] == 500.0
    assert history[1]["latency_ms"] == 400.0


def test_save_failed_monitoring_result():
    url = "https://timeout-example.com"

    result = {
        "status_code": None,
        "latency_ms": 5000.0,
        "latency_status": "Slow",
        "success": False,
        "error": "Request timed out"
    }

    db.save_monitoring_result(url, result)

    history = db.get_monitoring_history(url)

    assert len(history) == 1
    assert history[0]["status_code"] is None
    assert history[0]["success"] is False
    assert history[0]["error"] == "Request timed out"

def test_database_rejects_invalid_latency_status():
    with pytest.raises(psycopg.errors.CheckViolation):
        db.save_monitoring_result("https://example.com", make_result(latency_status="Fast"))


def test_failed_insert_saves_nothing():
    # The endpoint and its result are one transaction
    with pytest.raises(psycopg.errors.NotNullViolation):
        db.save_monitoring_result("https://example.com", make_result(latency_ms=None))

    assert db.get_endpoints() == []


def make_result(**changes):
    result = {
        "status_code": 200,
        "latency_ms": 100.0,
        "latency_status": "Normal",
        "success": True,
        "error": None,
    }
    result.update(changes)
    return result


def add_old_result(endpoint_id, hours_ago, latency_ms=100.0, success=True, status_code=200):
    with db.get_connection() as connection:
        connection.execute("""
            INSERT INTO monitoring_results
                (endpoint_id, status_code, latency_ms, latency_status, success, checked_at)
            VALUES (%s, %s, %s, 'Normal', %s, now() - make_interval(secs => %s * 3600.0))
        """, (endpoint_id, status_code, latency_ms, success, hours_ago))


def test_checking_by_hand_does_not_schedule_a_url():
    db.save_monitoring_result("https://example.com", make_result())

    assert db.get_endpoints()[0]["is_active"] is False
    assert db.get_due_endpoints() == []


def test_registering_a_url_keeps_its_old_history():
    db.save_monitoring_result("https://example.com", make_result())
    endpoint = db.add_endpoint("https://example.com", "Example", 60, 1500, 20)

    assert endpoint["is_active"] is True
    assert len(db.get_monitoring_history("https://example.com")) == 1


def test_registering_twice_returns_none():
    assert db.add_endpoint("https://example.com", "A", 60, 1500, 20) is not None
    assert db.add_endpoint("https://example.com", "B", 60, 1500, 20) is None


def test_update_rejects_unknown_column():
    endpoint_id = db.save_endpoint("https://example.com")
    with pytest.raises(ValueError):
        db.update_endpoint(endpoint_id, {"url = 'x'; --": 1})


def test_delete_removes_results_too():
    endpoint_id = db.save_monitoring_result("https://example.com", make_result())

    assert db.delete_endpoint(endpoint_id) is True
    assert db.delete_endpoint(endpoint_id) is False
    assert db.get_recent_results(endpoint_id, 10) == []


def test_due_endpoints_depend_on_interval():
    never = db.add_endpoint("https://never.com", "Never checked", 60, 1500, 20)
    old = db.add_endpoint("https://old.com", "Old", 60, 1500, 20)
    recent = db.add_endpoint("https://recent.com", "Recent", 7200, 1500, 20)
    add_old_result(old["endpoint_id"], hours_ago=1)
    add_old_result(recent["endpoint_id"], hours_ago=1)

    due = {endpoint["endpoint_id"] for endpoint in db.get_due_endpoints()}
    assert due == {never["endpoint_id"], old["endpoint_id"]}


def test_stats_separate_current_and_previous_period():
    endpoint_id = db.save_endpoint("https://example.com")
    add_old_result(endpoint_id, hours_ago=1, latency_ms=300)
    add_old_result(endpoint_id, hours_ago=2, latency_ms=100, success=False, status_code=500)
    add_old_result(endpoint_id, hours_ago=30, latency_ms=50)
    add_old_result(endpoint_id, hours_ago=60, latency_ms=999)  # older than both periods

    current = db.get_stats(24, endpoint_id)
    previous = db.get_stats(24, endpoint_id, periods_ago=1)

    assert (current["total_checks"], current["successful"], current["failed"]) == (2, 1, 1)
    assert current["average_latency_ms"] == 200
    assert current["p95_latency_ms"] == 300
    assert previous["total_checks"] == 1
    assert previous["average_latency_ms"] == 50


def test_latency_ignores_checks_without_a_response():
    endpoint_id = db.save_endpoint("https://example.com")
    add_old_result(endpoint_id, hours_ago=1, latency_ms=200)
    add_old_result(endpoint_id, hours_ago=1, latency_ms=2, success=False, status_code=None)

    assert db.get_stats(24, endpoint_id)["average_latency_ms"] == 200


def test_p95_matches_the_python_version():
    from monitor import generate_summary

    endpoint_id = db.save_endpoint("https://example.com")
    latencies = [float(n * 37 % 101) for n in range(1, 43)]
    for latency in latencies:
        add_old_result(endpoint_id, hours_ago=1, latency_ms=latency)

    summary = generate_summary([{"success": True, "latency_ms": n} for n in latencies])
    assert db.get_stats(24, endpoint_id)["p95_latency_ms"] == summary["p95_latency_ms"]


def test_series_keeps_empty_buckets_and_loses_nothing():
    endpoint_id = db.save_endpoint("https://example.com")
    add_old_result(endpoint_id, hours_ago=0.2)
    add_old_result(endpoint_id, hours_ago=20, success=False, status_code=500)

    series = db.get_series(endpoint_id, 24)
    assert len(series) == db.CHART_POINTS
    assert sum(point["total_checks"] for point in series) == 2
    assert sum(point["failed"] for point in series) == 1
    assert series[5]["average_latency_ms"] is None


def test_only_one_open_incident_per_type():
    endpoint_id = db.save_endpoint("https://example.com")

    assert db.open_incident(endpoint_id, "downtime", "first") is not None
    assert db.open_incident(endpoint_id, "downtime", "second") is None
    assert db.open_incident(endpoint_id, "latency", "other type") is not None

    assert db.clear_incident(endpoint_id, "downtime")["cleared_at"] is not None
    assert db.clear_incident(endpoint_id, "downtime") is None
    assert db.open_incident(endpoint_id, "downtime", "happened again") is not None

    assert len(db.get_incidents("open")) == 2
    assert len(db.get_incidents("cleared")) == 1
    assert len(db.get_incidents("all")) == 3
