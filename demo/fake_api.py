"""A small API that misbehaves on request, for showing the alerts live.

Run:  uvicorn demo.fake_api:app --port 9000

Monitor http://localhost:9000/service, then change how it behaves by opening
one of these in the browser:
    http://localhost:9000/mode/ok       answers 200 quickly
    http://localhost:9000/mode/slow     answers 200 after 2 seconds
    http://localhost:9000/mode/down     answers 503
    http://localhost:9000/mode/flaky    fails about 4 times in 10
"""

import random
import time
from typing import Literal

from fastapi import FastAPI, Response

app = FastAPI()
state = {"mode": "ok"}


@app.get("/mode/{mode}")
def set_mode(mode: Literal["ok", "slow", "down", "flaky"]):
    state["mode"] = mode
    return state


@app.get("/service")
def service(response: Response):
    mode = state["mode"]
    if mode == "slow":
        time.sleep(2)
    if mode == "down" or (mode == "flaky" and random.random() < 0.4):
        response.status_code = 503
    return {"mode": mode}
