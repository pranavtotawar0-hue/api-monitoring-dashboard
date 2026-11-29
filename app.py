from fastapi import FastAPI
from pydantic import BaseModel, HttpUrl, Field
from monitor import check_endpoint
from services.monitoring_service import monitor_multiple_apis
from fastapi import Query
from database.db import get_monitoring_history, save_monitoring_result


app = FastAPI()


class MonitorRequest(BaseModel):
    url: HttpUrl


class MonitorBatchRequest(BaseModel):
    urls: list[HttpUrl] = Field(min_length=1)


@app.get("/")
def home():
    return {
        "message": "API Monitoring Dashboard Backend is running!"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "project": "API Monitoring Dashboard"
    }


@app.post("/monitor")
def monitor_api(request: MonitorRequest):
    url = str(request.url)

    result = check_endpoint(url)

    # Save the monitoring result in SQLite
    save_monitoring_result(url, result)

    return result

@app.post("/monitor/batch")
def monitor_batch(request: MonitorBatchRequest):
    return monitor_multiple_apis(request.urls)


@app.get("/monitor/history")
def monitor_history(
    url: str,
    limit: int = Query(default=10, ge=1, le=100)
):
    history = get_monitoring_history(url, limit)

    return {
        "url": url,
        "total_records": len(history),
        "history": history
    }
