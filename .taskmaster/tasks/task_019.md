# Task ID: 19

**Title:** Approval workflow, safe execution, verification and retrospective memory

**Status:** pending

**Dependencies:** 18

**Priority:** high

**Description:** Add the approval center backend, risk-gated execution, automatic post-action verification and retrospective writing into agent memory.

**Details:**

Models: approval_request (incident_id, run_id, tool, args, risk_level, reason, status pending|approved|rejected|expired, approver, comment, expires_at), execution_record (idempotency_key, tool, args, result, status), verification_result (checks[], passed, evidence), retrospective (incident_id, root_cause, actions, lessons, embedding). Endpoints: GET pending approvals, POST /{id}/approve, POST /{id}/reject with mandatory comment for reject; RBAC permission `incident:approve`. On approve, resume the LangGraph run with a one-time approval token bound to run/tool/args hash; executor rejects reuse or mismatched args. Execution is idempotent per (run_id, tool, args_hash). Verification runs predefined checks per action (e.g., rerun ETL -> run succeeded and freshness restored; refresh quality -> rule passes) and records evidence. Retrospective writes a summary and embeds it into pgvector for future retrieval; update incident status and timeline.

**Test Strategy:**

Reject requires a comment and does not resume. Approve resumes and executes exactly once; replaying the same approval or changing args is denied. Verification failure marks the incident unresolved with evidence. Retrospective row and embedding are created and retrievable. Permission tests for approve vs view. Incident status transitions are valid and recorded in the timeline.

## Subtasks

### 19.1. Create approval/execution/verification/retrospective data models and migrations

**Status:** pending  
**Dependencies:** None  

Define SQLAlchemy models and Alembic migrations for approval_request, execution_record, verification_result and retrospective tables, including enums, indexes, foreign keys to incidents/runs and the pgvector embedding column.

**Details:**

Add models in app/models/approval.py and app/models/retrospective.py. approval_request: id, incident_id FK, run_id, tool, args JSONB, args_hash, risk_level enum(low|medium|high|critical), reason, status enum(pending|approved|rejected|expired) with default pending, approver, comment, expires_at, created_at/updated_at, created_by. execution_record: id, approval_request_id FK, run_id, idempotency_key UNIQUE, tool, args JSONB, args_hash, result JSONB, status enum(pending|running|succeeded|failed|skipped), error, started_at/finished_at. verification_result: id, execution_record_id FK, incident_id, checks JSONB (list of {name, passed, details}), passed bool, evidence JSONB, created_at. retrospective: id, incident_id FK UNIQUE, root_cause text, actions JSONB, lessons text, summary, embedding vector(1536) (pgvector), created_at. Add unique constraint on (run_id, tool, args_hash) for execution_record; index on approval_request(status, expires_at) and retrospective.embedding using ivfflat/hnsw. Write Alembic revision with downgrade, ensure 'CREATE EXTENSION IF NOT EXISTS vector'.

### 19.2. Implement approval center endpoints with risk gating, expiry and incident:approve RBAC

**Status:** pending  
**Dependencies:** 19.1  

Add GET pending approvals listing plus POST /{id}/approve and POST /{id}/reject actions (mandatory comment on reject), enforce the incident:approve permission, expiry of stale requests and guard against self-approval/already-decided requests.

**Details:**

Create app/api/v1/approvals.py with: GET /approvals?status=pending&incident_id=... returning paginated approval_request rows; GET /approvals/{id}; POST /approvals/{id}/approve accepting {comment?}; POST /approvals/{id}/reject requiring non-empty {comment} (422 otherwise). Use a FastAPI dependency require_permission('incident:approve') backed by the existing RBAC tables; unauthenticated -> 401, missing permission -> 403. ApprovalService validates status transition pending->approved|rejected (409 conflict otherwise) and expires_at (auto-transition to expired -> 409). On reject persist approver, comment, timestamp, update incident timeline and do NOT resume the run. On approve record approver and delegate to the approval-token/resume service (task 3). Emit audit log entries for both actions. Add a small cron/periodic task marking expired pending requests.

### 19.3. Issue one-time approval tokens, resume LangGraph run and execute actions idempotently

**Status:** pending  
**Dependencies:** 19.1, 19.2  

On approval, mint a one-time approval token bound to run_id + tool + args hash, resume the paused LangGraph run, and execute the tool through an idempotent executor that rejects token reuse or mismatched args and dedupes by (run_id, tool, args_hash).

**Details:**

Add ApprovalTokenService: token payload {jti, run_id, tool, args_hash, approval_id, exp} signed with the app secret (or stored row consumed atomically via UPDATE ... WHERE consumed_at IS NULL). One-time semantics: mark token consumed in the same transaction as execution start; reuse -> 409. Resume the LangGraph graph via its checkpointer/thread id (run_id) injecting a Command(resume={'approval_token': ...}) so the paused interrupt continues. Executor: look up execution_record by unique (run_id, tool, args_hash); if status succeeded return cached result (idempotent replay) without re-invoking the tool; if running/pending signal in-flight; verify token args hash matches computed hash of incoming args else 403/409 mismatch. Wrap tool call in try/except, persist result JSON and status, transition approval_request -> approved/executed and incident timeline entry. Support risk_level gating: high/critical require approver, low risk may auto-approve with a synthetic system approver token.

### 19.4. Implement automatic post-action verification with per-action checks and evidence capture

**Status:** pending  
**Dependencies:** 19.3  

Run predefined verification checks after each successful execution, persist a verification_result with check details and evidence, and mark the incident unresolved with evidence when checks fail.

**Details:**

Add VerificationService with a registry mapping tool/action -> check functions, e.g. rerun_etl -> [dag run status == success, table freshness max(updated_at) within SLA], refresh_quality_rules -> [rule suite run passed, failed_rule_count == 0], restart_service -> [health endpoint 200, uptime reset]. Each check returns {name, passed, details, evidence} where evidence references concrete artifacts (run id, row counts, timestamps, URLs). Run checks with a timeout and record overall passed=all(checks). On pass: set incident status resolved (or awaiting_confirmation per workflow) and append timeline entry. On failure: keep incident unresolved, store failed checks + evidence on the incident, optionally raise a follow-up approval request for a new action. Persist verification_result linked to execution_record and incident. Expose GET /incidents/{id}/verifications.

### 19.5. Write retrospective summary, embed into pgvector and wire incident status/timeline plus retrieval

**Status:** pending  
**Dependencies:** 19.4  

After verification, generate a retrospective (root cause, actions, lessons, summary), embed it into the retrospective.embedding pgvector column, update incident status and timeline, and expose it for future semantic retrieval by agents.

**Details:**

Add RetrospectiveService.build(incident) that assembles root_cause (from investigation notes), actions (ordered executed tools with args/outcome from execution_record), lessons (rule-based or LLM-generated summary with fallback), and a rendered text summary. Compute embedding via the configured embeddings client (deterministic hash-based stub in tests) and upsert the retrospective row (one per incident). Add memory writing hook so the agent memory service also stores the summary chunk (incident_id, text, embedding, source='retrospective'). Add GET /incidents/{id}/retrospective and GET /memory/search?q=... using cosine distance (<=>) with an ivfflat/hnsw index. Update incident status to closed/resolved and append timeline events for approval, execution, verification and retrospective. Trigger the whole pipeline as a background task after verification result is recorded so API calls stay fast.
