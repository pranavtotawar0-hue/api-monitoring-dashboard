-- One row per monitored URL.
CREATE TABLE IF NOT EXISTS api_endpoints (
    endpoint_id          INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    url                  TEXT NOT NULL UNIQUE,
    name                 TEXT,
    -- FALSE = not checked automatically (paused, or only checked by hand)
    is_active            BOOLEAN NOT NULL DEFAULT FALSE,
    interval_seconds     INTEGER NOT NULL DEFAULT 60 CHECK (interval_seconds >= 10),
    latency_threshold_ms INTEGER NOT NULL DEFAULT 1500 CHECK (latency_threshold_ms > 0),
    error_rate_threshold REAL NOT NULL DEFAULT 20
                         CHECK (error_rate_threshold BETWEEN 0 AND 100),
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- One row per check.
CREATE TABLE IF NOT EXISTS monitoring_results (
    result_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    endpoint_id    INTEGER NOT NULL
                   REFERENCES api_endpoints (endpoint_id) ON DELETE CASCADE,
    status_code    INTEGER,              -- NULL when no response came back
    latency_ms     DOUBLE PRECISION NOT NULL,
    latency_status TEXT NOT NULL CHECK (latency_status IN ('Normal', 'Slow')),
    success        BOOLEAN NOT NULL,
    error          TEXT,
    checked_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Almost every query is "results of one endpoint, in time order".
CREATE INDEX IF NOT EXISTS idx_results_endpoint_time
    ON monitoring_results (endpoint_id, checked_at DESC);

-- One row per detected problem. cleared_at stays NULL while it is still open.
CREATE TABLE IF NOT EXISTS incidents (
    incident_id   INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    endpoint_id   INTEGER NOT NULL
                  REFERENCES api_endpoints (endpoint_id) ON DELETE CASCADE,
    incident_type TEXT NOT NULL
                  CHECK (incident_type IN ('downtime', 'latency', 'error_rate')),
    message       TEXT NOT NULL,
    detected_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    cleared_at    TIMESTAMPTZ
);

-- The database itself guarantees at most one OPEN incident of each type
-- per endpoint, even if two checks finish at the same moment.
CREATE UNIQUE INDEX IF NOT EXISTS idx_one_open_incident
    ON incidents (endpoint_id, incident_type)
    WHERE cleared_at IS NULL;
