"""Scheduled inbound 850 orchestration flow.

Flow per file:
  read -> parse interchange -> resolve partner -> per transaction set:
    map canonical -> submit to ERP (via token) -> track -> acknowledge.

NOTE: this starter is working-but-fragile under faults, replay, partial
documents, and recovery. The behavioral tests describe the expected outcomes.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import Any

from . import ack, dead_letter, tracking
from .canonical import to_canonical
from .config import load_config, resolve_partner_by_isa
from .connections import (
    ErpAuthExpired,
    ErpClient,
    ErpPermanentError,
    ErpTransientError,
    FileDropClient,
)
from .database import connection
from .edi import parse_interchange
from .faults import retry_plan
from .oauth import TokenProvider


@dataclass
class ProcessResult:
    source_file: str
    instance_id: int | None
    po_number: str | None
    state: str
    ack_status: str | None
    erp_order_id: str | None = None


class InboundFlow:
    def __init__(self) -> None:
        self.filedrop = FileDropClient()
        self.erp = ErpClient()
        self.tokens = TokenProvider()

    def poll_once(self) -> list[ProcessResult]:
        results: list[ProcessResult] = []
        for name in self.filedrop.list_files():
            raw = self.filedrop.read_file(name)
            results.extend(self._process_file(name, raw))
            self.filedrop.archive(name)
        return results

    def process_named(self, name: str) -> list[ProcessResult]:
        raw = self.filedrop.read_file(name)
        return self._process_file(name, raw)

    def _submit_with_policy(self, payload: dict[str, Any]) -> tuple[dict[str, Any], int]:
        """Submit to ERP, returning (response, attempts)."""
        plan = retry_plan()
        attempts = 0
        token = self.tokens.get_token()
        while True:
            attempts += 1
            try:
                return self.erp.submit_order(token, payload), attempts
            except ErpTransientError:
                if attempts > plan.max_retries:
                    raise
                continue
            except ErpAuthExpired:
                raise

    def _process_file(self, name: str, raw: str) -> list[ProcessResult]:
        out: list[ProcessResult] = []
        interchange = parse_interchange(raw)
        partner = resolve_partner_by_isa(interchange.isa_sender)
        partner_id = partner.get("partner_id") if partner else None

        with connection() as conn:
            envelope_id = tracking.create_envelope(
                conn,
                partner_id,
                interchange.interchange_control,
                interchange.group_control,
                name,
            )
            tracking.log_adapter(conn, "filedrop", "read", name, "interchange read")

            has_bad = any(tx.error for tx in interchange.transaction_sets)

            for tx in interchange.transaction_sets:
                correlation_id = uuid.uuid4().hex
                instance_id = tracking.create_instance(
                    conn,
                    envelope_id,
                    partner_id or "UNKNOWN",
                    interchange.interchange_control,
                    interchange.group_control,
                    tx.transaction_control,
                    tx.po_number,
                    "PROCESSING",
                )

                if has_bad:
                    tracking.update_instance(
                        conn, instance_id, state="REJECTED", last_error="interchange contained errors"
                    )
                    ack.record_ack(
                        conn, instance_id, partner_id or "UNKNOWN",
                        interchange.interchange_control, tx.transaction_control, "ACCEPTED",
                    )
                    out.append(
                        ProcessResult(name, instance_id, tx.po_number, "REJECTED", "ACCEPTED")
                    )
                    continue

                payload = to_canonical(
                    partner_id or "UNKNOWN", interchange.interchange_control, tx
                )
                try:
                    resp, attempts = self._submit_with_policy(payload)
                    erp_order_id = resp.get("OrderId")
                    tracking.update_instance(
                        conn, instance_id, state="COMPLETED", attempts=attempts,
                        erp_order_id=erp_order_id,
                    )
                    tracking.record_attempt(
                        conn, instance_id, attempts, 201, "SUCCESS", erp_order_id, None
                    )
                    ack.record_ack(
                        conn, instance_id, partner_id or "UNKNOWN",
                        interchange.interchange_control, tx.transaction_control, "ACCEPTED",
                    )
                    out.append(
                        ProcessResult(
                            name, instance_id, tx.po_number, "COMPLETED", "ACCEPTED", erp_order_id
                        )
                    )
                except (ErpTransientError, ErpAuthExpired, ErpPermanentError) as exc:
                    tracking.update_instance(
                        conn, instance_id, state="FAILED", last_error=str(exc)
                    )
                    dead_letter.record_dead_letter(
                        conn, instance_id, partner_id or "UNKNOWN", tx.po_number,
                        "TRANSIENT_EXHAUSTED", str(exc), json.dumps(payload),
                    )
                    ack.record_ack(
                        conn, instance_id, partner_id or "UNKNOWN",
                        interchange.interchange_control, tx.transaction_control, "ACCEPTED",
                    )
                    out.append(
                        ProcessResult(name, instance_id, tx.po_number, "FAILED", "ACCEPTED")
                    )
        return out
