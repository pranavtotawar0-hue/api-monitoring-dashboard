import os

import pytest

import config  # also loads .env

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql://postgres:postgres@localhost:5432/api_monitoring_test",
)

# The tests empty every table, so never let them near the real database.
assert "test" in TEST_DATABASE_URL.rsplit("/", 1)[-1], "TEST_DATABASE_URL must be a test database"

config.DATABASE_URL = TEST_DATABASE_URL
config.SCHEDULER_ENABLED = False
config.ALERT_WEBHOOK_URL = ""

from database import db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def tables():
    db.create_tables()


@pytest.fixture(autouse=True)
def empty_database(tables):
    with db.get_connection() as connection:
        connection.execute("TRUNCATE api_endpoints RESTART IDENTITY CASCADE")


@pytest.fixture(autouse=True)
def no_real_network(monkeypatch):
    """A test that forgets to fake HTTP fails loudly instead of using the internet."""
    import httpx

    def blocked(*args, **kwargs):
        raise AssertionError("A test tried to make a real HTTP request")

    monkeypatch.setattr(httpx, "get", blocked)
    monkeypatch.setattr(httpx, "post", blocked)
