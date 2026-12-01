"""OAuth2 client-credentials token handling against the ERP mock."""
from __future__ import annotations

import httpx

from .config import load_config


class TokenProvider:
    """Caches an access token for the ERP target."""

    def __init__(self) -> None:
        erp = load_config().erp_cloud
        self._base = erp.get("base_url", "http://localhost:8081")
        self._token_path = erp.get("token_endpoint", "/oauth2/token")
        self._client_id = erp.get("client_id", "")
        self._client_secret = erp.get("client_secret", "")
        self._scope = erp.get("scope", "")
        self._cached: str | None = None

    def _request_token(self) -> str:
        resp = httpx.post(
            f"{self._base}{self._token_path}",
            data={
                "grant_type": "client_credentials",
                "client_id": self._client_id,
                "client_secret": self._client_secret,
                "scope": self._scope,
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()["access_token"]

    def get_token(self) -> str:
        if self._cached is None:
            self._cached = self._request_token()
        return self._cached

    def invalidate(self) -> None:
        self._cached = None
