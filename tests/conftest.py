"""Pytest fixtures: reset mocks and database; provide helpers."""
from __future__ import annotations

import os
import time

import httpx
import pytest
from sqlalchemy import text

os.environ.setdefault("OIC_TASK_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

ERP_BASE = "http://localhost:8081"
FILEDROP_BASE = "http://localhost:8082"

from oic_b2b_bridge.database import connection  # noqa: E402


def _wait(url: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url, timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise RuntimeError(f"service not ready: {url}")


@pytest.fixture(scope="session", autouse=True)
def _services_ready() -> None:
    _wait(f"{ERP_BASE}/health")
    _wait(f"{FILEDROP_BASE}/health")


@pytest.fixture(autouse=True)
def _reset_state() -> None:
    httpx.post(f"{ERP_BASE}/control/reset", timeout=5)
    httpx.post(f"{ERP_BASE}/control/faults", json={}, timeout=5)
    with connection() as conn:
        conn.execute(text(
            "TRUNCATE resubmission_attempt, dead_letter, acknowledgment, "
            "erp_submission_attempt, integration_instance, document_envelope, adapter_log "
            "RESTART IDENTITY CASCADE"
        ))
    yield


def set_faults(**kwargs) -> None:
    httpx.post(f"{ERP_BASE}/control/faults", json=kwargs, timeout=5)


def erp_state() -> dict:
    return httpx.get(f"{ERP_BASE}/control/state", timeout=5).json()


def read_fixture(name: str) -> str:
    root = os.environ["OIC_TASK_ROOT"]
    with open(os.path.join(root, "data", "inbound", name), "r", encoding="utf-8") as fh:
        return fh.read()
