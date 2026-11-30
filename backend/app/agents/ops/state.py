from __future__ import annotations

from typing import Any, TypedDict


class OpsState(TypedDict, total=False):
    incident_id: str
    run_id: str
    incident: dict[str, Any]
    evidence_ids: list[str]
    root_cause: dict[str, Any]
    plan: dict[str, Any]
    risk_review: dict[str, Any]
    status: str
    error: str | None
