"""Checks for traceability, dead-letter, and safe resubmission."""
from __future__ import annotations

from sqlalchemy import text

from oic_b2b_bridge.database import connection
from oic_b2b_bridge.orchestration import InboundFlow
from oic_b2b_bridge.resubmission import resubmit_open

from tests.conftest import erp_state, read_fixture, set_faults


def _business_ids(conn) -> list[dict]:
    rows = conn.execute(text(
        "SELECT correlation_id, partner_id, interchange_control, transaction_control, po_number "
        "FROM integration_instance"
    )).mappings().all()
    return [dict(r) for r in rows]


def test_instances_carry_full_business_identifiers() -> None:
    flow = InboundFlow()
    raw = read_fixture("acme_po_1001.edi")
    flow._process_file("acme_po_1001.edi", raw)
    with connection() as conn:
        ids = _business_ids(conn)
    assert ids, "expected at least one tracked instance"
    for row in ids:
        assert row["correlation_id"], "correlation id must be recorded"
        assert row["partner_id"] and row["partner_id"] != "UNKNOWN"
        assert row["interchange_control"]
        assert row["po_number"]


def test_exhausted_failure_is_dead_lettered_then_resubmittable() -> None:
    flow = InboundFlow()
    # Fail enough transient calls to exhaust any reasonable retry budget.
    set_faults(error_status=503, error_calls=50)
    raw = read_fixture("acme_po_1001.edi")
    results = flow._process_file("acme_po_1001.edi", raw)
    assert results[0].state in ("FAILED",)
    assert results[0].ack_status != "ACCEPTED"

    with connection() as conn:
        open_dl = conn.execute(text("SELECT count(*) FROM v_open_dead_letter")).scalar_one()
    assert open_dl == 1

    # Downstream recovers; resubmission should succeed and not duplicate orders.
    set_faults(error_status=0, error_calls=0)
    outcomes = resubmit_open()
    assert outcomes and outcomes[0]["outcome"] == "SUCCESS"
    assert erp_state()["order_count"] == 1

    with connection() as conn:
        open_dl_after = conn.execute(text("SELECT count(*) FROM v_open_dead_letter")).scalar_one()
    assert open_dl_after == 0
