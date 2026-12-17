
from fastapi.testclient import TestClient

from app import app
from database import db

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200

    assert response.json() == {
        "status": "healthy",
        "project": "API Monitoring Dashboard"
    }


def test_monitor_endpoint(monkeypatch):

    def fake_check_endpoint(url):
        return {
            "url": url,
            "status_code": 200,
            "latency_ms": 100.0,
            "latency_status": "Normal",
            "success": True,
            "error": None
        }

    monkeypatch.setattr(
        "app.check_endpoint",
        fake_check_endpoint
    )

    response = client.post(
        "/monitor",
        json={"url": "https://example.com/health"}
    )

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert response.json()["status_code"] == 200


def test_monitor_invalid_url():
    response = client.post(
        "/monitor",
        json={"url": "hello"}
    )

    assert response.status_code == 422


def test_monitor_missing_url():
    response = client.post(
        "/monitor",
        json={}
    )

    assert response.status_code == 422


def test_monitor_batch_endpoint(monkeypatch):

    def fake_check_endpoint(url):
        return {
            "url": url,
            "status_code": 200,
            "latency_ms": 100.0,
            "latency_status": "Normal",
            "success": True,
            "error": None
        }

    monkeypatch.setattr(
        "services.monitoring_service.check_endpoint",
        fake_check_endpoint
    )

    response = client.post(
        "/monitor/batch",
        json={
            "urls": [
                "https://example.com",
                "https://httpbin.org/get"
            ]
        }
    )

    assert response.status_code == 200
    assert response.json()["summary"]["total"] == 2
    assert response.json()["summary"]["successful"] == 2
    assert response.json()["summary"]["failed"] == 0
    assert len(response.json()["results"]) == 2


def test_monitor_batch_mixed_results(monkeypatch):

    call_count = 0

    def fake_check_endpoint(url):
        nonlocal call_count
        call_count += 1

        if call_count == 2:
            return {
                "url": url,
                "status_code": 500,
                "latency_ms": 200.0,
                "latency_status": "Normal",
                "success": False,
                "error": None
            }

        return {
            "url": url,
            "status_code": 200,
            "latency_ms": 100.0,
            "latency_status": "Normal",
            "success": True,
            "error": None
        }

    monkeypatch.setattr(
        "services.monitoring_service.check_endpoint",
        fake_check_endpoint
    )

    response = client.post(
        "/monitor/batch",
        json={
            "urls": [
                "https://example.com",
                "https://httpbin.org/get",
                "https://httpbin.org/status/500"
            ]
        }
    )

    assert response.status_code == 200
    assert response.json()["summary"]["total"] == 3
    assert response.json()["summary"]["successful"] == 2
    assert response.json()["summary"]["failed"] == 1
    assert response.json()["summary"]["success_rate"] == 66.67


def test_monitor_batch_empty_urls():
    response = client.post(
        "/monitor/batch",
        json={"urls": []}
    )

    assert response.status_code == 422


def test_monitor_batch_invalid_url():
    response = client.post(
        "/monitor/batch",
        json={
            "urls": [
                "https://example.com",
                "hello",
                "https://httpbin.org/get"
            ]
        }
    )

    assert response.status_code == 422


def test_monitor_history_endpoint(monkeypatch):

    def fake_get_monitoring_history(url, limit):
        return [
            {
                "status_code": 200,
                "latency_ms": 100.0,
                "latency_status": "Normal",
                "success": 1,
                "error": None
            },
            {
                "status_code": 200,
                "latency_ms": 150.0,
                "latency_status": "Normal",
                "success": 1,
                "error": None
            }
        ]

    monkeypatch.setattr(
        "app.db.get_monitoring_history",
        fake_get_monitoring_history
    )

    response = client.get(
        "/monitor/history",
        params={"url": "https://example.com"}
    )

    assert response.status_code == 200
    assert response.json()["url"] == "https://example.com/"
    assert response.json()["total_records"] == 2
    assert len(response.json()["history"]) == 2


def test_monitor_history_limit(monkeypatch):

    received_limit = None

    def fake_get_monitoring_history(url, limit):
        nonlocal received_limit
        received_limit = limit

        return []

    monkeypatch.setattr(
        "app.db.get_monitoring_history",
        fake_get_monitoring_history
    )

    response = client.get(
        "/monitor/history",
        params={
            "url": "https://example.com",
            "limit": 2
        }
    )

    assert response.status_code == 200
    assert received_limit == 2


def test_monitor_history_invalid_limit():
    response = client.get(
        "/monitor/history",
        params={
            "url": "https://example.com",
            "limit": 101
        }
    )

    assert response.status_code == 422


def test_monitor_history_default_limit(monkeypatch):

    received_limit = None

    def fake_get_monitoring_history(url, limit):
        nonlocal received_limit
        received_limit = limit
        return []

    monkeypatch.setattr(
        "app.db.get_monitoring_history",
        fake_get_monitoring_history
    )

    response = client.get(
        "/monitor/history",
        params={"url": "https://example.com"}
    )

    assert response.status_code == 200
    assert received_limit == 10


def test_monitor_history_missing_url():
    response = client.get("/monitor/history")

    assert response.status_code == 422


def fake_check(url, threshold_ms=1500):
    return {
        "url": url,
        "status_code": 200,
        "latency_ms": 100.0,
        "latency_status": "Normal",
        "success": True,
        "error": None,
    }


def create(**changes):
    body = {"url": "https://example.com", "name": "Example", **changes}
    return client.post("/endpoints", json=body)


def test_saved_check_appears_in_history(monkeypatch):
    # Checks the whole path, and that the URL may be typed without a final slash
    monkeypatch.setattr("app.check_endpoint", fake_check)
    client.post("/monitor", json={"url": "https://example.com"})

    response = client.get("/monitor/history", params={"url": "https://example.com"})
    assert response.json()["total_records"] == 1


def test_create_list_and_delete_endpoint():
    created = create()
    assert created.status_code == 201
    assert created.json()["interval_seconds"] == 60

    listed = client.get("/endpoints").json()
    assert len(listed) == 1
    assert listed[0]["status"] == "pending"

    path = f"/endpoints/{created.json()['endpoint_id']}"
    assert client.delete(path).status_code == 204
    assert client.delete(path).status_code == 404


def test_duplicate_endpoint_is_a_conflict():
    create()
    assert create().status_code == 409


def test_invalid_endpoint_settings():
    assert create(interval_seconds=1).status_code == 422
    assert create(name="").status_code == 422
    assert create(error_rate_threshold=101).status_code == 422


def test_edit_changes_only_the_fields_sent():
    endpoint_id = create(latency_threshold_ms=800).json()["endpoint_id"]

    edited = client.patch(f"/endpoints/{endpoint_id}", json={"is_active": False}).json()
    assert edited["is_active"] is False
    assert edited["latency_threshold_ms"] == 800
    assert edited["name"] == "Example"

    assert client.patch("/endpoints/999", json={"is_active": False}).status_code == 404


def test_check_now_updates_status(monkeypatch):
    monkeypatch.setattr("services.monitoring_service.check_endpoint", fake_check)
    endpoint_id = create().json()["endpoint_id"]

    assert client.post(f"/endpoints/{endpoint_id}/check").json()["success"] is True

    endpoint = client.get("/endpoints").json()[0]
    assert endpoint["status"] == "up"
    assert len(endpoint["recent"]) == 1


def test_metrics_for_one_endpoint(monkeypatch):
    monkeypatch.setattr("services.monitoring_service.check_endpoint", fake_check)
    endpoint_id = create().json()["endpoint_id"]
    client.post(f"/endpoints/{endpoint_id}/check")

    body = client.get(f"/endpoints/{endpoint_id}/metrics", params={"hours": 1}).json()
    assert body["current"]["availability"] == 100
    assert body["current"]["error_rate"] == 0
    assert body["previous"]["total_checks"] == 0
    assert body["previous"]["availability"] is None
    assert len(body["series"]) == 48

    assert client.get("/endpoints/999/metrics").status_code == 404
    assert client.get(f"/endpoints/{endpoint_id}/metrics?hours=0").status_code == 422


def test_overview_with_no_data():
    body = client.get("/overview").json()
    assert body["current"]["total_checks"] == 0
    assert body["current"]["availability"] is None


def test_incident_filters():
    endpoint_id = db.save_endpoint("https://example.com/")
    db.open_incident(endpoint_id, "downtime", "Last 3 checks failed")

    assert len(client.get("/incidents?status=open").json()) == 1
    assert client.get("/incidents?status=cleared").json() == []
    assert client.get("/incidents?status=wrong").status_code == 422


def test_cors_allows_the_react_dev_server():
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
