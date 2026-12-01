"""OIC-inspired fault policy evaluation."""
from __future__ import annotations

from dataclasses import dataclass

from .config import load_config


@dataclass(frozen=True)
class RetryPlan:
    max_retries: int
    backoff_base_seconds: float
    backoff_multiplier: float


def retry_plan() -> RetryPlan:
    fp = load_config().fault_policy.get("transient", {})
    return RetryPlan(
        max_retries=int(fp.get("max_retries", 3)),
        backoff_base_seconds=float(fp.get("backoff_base_seconds", 0.05)),
        backoff_multiplier=float(fp.get("backoff_multiplier", 2.0)),
    )


def backoff_seconds(plan: RetryPlan, attempt: int) -> float:
    return plan.backoff_base_seconds * (plan.backoff_multiplier ** max(0, attempt - 1))


def dead_letter_category(kind: str) -> str:
    dl = load_config().fault_policy.get("dead_letter", {})
    mapping = {
        "transient_exhausted": dl.get("category_transient_exhausted", "TRANSIENT_EXHAUSTED"),
        "permanent": dl.get("category_permanent", "PERMANENT"),
        "validation": dl.get("category_validation", "VALIDATION"),
    }
    return mapping.get(kind, "PERMANENT")
