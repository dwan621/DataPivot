# Task ID: 18

**Title:** LangGraph operations agent state machine with evidence chain, budgets and SSE trace

**Status:** pending

**Dependencies:** 17

**Priority:** high

**Description:** Build the autonomous operations agent as a LangGraph state machine that diagnoses incidents with a mandatory evidence chain, supports checkpointing, budget/emergency stop and streams trace over SSE.

**Details:**

Define AgentState (incident, evidence[], hypotheses[], selected_hypothesis, plan, risk, approval, execution_result, verification, retrospective, budget, trace). Graph nodes: triage -> collect_evidence (calls L0 tools: freshness, quality results, ETL runs, metric anomalies, lineage) -> generate_hypotheses -> verify_hypothesis (must attach at least one evidence id per claim) -> propose_plan -> risk_assessment (classify L1 vs L2) -> approval_interrupt (LangGraph interrupt for L2) -> execute (L1 tools or approved L2) -> verify -> retrospective -> memory. Use AsyncPostgresSaver checkpointer keyed by thread_id=incident_id so runs resume after approval or restart. Enforce budgets: max tokens, max tool calls, wall-clock deadline, and an emergency-stop flag checked between nodes. Reject transitions that produce a root cause without evidence. Emit structured trace events (node, tool, latency, tokens, cost) to a Redis stream consumed by GET /api/v1/agent/runs/{id}/trace (SSE). Persist run and node records for replay.

**Test Strategy:**

Run a scripted freshness incident with the deterministic mock model and assert the final RCA cites evidence ids and the incident reaches awaiting_approval (L2) or resolved (L1). Assert an injected node that returns a root cause without evidence fails validation. Resume from interrupt after approval and assert execution/verification nodes run once. Budget exhaustion and emergency stop halt the graph with a clear status. SSE trace yields ordered events and supports reconnect with Last-Event-ID.

## Subtasks

### 18.1. Define AgentState schema and build LangGraph state machine skeleton

**Status:** pending  
**Dependencies:** None  

Create the typed AgentState definition covering incident, evidence, hypotheses, selected_hypothesis, plan, risk, approval, execution_result, verification, retrospective, budget and trace, and scaffold the LangGraph StateGraph wiring all nodes in the required order.

**Details:**

Create agent/state.py with a TypedDict/dataclass AgentState including: incident, evidence: list[Evidence] (id, source, tool, input, output, link), hypotheses: list[Hypothesis] (claim, evidence_ids), selected_hypothesis, plan, risk (level), approval, execution_result, verification, retrospective, budget (max_tokens, max_tool_calls, deadline, used_tokens, used_tool_calls, started_at, emergency_stop), trace: list[TraceEvent]. Build agent/graph.py using langgraph StateGraph with nodes triage -> collect_evidence -> generate_hypotheses -> verify_hypothesis -> propose_plan -> risk_assessment -> approval_interrupt -> execute -> verify -> retrospective -> memory, plus conditional edges for budget/emergency stop short-circuit and incident status transitions. Expose build_graph(deps) and a run entrypoint taking incident_id as thread_id. Keep node implementations as stubs returning state deltas for now.

### 18.2. Implement evidence collection and evidence-chain-enforcing hypothesis nodes

**Status:** pending  
**Dependencies:** 18.1  

Implement collect_evidence calling L0 tools (freshness, quality results, ETL runs, metric anomalies, lineage) and generate_hypotheses/verify_hypothesis with mandatory evidence-id attachment and validation that rejects any root cause without evidence.

**Details:**

collect_evidence: call the tiered tool registry L0 tools (freshness, quality results, ETL runs, metric anomalies, lineage) with the incident context, normalize results into Evidence records with stable ids, append to state.evidence, and record a trace event per tool call. generate_hypotheses: use the LLM/model client to produce candidate hypotheses referencing existing evidence ids. verify_hypothesis: for each selected claim require at least one evidence_id that exists in state.evidence, otherwise raise an EvidenceChainError. Add a validate_transition guard invoked before propose_plan that rejects transitions producing a root cause without evidence, and ensure AgentState validation is enforced on every node return.

### 18.3. Implement plan, risk classification, approval interrupt and execution nodes

**Status:** pending  
**Dependencies:** 18.2  

Implement propose_plan, risk_assessment classifying L1 vs L2 actions, approval_interrupt using LangGraph interrupt for L2, and execute which runs L1 tools directly or approved L2 tools.

**Details:**

propose_plan: build an actionable plan from the selected hypothesis with concrete tool calls and parameters. risk_assessment: classify the plan as L1 (safe, auto-executable) or L2 (requires approval) using the tool registry tier and SQL guardrails from task 17; store in state.risk. approval_interrupt: for L2 use LangGraph interrupt() to pause, persist the pending approval payload, set incident status to awaiting_approval, and resume on approval/rejection input. execute: for L1 execute tools immediately; for L2 only execute when state.approval is approved; capture execution_result and record tool trace events. Implement verify and retrospective nodes producing verification results and a retrospective summary. Also add the memory node that persists the run learning.

### 18.4. Add budget enforcement, emergency stop and AsyncPostgresSaver checkpointing

**Status:** pending  
**Dependencies:** 18.3  

Enforce max tokens, max tool calls and wall-clock deadline plus an emergency-stop flag checked between nodes, and wire the AsyncPostgresSaver checkpointer keyed by thread_id=incident_id so runs resume after approval or restart.

**Details:**

Add a budget guard wrapper executed between nodes that checks used_tokens <= max_tokens, used_tool_calls <= max_tool_calls, now < deadline, and state.budget.emergency_stop, routing to a budget_exceeded/emergency_stop terminal node when violated. Instrument the model and tool clients to increment used_tokens and used_tool_calls and record cost. Configure AsyncPostgresSaver (asyncpg connection, setup tables) and compile the graph with checkpointer=saver, thread_id=incident_id, so an interrupted L2 run resumes from the checkpoint after approval or process restart. Persist run and node records (run id, incident id, node, status, timings) to DB tables for replay. Add an emergency-stop API/flag setter that is observed on the next node boundary.

### 18.5. Emit structured trace events to Redis stream and expose SSE trace endpoint

**Status:** pending  
**Dependencies:** 18.4  

Emit structured trace events (node, tool, latency, tokens, cost) to a Redis stream and implement GET /api/v1/agent/runs/{id}/trace streaming them over SSE, with tests for the full incident flow.

**Details:**

Add a trace emitter that publishes structured JSON events (run_id, incident_id, node, tool, latency_ms, tokens, cost, status, timestamp) to a Redis stream keyed per run id. Implement GET /api/v1/agent/runs/{id}/trace using an async generator that reads from the Redis stream and yields server-sent events with heartbeats and reconnect support via last-event-id. Persist trace events for replay alongside run/node records. Add a scripted freshness-incident test using the deterministic mock model asserting the final RCA cites evidence ids and the incident reaches awaiting_approval (L2) or resolved (L1), and an SSE client test that consumes events live.
