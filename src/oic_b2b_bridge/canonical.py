"""Map a parsed transaction set to the canonical ERP sales-order payload."""
from __future__ import annotations

from typing import Any

from .edi import TransactionSet


def to_canonical(
    partner_id: str,
    interchange_control: str,
    tx: TransactionSet,
) -> dict[str, Any]:
    order_key = f"{partner_id}:{interchange_control}:{tx.po_number}"
    return {
        "OrderKey": order_key,
        "SourcePartner": partner_id,
        "PoNumber": tx.po_number,
        "Lines": [
            {
                "LineNumber": ln.line_no,
                "ProductId": ln.product_id,
                "Quantity": ln.quantity,
                "Unit": ln.unit,
                "UnitPrice": ln.unit_price,
            }
            for ln in tx.lines
        ],
    }
