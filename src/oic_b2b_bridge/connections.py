"""Adapter-like connection clients for file-drop and ERP target."""
from __future__ import annotations

from typing import Any

import httpx

from .config import load_config


class FileDropClient:
    def __init__(self) -> None:
        self._base = load_config().filedrop.get("base_url", "http://localhost:8082")

    def list_files(self) -> list[str]:
        resp = httpx.get(f"{self._base}/files", timeout=10)
        resp.raise_for_status()
        return resp.json().get("files", [])

    def read_file(self, name: str) -> str:
        resp = httpx.get(f"{self._base}/files/{name}", timeout=10)
        resp.raise_for_status()
        return resp.text

    def archive(self, name: str) -> None:
        httpx.post(f"{self._base}/files/{name}/archive", timeout=10)


class ErpTransientError(Exception):
    """Recoverable downstream fault (timeout / 5xx / auth expiry)."""


class ErpPermanentError(Exception):
    """Non-recoverable business/validation fault."""


class ErpAuthExpired(Exception):
    """Target rejected the current token."""


class ErpClient:
    def __init__(self) -> None:
        erp = load_config().erp_cloud
        self._base = erp.get("base_url", "http://localhost:8081")
        self._so_path = erp.get(
            "sales_order_endpoint", "/fscmRestApi/resources/salesOrders"
        )
        self._timeout = float(erp.get("request_timeout_seconds", 5))

    def submit_order(self, token: str, payload: dict[str, Any]) -> dict[str, Any]:
        url = f"{self._base}{self._so_path}"
        headers = {"Authorization": f"Bearer {token}"}
        try:
            resp = httpx.post(url, json=payload, headers=headers, timeout=self._timeout)
        except httpx.TimeoutException as exc:
            raise ErpTransientError(f"timeout: {exc}") from exc
        except httpx.HTTPError as exc:
            raise ErpTransientError(f"transport: {exc}") from exc

        if resp.status_code in (200, 201):
            return resp.json()
        if resp.status_code == 401:
            raise ErpAuthExpired("token rejected")
        if resp.status_code in (500, 502, 503, 504):
            raise ErpTransientError(f"status {resp.status_code}")
        raise ErpPermanentError(f"status {resp.status_code}: {resp.text}")
