"""Dead-letter recording and inspection."""
from __future__ import annotations

from typing import Any

from sqlalchemy import text


def record_dead_letter(
    conn,
    instance_id: int,
    partner_id: str,
    po_number: str,
    category: str,
    detail: str,
    payload: str,
) -> int:
    row = conn.execute(
        text(
            """INSERT INTO dead_letter
                 (instance_id, partner_id, po_number, category, detail, payload)
               VALUES (:i, :p, :po, :c, :d, :pl)
               RETURNING dead_letter_id"""
        ),
        {
            "i": instance_id,
            "p": partner_id,
            "po": po_number,
            "c": category,
            "d": detail,
            "pl": payload,
        },
    )
    return int(row.scalar_one())


def list_open(conn) -> list[dict[str, Any]]:
    rows = conn.execute(
        text(
            """SELECT dead_letter_id, instance_id, partner_id, po_number, category, detail, payload
               FROM dead_letter WHERE resubmitted_at IS NULL ORDER BY dead_letter_id"""
        )
    ).mappings().all()
    return [dict(r) for r in rows]


def mark_resubmitted(conn, dead_letter_id: int) -> None:
    conn.execute(
        text("UPDATE dead_letter SET resubmitted_at = now() WHERE dead_letter_id = :id"),
        {"id": dead_letter_id},
    )
