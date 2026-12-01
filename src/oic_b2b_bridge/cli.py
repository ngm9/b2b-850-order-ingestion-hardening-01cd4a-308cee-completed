"""Command-line entrypoint for the OIC-inspired B2B bridge."""
from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy import text

from .config import load_config
from .database import connection
from .oauth import TokenProvider
from .orchestration import InboundFlow
from .resubmission import resubmit_open


def _smoke() -> int:
    load_config()
    with connection() as conn:
        conn.execute(text("SELECT 1"))
    # Prove token acquisition against the mock.
    TokenProvider().get_token()
    flow = InboundFlow()
    files = flow.filedrop.list_files()
    print(f"smoke ok: config loaded, db reachable, token acquired, {len(files)} inbound file(s)")
    return 0


def _process() -> int:
    flow = InboundFlow()
    results = flow.poll_once()
    for r in results:
        print(
            json.dumps(
                {
                    "file": r.source_file,
                    "po": r.po_number,
                    "state": r.state,
                    "ack": r.ack_status,
                    "erp_order_id": r.erp_order_id,
                }
            )
        )
    return 0


def _resubmit() -> int:
    for o in resubmit_open():
        print(json.dumps(o))
    return 0


def _state() -> int:
    with connection() as conn:
        rows = conn.execute(text("SELECT * FROM v_instance_support ORDER BY instance_id")).mappings().all()
        for row in rows:
            print(json.dumps({k: str(v) for k, v in dict(row).items()}))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="oic-b2b")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("smoke")
    sub.add_parser("process")
    sub.add_parser("resubmit")
    sub.add_parser("state")
    args = parser.parse_args(argv)
    if args.command == "smoke":
        return _smoke()
    if args.command == "process":
        return _process()
    if args.command == "resubmit":
        return _resubmit()
    if args.command == "state":
        return _state()
    return 1


if __name__ == "__main__":
    sys.exit(main())
