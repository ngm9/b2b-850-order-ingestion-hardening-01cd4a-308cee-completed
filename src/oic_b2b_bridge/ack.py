"""Functional acknowledgment (997-style) generation and persistence."""
from __future__ import annotations

from sqlalchemy import text


def build_ack_body(transaction_control: str, status: str) -> str:
    code = {"ACCEPTED": "A", "REJECTED": "R", "PARTIAL": "P"}.get(status, "R")
    return "~".join(
        [
            "AK1*PO",
            f"AK2*850*{transaction_control}",
            f"AK5*{code}",
            f"AK9*{code}",
        ]
    )


def record_ack(
    conn,
    instance_id: int,
    partner_id: str,
    interchange_control: str,
    transaction_control: str,
    status: str,
) -> None:
    body = build_ack_body(transaction_control, status)
    conn.execute(
        text(
            """INSERT INTO acknowledgment
                 (instance_id, partner_id, interchange_control, transaction_control, status, body)
               VALUES (:i, :p, :ic, :tc, :st, :b)"""
        ),
        {
            "i": instance_id,
            "p": partner_id,
            "ic": interchange_control,
            "tc": transaction_control,
            "st": status,
            "b": body,
        },
    )
