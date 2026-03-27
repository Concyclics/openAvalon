from __future__ import annotations

import os
from typing import Any

import requests


API_BASE = os.getenv("OPENAVALON_API_BASE", "http://localhost:8010")


def get(path: str) -> Any:
    response = requests.get(f"{API_BASE}{path}", timeout=10)
    response.raise_for_status()
    return response.json()


def post(path: str, payload: dict) -> Any:
    response = requests.post(f"{API_BASE}{path}", json=payload, timeout=10)
    response.raise_for_status()
    return response.json()
