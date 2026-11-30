# DataPivot M2 Operations Autonomy Agent Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the complete, approval-gated data-operations autonomy chain: platform alert/fault injection → automatic read-only diagnosis with mandatory evidence → remediation plan → human approval → guarded execution → verification → postmortem → memory.

**Architecture:** Add `incident`, `agent`, and `approval` domain modules plus a `tools/` registry over existing catalog/warehouse/governance/metrics/services. Persist incidents, agent runs/steps, tool calls, evidence, approvals, plans, verifications, postmortems and incident memories in PostgreSQL. Use LangGraph for the state machine with PostgreSQL checkpoints, SSE for live trace, and a policy engine enforcing L0/L1/L2 risk tiers.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, LangGraph, Pydantic 2, sqlglot, httpx; React 19, Ant Design 5, React Flow.

**Spec:** `docs/agent-design.md` §4–§16, `docs/requirements.md` §5.7–5.8, `docs/data-model.md` §7.8–7.9, `.taskmaster/tasks/tasks.json` tasks 17–20.

## Global Constraints

- L0 tools auto-execute; L1 writes execute only under `auto_low_risk` policy or plan approval; L2 writes require plan approval plus per-step confirmation.
- Every non-hypothesis root-cause conclusion must cite at least one existing evidence ID; the server rejects unsupported conclusions.
- Agent never gets shell access, arbitrary HTTP, or change-class tools (DDL/ETL/metric/API edits).
- All tool calls carry an idempotency key `hash(run_id, step_index, tool_name, canonical_args)` and are audited.
- Budgets: max 12 steps, 20 tool calls, 64k tokens, $0.50, 10 minutes; admin kill switch.
- SQL tools use `validate_readonly` with an allowlist and forced LIMIT.
- SSE events must replay from PostgreSQL and continue live via Redis pub/sub.
- The MinIO blocker does not block M2: RAG can use `OBJECT_STORE=local` and existing metadata documents.

## Review Focus

1. **Evidence-free diagnosis** — the model returns a confident root cause with no evidence IDs; expected: server rejects and loops back to evidence collection.
2. **Approval bypass** — an L2 step executes without step confirmation; expected: tool executor pauses and creates a step approval.
3. **SQL guard bypass in diagnosis** — `run_readonly_sql` attempts DDL/DML/non-allowlisted table; expected: reject before Doris.
4. **Budget/thrash** — the graph loops between collect/hypothesize; expected: stop at 3 evidence rounds and escalate.
5. **Plan deviation** — execution uses different tool/args than approved; expected: pause and request new approval.

---

## File Structure (M2)

```text
backend/app/modules/
  incident/
    models.py            # alerts, incidents, incident_events, evidence
    schemas.py
    service.py
    fault_injection.py
    router.py
  agent/
    models.py            # agent_configs, agent_runs, agent_steps, tool_defs, tool_calls
    schemas.py
    service.py
    router.py
    policy.py
    evidence.py
  approval/
    models.py            # approvals, approval_actions, remediation_plans/steps, verifications, postmortems
    schemas.py
    service.py
    router.py
  tools/
    registry.py
    context.py
    ops_tools.py
agents/ops/
  state.py
  graph.py
  nodes.py
  prompts/ops_system.md
backend/alembic/versions/0009_incident_agent.py
backend/tests/unit/
  test_fault_injection.py
  test_tool_policy.py
  test_evidence.py
  test_ops_graph.py
  test_approvals.py
backend/tests/integration/test_m2_e2e.py
frontend/src/features/ops/...
frontend/tests/e2e/m2.spec.ts
```

---

## Task 1: Incident, Alert and Fault Injection

**Files:**
- Create: `backend/app/modules/incident/models.py`, `schemas.py`, `service.py`, `fault_injection.py`, `router.py`, `__init__.py`
- Create: `backend/alembic/versions/0009_incident_agent.py`
- Create: `backend/tests/unit/test_fault_injection.py`
- Modify: `backend/app/main.py`

**Interfaces:**
- `AlertCreate(source_type, source_id, severity, title, detail)`.
- `IncidentService.create_from_alert(alert: Alert) -> Incident`.
- `IncidentService.transition(incident_id, status, event_type, payload) -> Incident`.
- `FaultInjectionService.inject(scenario: Literal["job_failed","quality_failed","freshness_breach","metric_anomaly"]) -> Incident`.
- Endpoints: `GET /incidents`, `GET /incidents/{id}`, `POST /incidents/{id}/agent-runs`, `POST /admin/fault-injection/{scenario}`, `POST /admin/fault-injection/reset`.
- Tables: `alerts`, `incidents`, `incident_events`, `evidence`.

- [ ] **Step 1: Write failing tests**

```python
def test_job_failed_injection_creates_incident(client, admin_token):
    response = client.post("/api/v1/admin/fault-injection/job_failed", headers=...)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "open"
    assert body["source_type"] == "job_failed"

def test_incident_transition_writes_event(db_session):
    ...
    assert events[-1].event_type == "status_changed"
```

- [ ] **Step 2: Run to verify RED:** `cd backend && uv run pytest tests/unit/test_fault_injection.py -q` → FAIL.
- [ ] **Step 3: Implement models, service, injection scenarios and APIs.**
- [ ] **Step 4: Run GREEN and commit:** `feat: add incidents and fault injection`.

---

## Task 2: Tool Registry, Risk Policy and Ops Tools

**Files:**
- Create: `backend/app/modules/agent/models.py`, `schemas.py`, `policy.py`, `evidence.py`
- Create: `backend/app/tools/registry.py`, `context.py`, `ops_tools.py`
- Create: `backend/tests/unit/test_tool_policy.py`, `test_evidence.py`
- Modify: `backend/alembic/versions/0009_incident_agent.py`

**Interfaces:**
- `ToolDef(name, description, input_schema, output_schema, risk_level, approval_policy, enabled)`.
- `ToolExecutor.execute(name, arguments, context: ToolContext) -> ToolResult` with schema validation, risk policy, audit, idempotency.
- L0 tools: `get_incident`, `search_metadata`, `get_table_schema`, `get_lineage`, `get_metric_definition`, `query_quality_results`, `query_job_history`, `get_job_logs`, `rag_search`, `run_readonly_sql`, `get_dashboard_snapshot`.
- L1 tools: `rerun_job`, `backfill_partition`, `refresh_metric`, `pause_schedule`, `resume_schedule`, `notify_owner`.
- L2 tools: `full_refresh_table`, `drop_partition`, `rebuild_partition`, `large_backfill`.
- `validate_evidence(conclusion, evidence_index)` rejects non-hypothesis conclusions with missing evidence.

- [ ] **Step 1: Write failing tests:** L2 confirmation, SQL guard, evidence required.
- [ ] **Step 2: Run RED.**
- [ ] **Step 3: Implement registry, policy, tools and evidence validation.**
- [ ] **Step 4: Run GREEN and commit.**

---

## Task 3: Ops Agent State Machine (LangGraph)

**Files:**
- Create: `backend/app/agents/ops/state.py`, `graph.py`, `nodes.py`, `prompts/ops_system.md`
- Create: `backend/app/modules/agent/service.py`, `router.py`
- Create: `backend/tests/unit/test_ops_graph.py`
- Modify: `backend/pyproject.toml` (`langgraph>=0.2`)
- Modify: `backend/alembic/versions/0009_incident_agent.py` (agent_runs/steps/tool_calls)

**Interfaces:**
- `OpsAgentState` fields: incident_id, run_id, alert, triage, evidence_ids, hypotheses, root_cause, plan, approval_id, execution_results, verification, postmortem, budgets, status.
- Graph nodes: `triage → collect_evidence → hypothesize → verify_hypothesis → build_plan → risk_review → await_approval → execute → verify_outcome → postmortem`.
- `OpsAgent.start(incident_id) -> AgentRun`; `OpsAgent.resume(run_id, approval_id)`.
- Every node writes `agent_steps`; tool calls write `tool_calls`; SSE events published via Redis.

- [ ] **Step 1: Write failing tests with a deterministic scripted LLM:** graph stops at approval, evidence present.
- [ ] **Step 2: Run RED.**
- [ ] **Step 3: Implement graph, nodes, checkpoints, budgets and SSE plumbing.**
- [ ] **Step 4: Run GREEN and commit.**

---

## Task 4: Approvals, Execution, Verification, Postmortem and Memory

**Files:**
- Create: `backend/app/modules/approval/models.py`, `schemas.py`, `service.py`, `router.py`
- Create: `backend/app/modules/incident/memory.py`
- Create: `backend/tests/unit/test_approvals.py`
- Modify: `backend/alembic/versions/0009_incident_agent.py`

**Interfaces:**
- `ApprovalService.decide(approval_id, approver, decision, comment)`.
- Plan-level approval and L2 step confirmation.
- `ExecutionService.execute_plan(run_id)` with deviation detection.
- `VerificationService.verify(incident_id)`; `PostmortemService.create(incident_id)`.
- `IncidentMemory.remember(...)`; RAG retrieval of past incidents.

- [ ] **Step 1: Write failing tests:** approve → executed; reject → cancelled; L2 without confirmation → paused; deviation → new approval; verification fail → replan/failed.
- [ ] **Step 2: Run RED.**
- [ ] **Step 3: Implement approval/execution/verification/postmortem/memory.**
- [ ] **Step 4: Run GREEN and commit.**

---

## Task 5: Ops UI, Trace and SSE

**Files:**
- Create: `frontend/src/features/ops/OpsCockpit.tsx`, `IncidentsPage.tsx`, `IncidentDetail.tsx`, `ApprovalsPage.tsx`, `AgentRunsPage.tsx`
- Create: `frontend/src/hooks/useAgentEvents.ts`
- Modify: `frontend/src/app/router.tsx`
- Create: `frontend/tests/e2e/m2.spec.ts`

**Interfaces:**
- Cockpit cards: open incidents, diagnosing, awaiting approval, resolved today.
- Incident detail tabs: overview, evidence, diagnosis, plan, execution, verification, trace, postmortem.
- `useAgentEvents(runId)` subscribes to SSE, replays from DB, reconnects with Last-Event-ID.
- Approval drawer: evidence + plan steps + risk + L2 confirmation.

- [ ] **Step 1: Write failing component test for incident detail/approval.**
- [ ] **Step 2: Run RED.**
- [ ] **Step 3: Implement pages and SSE hook.**
- [ ] **Step 4: Run frontend tests/build and commit.**

---

## Task 6: M2 E2E and Four Fault Scenarios

**Files:**
- Create: `backend/tests/integration/test_m2_e2e.py`
- Create: `docs/runbooks/m2-verification.md`
- Modify: `frontend/tests/e2e/m2.spec.ts`

- [ ] **Step 1: Write E2E for each scenario** (job_failed, quality_failed, freshness_breach, metric_anomaly): inject → agent run → evidence present → approval → execute → verify → postmortem.
- [ ] **Step 2: Run with fake tools/Mock LLM; assert all four pass.**
- [ ] **Step 3: Run live with MySQL/Doris/Redis when infra is up; record in runbook.**
- [ ] **Step 4: Commit.**

---

## Self-Review

- Incident/fault injection: Task 1.
- Tool catalog/policy/evidence: Task 2.
- LangGraph state machine/trace: Task 3.
- Approval/execution/verification/postmortem/memory: Task 4.
- UI/SSE: Task 5.
- Four-scenario E2E: Task 6.

**Dependency:** M2 consumes M1 metrics/quality/scheduler/lineage services. If a service is unavailable, the tool returns a structured error and the agent must state it as evidence—never fabricate a result.
