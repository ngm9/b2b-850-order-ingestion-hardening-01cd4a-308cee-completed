"""Smoke-level checks that the stack is wired and runnable."""
from __future__ import annotations

from sqlalchemy import text

from oic_b2b_bridge.config import load_config
from oic_b2b_bridge.database import connection
from oic_b2b_bridge.oauth import TokenProvider
from oic_b2b_bridge.orchestration import InboundFlow

from tests.conftest import read_fixture


def test_config_loads() -> None:
    cfg = load_config()
    assert "ACMEHOSP" in cfg.partners
    assert cfg.erp_cloud.get("base_url")


def test_database_reachable() -> None:
    with connection() as conn:
        assert conn.execute(text("SELECT 1")).scalar_one() == 1


def test_token_acquired() -> None:
    assert TokenProvider().get_token().startswith("tok-")


def test_single_clean_order_completes() -> None:
    flow = InboundFlow()
    raw = read_fixture("acme_po_1001.edi")
    results = flow._process_file("acme_po_1001.edi", raw)
    assert len(results) == 1
    assert results[0].state == "COMPLETED"
    assert results[0].erp_order_id is not None
