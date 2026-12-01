"""Controlled resubmission of dead-lettered work."""
from __future__ import annotations

import json

from sqlalchemy import text

from . import dead_letter, tracking
from .connections import (
    ErpAuthExpired,
    ErpClient,
    ErpPermanentError,
    ErpTransientError,
)
from .database import connection
from .oauth import TokenProvider


def resubmit_open() -> list[dict]:
    erp = ErpClient()
    tokens = TokenProvider()
    outcomes: list[dict] = []
    with connection() as conn:
        entries = dead_letter.list_open(conn)
        for entry in entries:
            payload = json.loads(entry["payload"])
            instance_id = entry["instance_id"]
            try:
                token = tokens.get_token()
                resp = erp.submit_order(token, payload)
                erp_order_id = resp.get("OrderId")
                tracking.update_instance(
                    conn, instance_id, state="COMPLETED", erp_order_id=erp_order_id
                )
                conn.execute(
                    text(
                        """INSERT INTO resubmission_attempt
                             (dead_letter_id, instance_id, outcome, detail)
                           VALUES (:d, :i, :o, :x)"""
                    ),
                    {
                        "d": entry["dead_letter_id"],
                        "i": instance_id,
                        "o": "SUCCESS",
                        "x": erp_order_id,
                    },
                )
                dead_letter.mark_resubmitted(conn, entry["dead_letter_id"])
                outcomes.append({"instance_id": instance_id, "outcome": "SUCCESS"})
            except (ErpTransientError, ErpAuthExpired, ErpPermanentError) as exc:
                conn.execute(
                    text(
                        """INSERT INTO resubmission_attempt
                             (dead_letter_id, instance_id, outcome, detail)
                           VALUES (:d, :i, :o, :x)"""
                    ),
                    {
                        "d": entry["dead_letter_id"],
                        "i": instance_id,
                        "o": "FAILED",
                        "x": str(exc),
                    },
                )
                outcomes.append({"instance_id": instance_id, "outcome": "FAILED"})
    return outcomes
