"""Bounded X12 850 parser.

Parses a practical subset: ISA/GS envelope + one or more ST..SE transaction
sets, each with BEG (PO number) and PO1 line items. Each transaction set is
returned independently so callers can process them one at a time.
"""
from __future__ import annotations

from dataclasses import dataclass, field


class EdiError(ValueError):
    """Raised for malformed structure within a transaction set."""


@dataclass
class EdiLine:
    line_no: str
    quantity: float
    unit: str
    unit_price: float
    product_id: str


@dataclass
class TransactionSet:
    transaction_control: str
    po_number: str
    lines: list[EdiLine] = field(default_factory=list)
    error: str | None = None


@dataclass
class Interchange:
    isa_sender: str
    interchange_control: str
    group_control: str
    transaction_sets: list[TransactionSet] = field(default_factory=list)


def _split_segments(raw: str) -> list[list[str]]:
    segs = [s for s in raw.strip().split("~") if s.strip()]
    return [seg.split("*") for seg in segs]


def parse_interchange(raw: str) -> Interchange:
    segments = _split_segments(raw)
    isa_sender = ""
    interchange_control = ""
    group_control = ""
    tx_sets: list[TransactionSet] = []

    current: TransactionSet | None = None
    for elems in segments:
        tag = elems[0].strip()
        if tag == "ISA":
            isa_sender = elems[6] if len(elems) > 6 else ""
            interchange_control = elems[13].strip() if len(elems) > 13 else ""
        elif tag == "GS":
            group_control = elems[6].strip() if len(elems) > 6 else ""
        elif tag == "ST":
            current = TransactionSet(
                transaction_control=elems[2].strip() if len(elems) > 2 else "",
                po_number="",
            )
        elif tag == "BEG" and current is not None:
            if len(elems) > 3:
                current.po_number = elems[3].strip()
        elif tag == "PO1" and current is not None:
            try:
                if len(elems) < 7:
                    raise EdiError("malformed PO1 segment")
                line = EdiLine(
                    line_no=elems[1].strip(),
                    quantity=float(elems[2]),
                    unit=elems[3].strip(),
                    unit_price=float(elems[4]),
                    product_id=elems[6].strip(),
                )
                current.lines.append(line)
            except (ValueError, EdiError) as exc:
                current.error = f"line parse error: {exc}"
        elif tag == "SE" and current is not None:
            if not current.po_number and current.error is None:
                current.error = "missing PO number"
            if not current.lines and current.error is None:
                current.error = "no line items"
            tx_sets.append(current)
            current = None

    return Interchange(
        isa_sender=isa_sender,
        interchange_control=interchange_control,
        group_control=group_control,
        transaction_sets=tx_sets,
    )
