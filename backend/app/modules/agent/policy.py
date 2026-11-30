from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

RiskLevel = Literal["L0", "L1", "L2"]


@dataclass(frozen=True)
class ToolPolicy:
    risk_level: RiskLevel
    requires_plan_approval: bool
    requires_step_confirmation: bool


def decide(risk_level: str, auto_low_risk: bool = False) -> ToolPolicy:
    if risk_level == "L0":
        return ToolPolicy("L0", False, False)
    if risk_level == "L1":
        return ToolPolicy("L1", not auto_low_risk, False)
    if risk_level == "L2":
        return ToolPolicy("L2", True, True)
    raise ValueError(f"unknown risk level: {risk_level}")
