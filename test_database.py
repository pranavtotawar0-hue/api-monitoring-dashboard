
import database.db as db


def setup_test_database(monkeypatch, tmp_path):
    # Use a separate temporary database for testing
    test_db_path = tmp_path / "test_monitoring.db"

    monkeypatch.setattr(db, "DATABASE_PATH", test_db_path)

    db.create_tables()


def test_save_endpoint(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

    endpoint_id = db.save_endpoint("https://example.com")

    assert endpoint_id == 1


def test_duplicate_endpoint(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

    first_id = db.save_endpoint("https://example.com")
    second_id = db.save_endpoint("https://example.com")

    assert first_id == second_id


def test_save_and_retrieve_history(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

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
    assert history[0]["success"] == 1

def test_history_for_unknown_endpoint(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

    history = db.get_monitoring_history(
        "https://never-monitored.com",
        limit=5
    )

    assert history == []

def test_history_returns_newest_first(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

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

def test_history_respects_limit(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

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

def test_save_failed_monitoring_result(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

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
    assert history[0]["success"] == 0
    assert history[0]["error"] == "Request timed out"

def test_database_rejects_invalid_success_value(monkeypatch, tmp_path):
    setup_test_database(monkeypatch, tmp_path)

    url = "https://example.com"

    invalid_result = {
        "status_code": 200,
        "latency_ms": 100.0,
        "latency_status": "Normal",
        "success": 2,
        "error": None
    }

    import sqlite3

    try:
        db.save_monitoring_result(url, invalid_result)
    except sqlite3.IntegrityError:
        pass
    else:
        assert False, "Database should reject success value of 2"