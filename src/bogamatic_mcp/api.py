"""Thin HTTP client for the Bogamatic API."""

from __future__ import annotations

import os

import requests

API_BASE_URL = os.getenv("BOGAMATIC_API_URL", "https://bogamatic-api.inncode.io")


_CONFIG_HINT = (
    "Para arreglarlo: abrí Claude Desktop → Settings/Configuración → "
    "Developer/Desarrollador → Edit Config/Editar configuración. "
    "Agregá la variable dentro del bloque `env` del servidor `bogamatic-sac` y "
    "reiniciá Claude Desktop."
)


def _require_env(name: str, description: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Falta la variable `{name}` ({description}) en tu configuración de Claude Desktop. "
            f"{_CONFIG_HINT}"
        )
    return value


def _creds() -> dict[str, str]:
    matricula = _require_env("SAC_MATRICULA", "tu matrícula, formato `1-XXXXX`")
    username = _require_env(
        "SAC_USERNAME",
        "tu usuario para ingresar al SAC (puede ser tu CUIT o tu matrícula)",
    )
    password = _require_env("SAC_PASSWORD", "tu contraseña del SAC")
    return {"matricula": matricula, "username": username, "password": password}


def post(path: str, data: dict | None = None, timeout: int = 30) -> dict:
    body = {**_creds(), **(data or {})}
    resp = requests.post(f"{API_BASE_URL}{path}", json=body, timeout=timeout)
    resp.raise_for_status()
    return resp.json()
