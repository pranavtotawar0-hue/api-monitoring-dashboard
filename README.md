# API Monitoring Dashboard

Checks REST APIs on a schedule, stores every result in PostgreSQL, shows health and
performance over time, and opens an incident when something goes wrong.

![Dashboard](docs/dashboard.png)
<sub>The endpoints named "Demo:" contain simulated history, made by `demo/seed_history.py`.</sub>

## Features

- Automatic checks, with a separate interval for each endpoint
- Status code, latency, timeout and connection error recorded for every check
- Availability, error rate, average, minimum, maximum and P95 latency
- Filter by endpoint and time range (1 hour to 30 days), compared with the period before
- Alerts for downtime, high latency and high error rate, with limits set per endpoint
- Incident history showing when each problem was detected and cleared
- Optional Slack or Discord webhook messages
- One-time checks for a single URL or a batch of up to 50

## Built with

Python, FastAPI, HTTPX, PostgreSQL (psycopg 3), React, Recharts, Pytest, Docker

## How it works

```
React (frontend/)  --->  FastAPI (app.py)  --->  services/  --->  database/db.py  --->  PostgreSQL
                                                    |
              scheduler thread, every 5 s  ---------+--->  monitor.py  --->  the monitored APIs
```

| File | Job |
|---|---|
| `app.py` | Routes and input validation |
| `monitor.py` | Makes one HTTP check and measures it |
| `services/monitoring_service.py` | Checks, saves, then updates alerts |
| `services/scheduler.py` | Background thread that checks endpoints when they are due |
| `services/alert_service.py` | The alert rules, and sending notifications |
| `services/metrics_service.py` | Availability, error rate and period comparison |
| `database/schema.sql`, `database/db.py` | Tables, and all SQL |

### Alert rules

| Incident | Opens when | Clears when |
|---|---|---|
| Downtime | the last 3 checks failed | one check succeeds |
| High latency | the last 3 responses were over the limit | the last 3 were within it |
| High error rate | over the limit in the last 20 checks (at least 10 needed) | back within the limit |

## Run it

### Without Docker

You need Python 3.11+, Node.js 22+ and PostgreSQL 14+.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows. On macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt

copy .env.example .env            # macOS or Linux: cp .env.example .env
# Put your PostgreSQL password in .env (two places), then:
python setup_db.py

cd frontend
npm install
npm run build
cd ..

uvicorn app:app
```

Open http://localhost:8000. The API documentation is at http://localhost:8000/docs.

To work on the React code with live reload, keep the server running and run `npm run dev`
in `frontend/`, then open http://localhost:5173.

### With Docker

```bash
docker compose up --build
```

Open http://localhost:8000. Data is kept in the `postgres_data` volume.

## See the alerts work

```bash
uvicorn demo.fake_api:app --port 9000
```

Add `http://localhost:9000/service` with a 10 second interval. Open
http://localhost:9000/mode/down and watch the incident open, then
http://localhost:9000/mode/ok to clear it. `slow` and `flaky` also work.

`python -m demo.seed_history` adds 48 hours of simulated history for the charts, and
`python -m demo.seed_history --remove` deletes it.

## Tests

```bash
pytest
```

73 tests use a separate PostgreSQL database and never touch the internet.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Is this server running |
| POST | `/monitor` | Check one URL once |
| POST | `/monitor/batch` | Check up to 50 URLs once |
| GET | `/monitor/history?url=&limit=` | Stored results of a URL |
| GET, POST | `/endpoints` | List or add endpoints |
| PATCH, DELETE | `/endpoints/{id}` | Edit, pause or delete |
| POST | `/endpoints/{id}/check` | Check now |
| GET | `/endpoints/{id}/metrics?hours=` | Numbers, comparison and chart data |
| GET | `/overview?hours=` | Totals for all endpoints |
| GET | `/incidents?status=&endpoint_id=` | Incident history |

## Limitations

- There is no login. The server will request any URL it is given, including internal ones,
  so do not put it on the public internet without adding authentication and URL restrictions.
- It only sends GET requests, from one location. It measures its own checks, not the traffic
  of real users, so "checks made" is the number of checks and not the API's request volume.
- The scheduler runs inside the server, so run a single worker.
- Old results are never deleted.
