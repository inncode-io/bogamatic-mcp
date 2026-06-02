"""Thin HTTP client for the Bogamatic API."""

from __future__ import annotations

import os

import requests

API_BASE_URL = os.getenv("BOGAMATIC_API_URL", "https://bogamatic-api.inncode.io")


def _creds() -> dict[str, str]:
    username = os.getenv("SAC_USERNAME", "")
    password = os.getenv("SAC_PASSWORD", "")
    if not username or not password:
        raise ValueError("SAC_USERNAME and SAC_PASSWORD environment variables must be set.")
    return {"matricula": username, "password": password}


def post(path: str, data: dict | None = None, timeout: int = 30) -> dict:
    body = {**_creds(), **(data or {})}
    resp = requests.post(f"{API_BASE_URL}{path}", json=body, timeout=timeout)
    resp.raise_for_status()
    return resp.json()
