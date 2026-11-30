import pytest

from app.integrations.sql_guard import SqlGuardError
from app.modules.agent.policy import decide
from app.tools.context import ToolContext
from app.tools.ops_tools import RunReadonlySqlInput, build_registry


def test_l2_requires_plan_and_step_confirmation():
    decision = decide("L2")
    assert decision.requires_plan_approval is True
    assert decision.requires_step_confirmation is True


def test_l1_auto_when_low_risk_policy_enabled():
    assert decide("L1", auto_low_risk=True).requires_plan_approval is False
    assert decide("L1", auto_low_risk=False).requires_plan_approval is True


def test_registry_contains_risk_tiers():
    registry = build_registry()
    assert registry.get("run_readonly_sql").risk_level == "L0"
    assert registry.get("rerun_job").risk_level == "L1"
    assert registry.get("rebuild_partition").risk_level == "L2"


def test_readonly_sql_tool_rejects_ddl():
    registry = build_registry()
    spec = registry.get("run_readonly_sql")
    context = ToolContext(db=None, allowed_tables={"dwd_project"})
    with pytest.raises(SqlGuardError):
        spec.handler(RunReadonlySqlInput(sql="DROP TABLE dwd_project"), context)
