"""Load and validate OIC-inspired YAML configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import yaml

_ROOT = os.environ.get("OIC_TASK_ROOT", os.getcwd())


def _read_yaml(rel: str) -> dict[str, Any]:
    path = os.path.join(_ROOT, rel)
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


@dataclass(frozen=True)
class AppConfig:
    partners: dict[str, Any]
    filedrop: dict[str, Any]
    erp_cloud: dict[str, Any]
    fault_policy: dict[str, Any]
    tracking_fields: dict[str, Any]
    resubmission: dict[str, Any]


@lru_cache(maxsize=1)
def load_config() -> AppConfig:
    partners = _read_yaml("b2b/trading_partners.yaml").get("partners", {})
    filedrop = _read_yaml("connections/filedrop.yaml").get("filedrop", {})
    erp_cloud = _read_yaml("connections/erp_cloud.yaml").get("erp_cloud", {})
    fault_policy = _read_yaml("orchestration/fault_policies.yaml").get("fault_policy", {})
    tracking = _read_yaml("orchestration/tracking_fields.yaml").get("tracking_fields", {})
    resubmission = _read_yaml("orchestration/resubmission.yaml").get("resubmission", {})
    return AppConfig(
        partners=partners,
        filedrop=filedrop,
        erp_cloud=erp_cloud,
        fault_policy=fault_policy,
        tracking_fields=tracking,
        resubmission=resubmission,
    )


def resolve_partner_by_isa(isa_sender: str) -> dict[str, Any] | None:
    cfg = load_config()
    key = isa_sender.strip()
    return cfg.partners.get(key)
