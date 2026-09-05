from __future__ import annotations

import json
import os
from urllib.request import Request, urlopen


API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


def post_json(path: str, payload: dict) -> dict:
    # Send JSON input from the Streamlit UI to the FastAPI backend.
    request = Request(
        f"{API_BASE_URL}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))


def get_json(path: str) -> dict | list:
    # Read JSON output from a FastAPI GET endpoint.
    with urlopen(f"{API_BASE_URL}{path}", timeout=60) as response:
        return json.loads(response.read().decode("utf-8"))
