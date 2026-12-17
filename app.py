import logging
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, HttpUrl

import config
from database import db
from monitor import check_endpoint
from services import metrics_service
from services.monitoring_service import check_registered_endpoint, monitor_multiple_apis
from services.scheduler import Scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# HTTPX logs one line per request, which would bury the alerts.
logging.getLogger("httpx").setLevel(logging.WARNING)

# The built React app. It only exists after "npm run build".
FRONTEND_DIR = Path(__file__).resolve().parent / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app):
    # Runs once when the server starts...
    db.create_tables()
    scheduler = Scheduler()
    if config.SCHEDULER_ENABLED:
        scheduler.start()

    yield

    # ...and once when it stops.
    scheduler.stop()


app = FastAPI(title="API Monitoring Dashboard", lifespan=lifespan)

# In development React runs on port 5173 and the API on 8000. Browsers block
# calls between different origins unless the server allows them.
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MonitorRequest(BaseModel):
    url: HttpUrl


class MonitorBatchRequest(BaseModel):
    urls: list[HttpUrl] = Field(min_length=1, max_length=50)


class EndpointCreate(BaseModel):
    url: HttpUrl
    name: str = Field(min_length=1, max_length=100)
    interval_seconds: int = Field(default=60, ge=10, le=86400)
    latency_threshold_ms: int = Field(default=1500, ge=1, le=60000)
    error_rate_threshold: float = Field(default=20, ge=0, le=100)


class EndpointUpdate(BaseModel):
    # Every field has a default, so a request can change just one thing.
    name: str = Field(default="", min_length=1, max_length=100)
    is_active: bool = True
    interval_seconds: int = Field(default=60, ge=10, le=86400)
    latency_threshold_ms: int = Field(default=1500, ge=1, le=60000)
    error_rate_threshold: float = Field(default=20, ge=0, le=100)


# Time ranges: 1 hour up to 30 days.
Hours = Query(default=24, ge=1, le=720)


@app.get("/")
def home():
    index = FRONTEND_DIR / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"message": "API Monitoring Dashboard Backend is running!"}


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "project": "API Monitoring Dashboard"
    }


# ------------------------------------------------- one-time checks and history

@app.post("/monitor")
def monitor_api(request: MonitorRequest):
    url = str(request.url)
    result = check_endpoint(url)
    db.save_monitoring_result(url, result)
    return result


@app.post("/monitor/batch")
def monitor_batch(request: MonitorBatchRequest):
    return monitor_multiple_apis(request.urls)


@app.get("/monitor/history")
def monitor_history(
    url: HttpUrl,
    limit: int = Query(default=10, ge=1, le=100)
):
    # HttpUrl turns "https://example.com" into "https://example.com/". Checks are
    # saved under that form, so history must look it up the same way.
    history = db.get_monitoring_history(str(url), limit)

    return {
        "url": str(url),
        "total_records": len(history),
        "history": history
    }


# -------------------------------------------------------- registered endpoints

def get_endpoint_or_404(endpoint_id):
    endpoint = db.get_endpoint(endpoint_id)
    if endpoint is None:
        raise HTTPException(status_code=404, detail="Endpoint not found")
    return endpoint


@app.get("/endpoints")
def list_endpoints():
    endpoints = db.get_endpoints()
    for endpoint in endpoints:
        endpoint["status"] = metrics_service.get_endpoint_status(endpoint)
        endpoint["recent"] = [
            {"success": r["success"], "latency_status": r["latency_status"],
             "checked_at": r["checked_at"]}
            for r in reversed(db.get_recent_results(endpoint["endpoint_id"], 30))
        ]
    return endpoints


@app.post("/endpoints", status_code=201)
def create_endpoint(request: EndpointCreate):
    endpoint = db.add_endpoint(
        str(request.url), request.name, request.interval_seconds,
        request.latency_threshold_ms, request.error_rate_threshold,
    )
    if endpoint is None:
        raise HTTPException(status_code=409, detail="This URL is already being monitored")
    return endpoint


@app.patch("/endpoints/{endpoint_id}")
def edit_endpoint(endpoint_id: int, request: EndpointUpdate):
    get_endpoint_or_404(endpoint_id)
    # exclude_unset keeps only the fields that the client really sent
    return db.update_endpoint(endpoint_id, request.model_dump(exclude_unset=True))


@app.delete("/endpoints/{endpoint_id}", status_code=204)
def remove_endpoint(endpoint_id: int):
    if not db.delete_endpoint(endpoint_id):
        raise HTTPException(status_code=404, detail="Endpoint not found")


@app.post("/endpoints/{endpoint_id}/check")
def check_now(endpoint_id: int):
    return check_registered_endpoint(get_endpoint_or_404(endpoint_id))


@app.get("/endpoints/{endpoint_id}/metrics")
def endpoint_metrics(endpoint_id: int, hours: int = Hours):
    endpoint = get_endpoint_or_404(endpoint_id)
    return {
        "endpoint": endpoint,
        "hours": hours,
        **metrics_service.get_comparison(hours, endpoint_id),
        "series": db.get_series(endpoint_id, hours),
    }


# -------------------------------------------------------- overview and incidents

@app.get("/overview")
def overview(hours: int = Hours):
    return {"hours": hours, **metrics_service.get_comparison(hours)}


@app.get("/incidents")
def list_incidents(
    status: Literal["all", "open", "cleared"] = "all",
    endpoint_id: int | None = None,
    limit: int = Query(default=50, ge=1, le=200),
):
    return db.get_incidents(status, endpoint_id, limit)


# The JavaScript and CSS files of the built React app.
if (FRONTEND_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"))
