"""Mock Oracle ERP Cloud REST target with OAuth2 client-credentials.

Supports deterministic fault injection and state inspection for tests.

Fault injection (POST /control/faults):
  {
    "timeout_calls": int,   # next N sales-order calls hang -> client timeout
    "error_status": int,    # status returned for next N calls
    "error_calls": int,
    "expire_token_after": int  # issued token valid for N sales-order calls, then 401
  }

Sales orders are idempotent on the 'OrderKey' field: a repeated OrderKey
returns the original ERP order id instead of allocating a new one.
"""
from __future__ import annotations

import time
import uuid
from threading import Lock

from fastapi import FastAPI, Header, Request, Response
from fastapi.responses import JSONResponse

app = FastAPI()
_lock = Lock()

_state = {
    "orders": {},            # order_key -> erp_order_id
    "order_seq": 5000,
    "tokens": {},            # token -> remaining_valid_calls (None = unlimited)
    "faults": {
        "timeout_calls": 0,
        "error_status": 0,
        "error_calls": 0,
        "expire_token_after": 0,
    },
    "call_count": 0,
}


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/control/reset")
def reset() -> dict:
    with _lock:
        _state["orders"] = {}
        _state["order_seq"] = 5000
        _state["tokens"] = {}
        _state["faults"] = {
            "timeout_calls": 0,
            "error_status": 0,
            "error_calls": 0,
            "expire_token_after": 0,
        }
        _state["call_count"] = 0
    return {"status": "reset"}


@app.post("/control/faults")
async def set_faults(request: Request) -> dict:
    body = await request.json()
    with _lock:
        for k in ("timeout_calls", "error_status", "error_calls", "expire_token_after"):
            if k in body:
                _state["faults"][k] = int(body[k])
    return {"status": "faults_set", "faults": _state["faults"]}


@app.get("/control/state")
def inspect() -> dict:
    with _lock:
        return {
            "order_count": len(_state["orders"]),
            "orders": _state["orders"],
            "call_count": _state["call_count"],
        }


@app.post("/oauth2/token")
async def token(request: Request) -> JSONResponse:
    # Accept form or json client-credentials; do not strictly validate secret.
    with _lock:
        tok = "tok-" + uuid.uuid4().hex[:16]
        expire_after = _state["faults"]["expire_token_after"]
        _state["tokens"][tok] = expire_after if expire_after > 0 else None
    return JSONResponse(
        {"access_token": tok, "token_type": "Bearer", "expires_in": 3600}
    )


@app.post("/fscmRestApi/resources/salesOrders")
async def create_sales_order(
    request: Request, authorization: str | None = Header(default=None)
) -> Response:
    body = await request.json()
    with _lock:
        _state["call_count"] += 1

        # Timeout injection.
        if _state["faults"]["timeout_calls"] > 0:
            _state["faults"]["timeout_calls"] -= 1
            # Simulate a hang longer than typical client timeout.
            time.sleep(8)
            return JSONResponse({"error": "timeout-sim"}, status_code=504)

        # Generic error injection.
        if _state["faults"]["error_calls"] > 0 and _state["faults"]["error_status"]:
            _state["faults"]["error_calls"] -= 1
            return JSONResponse(
                {"error": "injected"}, status_code=_state["faults"]["error_status"]
            )

        # Token validation / expiry.
        tok = (authorization or "").replace("Bearer ", "").strip()
        if tok not in _state["tokens"]:
            return JSONResponse({"error": "invalid_token"}, status_code=401)
        remaining = _state["tokens"][tok]
        if remaining is not None:
            if remaining <= 0:
                return JSONResponse({"error": "token_expired"}, status_code=401)
            _state["tokens"][tok] = remaining - 1

        # Business validation.
        order_key = body.get("OrderKey")
        if not order_key:
            return JSONResponse({"error": "missing OrderKey"}, status_code=422)
        if not body.get("Lines"):
            return JSONResponse({"error": "no lines"}, status_code=422)

        # Idempotent on OrderKey.
        if order_key in _state["orders"]:
            return JSONResponse(
                {"OrderId": _state["orders"][order_key], "Duplicate": True},
                status_code=200,
            )
        _state["order_seq"] += 1
        erp_id = f"ERP-{_state['order_seq']}"
        _state["orders"][order_key] = erp_id
        return JSONResponse({"OrderId": erp_id, "Duplicate": False}, status_code=201)
