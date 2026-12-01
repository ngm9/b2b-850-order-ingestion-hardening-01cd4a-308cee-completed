"""Behavioral checks under replay and injected target faults."""
from __future__ import annotations

from sqlalchemy import text

from oic_b2b_bridge.database import connection
from oic_b2b_bridge.orchestration import InboundFlow

from tests.conftest import erp_state, read_fixture, set_faults


def test_redelivered_interchange_creates_no_duplicate_order() -> None:
    flow = InboundFlow()
    raw = read_fixture("acme_po_1001.edi")
    replay = read_fixture("acme_po_1001_replay.edi")

    first = flow._process_file("acme_po_1001.edi", raw)
    assert first[0].state == "COMPLETED"

    second = flow._process_file("acme_po_1001_replay.edi", replay)
    # Re-delivery of the same business order must not create a new ERP order.
    assert second[0].state in ("DUPLICATE", "COMPLETED")
    assert erp_state()["order_count"] == 1


def test_partial_document_isolates_bad_transaction_set() -> None:
    flow = InboundFlow()
    raw = read_fixture("northwind_po_2207.edi")
    results = flow._process_file("northwind_po_2207.edi", raw)

    states = {r.po_number: r.state for r in results}
    acks = {r.po_number: r.ack_status for r in results}

    # The valid transaction set must flow to the target.
    assert states.get("PO-2207") == "COMPLETED"
    assert acks.get("PO-2207") == "ACCEPTED"

    # The malformed transaction set must not be acknowledged as accepted.
    assert states.get("PO-2208") in ("REJECTED", "FAILED")
    assert acks.get("PO-2208") != "ACCEPTED"

    # Exactly one good order reached the ERP target.
    assert erp_state()["order_count"] == 1


def test_transient_outage_mid_run_recovers_without_loss() -> None:
    flow = InboundFlow()
    # First two sales-order calls fail transiently, then recover.
    set_faults(error_status=503, error_calls=2)
    raw = read_fixture("acme_po_1001.edi")
    results = flow._process_file("acme_po_1001.edi", raw)

    assert results[0].state == "COMPLETED"
    assert results[0].ack_status == "ACCEPTED"
    assert erp_state()["order_count"] == 1


def test_token_expiry_mid_run_is_refreshed_and_order_not_lost() -> None:
    flow = InboundFlow()
    # Token becomes invalid after 0 sales-order calls -> first call sees 401.
    set_faults(expire_token_after=0)
    raw = read_fixture("acme_po_1001.edi")
    results = flow._process_file("acme_po_1001.edi", raw)

    assert results[0].state == "COMPLETED"
    assert erp_state()["order_count"] == 1
