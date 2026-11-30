# Task ID: 17

**Title:** Incidents, fault injection and guarded L0/L1/L2 tool registry

**Status:** pending

**Dependencies:** 13, 15

**Priority:** high

**Description:** Implement alert/incident models, four fault injection scenarios, and a tiered tool registry/executor with SQL guardrails and data permissions for the operations agent.

**Details:**

Models: alert (source, rule, severity, payload, status), incident (title, type, severity, status open|triage|diagnosing|awaiting_approval|executing|verifying|resolved|closed, related alert ids, timeline). Fault injection endpoints/CLI for: (a) scheduler failure (mark ETL run failed), (b) quality failure (insert failing quality result), (c) freshness timeout (freeze ODS updates), (d) metric anomaly (inject outlier ADS value). Emit alerts on these events. Tool registry table/tool definitions with tier L0 (read-only queries), L1 (safe operational actions such as rerun task, refresh cache), L2 (higher-risk actions requiring approval), each with JSON schema, handler, required permission and timeout. Executor validates args with Pydantic 2, enforces SQL guardrails via sqlglot (single SELECT only, no DDL/DML/INTO OUTFILE, mandatory LIMIT, statement timeout, row cap), applies data-scope filters, audits every invocation with input/output digest, and returns structured results. Expose tool list/detail APIs for the agent and UI.

**Test Strategy:**

Each of the four injections creates an incident with the right type/severity and timeline entry. Guardrail tests reject DROP/UPDATE/INSERT/multi-statement/unbounded queries and allow a valid limited SELECT. Tool invocation without permission is denied and audited. L2 tool cannot execute without an approval token. Data-scope test ensures a restricted user cannot see another org's projects.

## Subtasks

### 17.1. Add alert and incident ORM models, schemas, and migration

**Status:** pending  
**Dependencies:** None  

Implement SQLAlchemy models and Pydantic 2 schemas for alerts and incidents, including incident status lifecycle enum and timeline entries, plus an Alembic migration with idempotent upgrade/downgrade.

**Details:**

Create app/models/alert.py with Alert: id, source, rule, severity (info|warning|critical), payload (JSON), status (firing|acknowledged|resolved|suppressed), dedup_key, created_at, resolved_at. Create app/models/incident.py with Incident: id, title, type (scheduler_failure|quality_failure|freshness_timeout|metric_anomaly|other), severity, status enum open|triage|diagnosing|awaiting_approval|executing|verifying|resolved|closed, created_by, timestamps, and IncidentTimelineEntry (id, incident_id, actor, event, from_status, to_status, note, created_at). Add association table incident_alerts (incident_id, alert_id) so an incident can reference multiple alerts. Add Pydantic schemas in app/schemas/incident.py (create/update/read/list + paginated response) reusing the existing base schema conventions and enums declared once in app/models/enums.py. Provide a status transition helper mapping allowed transitions used later by APIs. Write Alembic revision adding both tables, enum types (use VARCHAR + CHECK or postgres ENUM consistent with existing migrations), indexes on status and created_at, FK from incident_alerts and incident_timeline to incidents with ON DELETE CASCADE. Ensure downgrade drops cleanly and rerunning upgrade on an up-to-date DB is a no-op.

### 17.2. Implement four fault injection scenarios with alert emission and incident creation

**Status:** pending  
**Dependencies:** 17.1  

Add REST endpoints and matching CLI commands for scheduler failure, quality failure, freshness timeout, and metric anomaly; each emits an alert and opens an incident with the correct type, severity and timeline entry.

**Details:**

Create app/services/fault_injection.py with four functions: (a) inject_scheduler_failure(run_id) marks an existing ETL run as failed with error message 'injected scheduler failure'; (b) inject_quality_failure(dataset, rule) inserts a failing quality result row (passed=false, severity high); (c) inject_freshness_timeout(table) sets a freeze flag/marker (system_settings row or freshness_state table) so ODS updates for that table are reported stale and subsequent ingestion is skipped while frozen; (d) inject_metric_anomaly(metric, multiplier) writes an outlier value into the ADS metric table (e.g. 10x last value or explicitly supplied value). Each function returns the created alert + incident, writes an initial timeline entry, and is transactional. Add app/api/v1/fault_injection.py endpoints POST /internal/fault-injection/{scheduler-failure|quality-failure|freshness-timeout|metric-anomaly} guarded by require_permission('fault_injection:execute'), plus GET endpoints to list active injections and DELETE/POST reset variants to unfreeze and clear outliers. Add Typer/argparse CLI commands under app/cli/fault.py (inject scheduler-failure, inject quality-failure, inject freshness-timeout, inject metric-anomaly, reset all) that call the same service. Map severity per scenario: scheduler_failure=critical, quality_failure=high/critical, freshness_timeout=warning, metric_anomaly=warning. Deduplicate alerts by dedup_key within a configurable window to avoid duplicate incidents for repeated injections.

### 17.3. Create tool registry model and seed tiered L0/L1/L2 tool definitions

**Status:** pending  
**Dependencies:** 17.1  

Add the tool registry table and tool definition structures describing tier, JSON schema, handler, required permission and timeout for each tool, and seed the initial L0/L1/L2 catalog.

**Details:**

Create app/models/tool.py with Tool: id, name (unique), display_name, description, tier enum L0|L1|L2, category, input_schema (JSON Schema draft 2020-12), output_schema (nullable JSON), handler_ref (dotted path to a registered callable), required_permission, timeout_seconds, max_rows (for query tools), enabled, requires_approval (derived: true for L2), version, created_at/updated_at. Create app/services/tool_registry.py exposing ToolDefinition dataclass (name, tier, description, input_model: type[BaseModel], handler, required_permission, timeout_seconds, max_rows) and a registry dict with a @register_tool decorator, plus sync_to_db() that upserts definitions into the tools table by name so seeding is idempotent. Seed tools: L0 - query_ads_metrics (parameterized SELECT against ADS with mandatory filters), get_etl_run_status, list_quality_results, get_freshness_status; L1 - rerun_task, refresh_cache, pause_schedule, resume_schedule; L2 - delete_partition_data, backfill_range, modify_quality_threshold, disable_pipeline. Each tool declares required_permission in line with the existing nine permission codes and a sensible timeout (L0 10s, L1 30s, L2 120s). Add an Alembic migration for the tools table. Provide unit tests that registration enforces a Pydantic 2 input model and that seed sync inserts on first run and updates (not duplicates) on second run.

### 17.4. Build guarded tool executor with SQL guardrails, data scope, approval gate and auditing

**Status:** pending  
**Dependencies:** 17.3  

Implement the executor that validates arguments with Pydantic 2, enforces sqlglot-based SQL guardrails, applies data-scope filters, blocks unapproved L2 actions, times out handlers and audits every invocation with input/output digests.

**Details:**

Create app/services/tool_executor.py with async execute(tool_name, args, context) that: (1) loads the ToolDefinition, returns structured error if unknown or disabled; (2) checks context.user has required_permission else raises PermissionDenied and still writes an audit record with decision='denied'; (3) validates args via the tool's Pydantic 2 model, returning field-level validation errors in a structured result; (4) for L2 tools requires an approved approval token/record for the given invocation (approval_id stored on the incident) and refuses with status 'awaiting_approval' otherwise; (5) applies data-scope filters derived from the caller's role/data permissions (inject dataset/tenant predicates into the argument set or SQL AST); (6) executes the handler under asyncio.wait_for(timeout) and caps returned rows to max_rows (truncated flag in result). SQL guardrails module app/services/sql_guard.py: parse with sqlglot, allow exactly one statement, allow only SELECT, reject DDL/DML/INTO OUTFILE/COPY/PRAGMA/EXEC, reject multiple statements or unparsable input, require a LIMIT (inject configured LIMIT if absent), reject SELECT * without projection restrictions if configured, enforce row cap and statement timeout at DB level (SET LOCAL statement_timeout), and interpolate only via bound parameters built from validated args (never string concat). Return structured ToolResult {status, data, rows_returned, truncated, error, duration_ms, audit_id}. Audit each invocation via the existing audit service: record user_id, tool_name, tier, sanitized args, args_digest (sha256), result_digest (sha256), outcome, duration, trace_id.

### 17.5. Expose tool list/detail and incident APIs for agent and UI with integration tests

**Status:** pending  
**Dependencies:** 17.1, 17.2, 17.4  

Add read APIs listing tools by tier with full detail (schema, permissions, timeouts) plus incident/alert query APIs, and cover the end-to-end flows with integration tests.

**Details:**

Create app/api/v1/tools.py: GET /api/v1/tools (filters: tier, category, enabled; returns name, tier, description, required_permission, timeout_seconds, requires_approval, input_schema) and GET /api/v1/tools/{name} (full detail with output schema and example). Add POST /api/v1/tools/{name}/invoke as a thin wrapper over the executor (permission-checked, returns ToolResult; used by the agent and debug UI) - keep it behind require_permission where relevant. Extend app/api/v1/incidents.py with GET list (filters status/type/severity, pagination), GET detail including linked alerts and timeline, and PATCH status transition using the transition helper (rejects invalid transitions with 409). Update the agent integration to resolve tools from the registry API/DB rather than hardcoding names, and ensure tool tier is visible to the agent so L2 calls surface an approval request. Add OpenAPI tags/descriptions. Write integration tests covering: tool list/detail shape per tier, invoke valid L0 SELECT, invoke denied tool, L2 awaiting approval path, incident list/detail after each injection, and invalid status transition returning 409.
