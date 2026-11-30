from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Any

from langgraph.graph import END, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.ops.state import OpsState
from app.modules.agent.evidence import validate_diagnosis
from app.modules.agent.models import AgentRun, AgentStep
from app.modules.agent.policy import decide
from app.modules.approval.models import IncidentMemory
from app.modules.incident.models import Evidence
from app.tools.context import ToolContext
from app.tools.ops_tools import GetIncidentInput, build_registry

DEFAULT_ALLOWED_TABLES = {
    "dws_project_monthly",
    "dwd_project",
    "ods_payment",
    "fact_payment",
    "fact_settlement",
    "fact_cost",
}


class MockOpsLLM:
    """Deterministic diagnosis/plan used by tests and offline demos."""

    def diagnose(self, state: OpsState) -> dict[str, Any]:
        incident = state.get("incident", {})
        evidence_ids = state.get("evidence_ids", [])
        return {
            "statement": f"{incident.get('title', '数据链路异常')}：上游任务未完成导致下游数据缺失",
            "confidence": "high",
            "evidence_ids": evidence_ids[:1],
            "is_hypothesis": False,
        }

    def plan(self, state: OpsState) -> dict[str, Any]:
        incident = state.get("incident", {})
        source_id = incident.get("source_id", "payment_ingestion")
        return {
            "summary": "重跑采集任务并刷新下游指标",
            "root_cause_statement": (state.get("root_cause") or {}).get("statement", ""),
            "steps": [
                {
                    "index": 1,
                    "description": "重跑失败的回款采集任务",
                    "tool_name": "rerun_job",
                    "arguments": {"workflow_id": source_id},
                    "risk_level": "L1",
                    "expected_duration_s": 60,
                    "rollback": "无需回滚",
                    "verification": "任务状态为 succeeded",
                    "requires_confirm": False,
                },
                {
                    "index": 2,
                    "description": "刷新回款率指标",
                    "tool_name": "refresh_metric",
                    "arguments": {"metric_code": "collection_rate"},
                    "risk_level": "L1",
                    "expected_duration_s": 30,
                    "rollback": "重新计算指标",
                    "verification": "指标恢复至基线区间",
                    "requires_confirm": False,
                },
            ],
            "overall_risk": "L1",
            "approval_required": True,
            "verification_criteria": ["任务状态 succeeded", "指标恢复至基线区间"],
            "rollback_plan": "无需回滚",
        }


class OpsAgentRuntime:
    def __init__(
        self,
        db: Session,
        run: AgentRun,
        registry: Any = None,
        llm: MockOpsLLM | None = None,
    ) -> None:
        self.db = db
        self.run = run
        self.registry = registry or build_registry()
        self.llm = llm or MockOpsLLM()
        self.step_index = 0

    def _record(self, node: str, state: OpsState, output: dict[str, Any]) -> None:
        self.step_index += 1
        now = datetime.now(UTC)
        self.db.add(
            AgentStep(
                run_id=self.run.id,
                step_index=self.step_index,
                node=node,
                status="succeeded",
                input={
                    "incident_id": state.get("incident_id"),
                    "evidence_ids": state.get("evidence_ids", []),
                },
                output=output,
                started_at=now,
                finished_at=now,
            )
        )
        self.run.stage = node
        self.db.commit()

    def triage(self, state: OpsState) -> OpsState:
        state["status"] = "diagnosing"
        self._record("triage", state, {"incident": state.get("incident", {})})
        return state

    def collect_evidence(self, state: OpsState) -> OpsState:
        context = ToolContext(
            db=self.db,
            allowed_tables=DEFAULT_ALLOWED_TABLES,
            run_id=state.get("run_id"),
        )
        result = self.registry.get("get_incident").handler(
            GetIncidentInput(incident_id=state["incident_id"]), context
        )
        evidence = Evidence(
            incident_id=uuid.UUID(state["incident_id"]),
            run_id=uuid.UUID(state["run_id"]),
            type="incident",
            source="incidents",
            locator=state["incident_id"],
            excerpt=json.dumps(result, ensure_ascii=False),
            confidence=1.0,
        )
        self.db.add(evidence)
        self.db.commit()
        self.db.refresh(evidence)
        evidence_ids = [str(evidence.id)]

        title = str(state.get("incident", {}).get("title", ""))
        if title:
            memories = list(
                self.db.scalars(
                    select(IncidentMemory)
                    .order_by(IncidentMemory.created_at.desc())
                    .limit(50)
                )
            )
            for memory in memories:
                overlap = len(set(title) & set(memory.symptom))
                if memory.symptom == title or overlap >= max(3, len(set(title)) // 2):
                    memory_evidence = Evidence(
                        incident_id=uuid.UUID(state["incident_id"]),
                        run_id=uuid.UUID(state["run_id"]),
                        type="memory",
                        source="incident_memories",
                        locator=str(memory.id),
                        excerpt=json.dumps(
                            {
                                "symptom": memory.symptom,
                                "root_cause": memory.root_cause,
                            },
                            ensure_ascii=False,
                        ),
                        confidence=0.8,
                    )
                    self.db.add(memory_evidence)
                    self.db.commit()
                    self.db.refresh(memory_evidence)
                    evidence_ids.append(str(memory_evidence.id))
                    break

        state["evidence_ids"] = evidence_ids
        self._record(
            "collect_evidence",
            state,
            {"evidence_ids": evidence_ids, "tool_result": result},
        )
        return state

    def hypothesize(self, state: OpsState) -> OpsState:
        root_cause = self.llm.diagnose(state)
        validate_diagnosis(root_cause, set(state.get("evidence_ids", [])))
        state["root_cause"] = root_cause
        self._record("hypothesize", state, {"root_cause": root_cause})
        return state

    def verify_hypothesis(self, state: OpsState) -> OpsState:
        root_cause = state.get("root_cause") or {}
        if not root_cause.get("is_hypothesis") and not root_cause.get("evidence_ids"):
            state["status"] = "failed"
            state["error"] = "证据不足"
        else:
            state["status"] = "diagnosed"
        self._record("verify_hypothesis", state, {"status": state["status"]})
        return state

    def build_plan(self, state: OpsState) -> OpsState:
        plan = self.llm.plan(state)
        state["plan"] = plan
        self._record("build_plan", state, {"plan": plan})
        return state

    def risk_review(self, state: OpsState) -> OpsState:
        review: dict[str, Any] = {"steps": []}
        for step in (state.get("plan") or {}).get("steps", []):
            policy = decide(step.get("risk_level", "L1"), auto_low_risk=False)
            review["steps"].append(
                {
                    "index": step.get("index"),
                    "risk_level": step.get("risk_level"),
                    "requires_plan_approval": policy.requires_plan_approval,
                    "requires_step_confirmation": policy.requires_step_confirmation,
                }
            )
        state["risk_review"] = review
        state["status"] = "awaiting_approval"
        self._record("risk_review", state, {"risk_review": review})
        return state

    def await_approval(self, state: OpsState) -> OpsState:
        state["status"] = "awaiting_approval"
        self._record("await_approval", state, {"status": state["status"]})
        return state


def build_graph(runtime: OpsAgentRuntime) -> Any:
    graph = StateGraph(OpsState)
    graph.add_node("triage", runtime.triage)
    graph.add_node("collect_evidence", runtime.collect_evidence)
    graph.add_node("hypothesize", runtime.hypothesize)
    graph.add_node("verify_hypothesis", runtime.verify_hypothesis)
    graph.add_node("build_plan", runtime.build_plan)
    graph.add_node("risk_review", runtime.risk_review)
    graph.add_node("await_approval", runtime.await_approval)
    graph.set_entry_point("triage")
    graph.add_edge("triage", "collect_evidence")
    graph.add_edge("collect_evidence", "hypothesize")
    graph.add_edge("hypothesize", "verify_hypothesis")
    graph.add_edge("verify_hypothesis", "build_plan")
    graph.add_edge("build_plan", "risk_review")
    graph.add_edge("risk_review", "await_approval")
    graph.add_edge("await_approval", END)
    return graph.compile()
