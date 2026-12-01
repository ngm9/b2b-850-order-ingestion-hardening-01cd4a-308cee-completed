"""Integration instance and adapter-attempt tracking."""
from __future__ import annotations

from typing import Any

from sqlalchemy import text


def create_envelope(conn, partner_id: str | None, interchange: str, group: str, source_file: str) -> int:
    row = conn.execute(
        text(
            """INSERT INTO document_envelope
                 (partner_id, interchange_control, group_control, source_file)
               VALUES (:p, :i, :g, :s) RETURNING envelope_id"""
        ),
        {"p": partner_id, "i": interchange, "g": group, "s": source_file},
    )
    return int(row.scalar_one())


def find_instance(conn, partner_id: str, interchange: str, po_number: str) -> dict[str, Any] | None:
    row = conn.execute(
        text(
            """SELECT instance_id, state, erp_order_id, attempts
               FROM integration_instance
               WHERE partner_id = :p AND po_number = :po
               ORDER BY instance_id DESC LIMIT 1"""
        ),
        {"p": partner_id, "po": po_number},
    ).mappings().first()
    return dict(row) if row else None


def create_instance(
    conn,
    envelope_id: int,
    partner_id: str,
    interchange: str,
    group: str,
    transaction: str,
    po_number: str,
    state: str,
) -> int:
    row = conn.execute(
        text(
            """INSERT INTO integration_instance
                 (envelope_id, partner_id, interchange_control, group_control,
                  transaction_control, po_number, state, attempts)
               VALUES (:e, :p, :i, :g, :t, :po, :st, 0)
               RETURNING instance_id"""
        ),
        {
            "e": envelope_id,
            "p": partner_id,
            "i": interchange,
            "g": group,
            "t": transaction,
            "po": po_number,
            "st": state,
        },
    )
    return int(row.scalar_one())


def update_instance(
    conn,
    instance_id: int,
    *,
    state: str | None = None,
    attempts: int | None = None,
    erp_order_id: str | None = None,
    last_error: str | None = None,
) -> None:
    sets = ["updated_at = now()"]
    params: dict[str, Any] = {"id": instance_id}
    if state is not None:
        sets.append("state = :state")
        params["state"] = state
    if attempts is not None:
        sets.append("attempts = :attempts")
        params["attempts"] = attempts
    if erp_order_id is not None:
        sets.append("erp_order_id = :erp")
        params["erp"] = erp_order_id
    if last_error is not None:
        sets.append("last_error = :err")
        params["err"] = last_error
    conn.execute(
        text(f"UPDATE integration_instance SET {', '.join(sets)} WHERE instance_id = :id"),
        params,
    )


def record_attempt(
    conn,
    instance_id: int,
    attempt_no: int,
    http_status: int | None,
    outcome: str,
    erp_order_id: str | None,
    detail: str | None,
) -> None:
    conn.execute(
        text(
            """INSERT INTO erp_submission_attempt
                 (instance_id, attempt_no, http_status, outcome, erp_order_id, detail)
               VALUES (:i, :n, :s, :o, :e, :d)"""
        ),
        {
            "i": instance_id,
            "n": attempt_no,
            "s": http_status,
            "o": outcome,
            "e": erp_order_id,
            "d": detail,
        },
    )


def log_adapter(conn, adapter: str, operation: str, reference: str, detail: str) -> None:
    conn.execute(
        text(
            """INSERT INTO adapter_log (adapter, operation, reference, detail)
               VALUES (:a, :o, :r, :d)"""
        ),
        {"a": adapter, "o": operation, "r": reference, "d": detail},
    )
