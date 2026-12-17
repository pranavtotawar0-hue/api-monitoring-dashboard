"""Runs the automatic checks in a background thread."""

import logging
import threading
from concurrent.futures import ThreadPoolExecutor

from database import db
from services.monitoring_service import MAX_PARALLEL_CHECKS, check_registered_endpoint

logger = logging.getLogger(__name__)

# How often the scheduler looks for endpoints that are due.
TICK_SECONDS = 5


class Scheduler:
    def __init__(self):
        self._stop = threading.Event()
        self._thread = None

    def start(self):
        # daemon=True: this thread never keeps the program alive on its own
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=10)

    def _run(self):
        # wait() sleeps for TICK_SECONDS but wakes at once when stop() is called,
        # which is why it is used here instead of time.sleep()
        while not self._stop.is_set():
            run_due_checks()
            self._stop.wait(TICK_SECONDS)


def run_due_checks():
    """Check every endpoint that is due. One failure never stops the others."""
    try:
        endpoints = db.get_due_endpoints()
    except Exception:
        # The database may be restarting. Log it and try again on the next tick.
        logger.exception("Could not load endpoints")
        return 0

    if endpoints:
        with ThreadPoolExecutor(max_workers=MAX_PARALLEL_CHECKS) as pool:
            list(pool.map(_check_safely, endpoints))

    return len(endpoints)


def _check_safely(endpoint):
    try:
        check_registered_endpoint(endpoint)
    except Exception:
        logger.exception("Check failed for %s", endpoint["url"])
