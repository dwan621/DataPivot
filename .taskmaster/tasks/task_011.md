# Task ID: 11

**Title:** ETL task engine, Doris execution and lite scheduling adapter

**Status:** pending

**Dependencies:** 10

**Priority:** high

**Description:** Implement ETL task definitions, dependency-aware execution on Doris, run history, retries/reruns and a pluggable scheduler with a lite local adapter.

**Details:**

Models: etl_task (name, layer, sql, target_table, schedule_cron, depends_on[], enabled, owner), etl_run (task_id, scheduled_at, status, started_at, finished_at, rows_affected, error, attempt). Service validates SQL via sqlglot, transpiles/executes against Doris with a statement timeout, and records run history. DAG resolution rejects cycles and runs tasks in dependency order. Scheduler interface `SchedulerAdapter` with methods publish/pause/resume/trigger/logs/backfill; provide LiteSchedulerAdapter backed by Celery beat + a DB lock (or APScheduler) for local mode. Retries: max 2 with backoff; rerun endpoint creates a new attempt. Emit lineage edges task -> target table on success. Add API for task CRUD, manual trigger, run list and logs.

**Test Strategy:**

Run a 3-task DAG and assert execution order and success. Inject a failing middle task and assert downstream is skipped and retries occur. Cycle detection returns 422. Cron trigger fires in the lite adapter within one interval. Rerun creates a new attempt without corrupting prior history. Timeout kills the Doris query and marks the run failed.

## Subtasks

### 11.1. Create etl_task and etl_run models with Alembic migration

**Status:** pending  
**Dependencies:** None  

Define SQLAlchemy 2 declarative models for etl_task and etl_run, then generate and verify an Alembic migration for both tables.

**Details:**

Implement app/models/etl.py with EtlTask (id, name unique, layer enum, sql Text, target_table, schedule_cron, depends_on JSON/ARRAY of task ids or names, enabled bool default true, owner, created_at, updated_at) and EtlRun (id, task_id FK, scheduled_at, status enum pending/running/success/failed/skipped, started_at, finished_at, rows_affected, error Text, attempt int default 1, unique constraint on (task_id, scheduled_at, attempt)). Register models in Base metadata, add indexes on etl_run(task_id, scheduled_at desc) and status. Create Alembic revision with idempotent-ish upgrade/downgrade matching project conventions from Task 26. Seeds optional: none.

### 11.2. SQL validation and Doris execution service with timeout

**Status:** pending  
**Dependencies:** 11.1  

Build the service layer that validates ETL SQL with sqlglot, transpiles dialect, executes against Doris with a statement timeout, and returns rows affected.

**Details:**

Implement app/services/etl/doris_executor.py: validate_sql(sql) parses via sqlglot with error level RAISE, rejects non-SELECT/INSERT/CREATE TABLE AS/DELETE/TRUNCATE statements, and single-statement enforcement; transpile from configured source dialect to doris. execute(sql, timeout_s) opens a dedicated connection/pymysql cursor (or Doris Stream Load/`/api/query` if configured), sets session query_timeout / max_execution_time, raises EtlTimeoutError on timeout, captures rows_affected, and closes connections in finally. Wire statement timeout from settings (ETL_STATEMENT_TIMEOUT_S, default 300). Add typed exceptions: EtlValidationError, EtlExecutionError, EtlTimeoutError.

### 11.3. DAG resolution service with cycle detection and dependency ordering

**Status:** pending  
**Dependencies:** 11.1  

Implement dependency graph resolution over etl_task.depends_on that rejects cycles (422) and returns deterministic topological execution order with skip-on-failure semantics.

**Details:**

Implement app/services/etl/dag.py: load enabled tasks, build adjacency maps by task id (depends_on may store ids or names — normalize), detect cycles via DFS with a path stack and raise EtlCycleError listing the cycle path (mapped to HTTP 422). Provide topological_order(task_id or full graph) using Kahn's algorithm with stable tie-breaking by id. Provide run_dag(task_ids): executes in order; on a failed task, mark all transitive dependents as 'skipped' in etl_run and do not execute them. Missing dependency ids referenced by a task raise EtlDagError.

### 11.4. Run orchestration: retries with backoff, rerun endpoint, lineage on success

**Status:** pending  
**Dependencies:** 11.2, 11.3  

Implement the run executor that records etl_run history, retries failed tasks up to 2 times with backoff, supports creating a new attempt rerun, and emits lineage edges on success.

**Details:**

Implement app/services/etl/runner.py: run_task(task, scheduled_at, attempt=1) creates etl_run(status=running), executes validated SQL via doris_executor, records finished_at/rows_affected, sets success or failed+error. Retry policy: max_attempts=3 total (2 retries) with exponential backoff (e.g. 5s, 15s, configurable, jitter) implemented via injectable sleep for tests; each retry is a new etl_run row with attempt+1. rerun(run_id) creates a new attempt under a NEW scheduled_at/run_group (or copies scheduled_at with attempt+1 honoring the unique constraint) without mutating prior history. On success emit lineage edge source table(s) parsed from sql -> target_table via the existing lineage service (task 10); guard failure of lineage emission so it does not fail the run (log + audit). Persist all state changes in a transaction per run row.

### 11.5. SchedulerAdapter interface, LiteSchedulerAdapter, and ETL REST API

**Status:** pending  
**Dependencies:** 11.4  

Define the pluggable SchedulerAdapter, implement the lite local adapter (APScheduler or Celery beat + DB lock), and expose task CRUD, manual trigger, run list, logs and rerun endpoints.

**Details:**

Define app/services/scheduler/base.py abstract SchedulerAdapter with publish(task), pause(task_id), resume(task_id), trigger(task_id, payload), logs(run_id/task_id), backfill(task_id, start, end). Implement LiteSchedulerAdapter: APScheduler BackgroundScheduler (default, no broker) or Celery beat when ETL_SCHEDULER=celery; parse schedule_cron with croniter, acquire a Postgres advisory lock / DB row lock (etl_run unique constraint) to prevent duplicate runs, map trigger->runner.run_task, backfill loops cron occurrences creating runs, logs return etl_run.error + captured execution log/audit entries. Wire startup/shutdown via FastAPI lifespan and re-sync jobs when etl_task is created/updated/enabled. Add app/api/etl.py routes under /api/v1/etl: POST/GET/PUT/DELETE /tasks (owner-scoped, RBAC etl:read/etl:write), POST /tasks/{id}/trigger, POST /runs/{id}/rerun, GET /runs?task_id&status&page, GET /runs/{id}/logs. Pydantic schemas with validation for cron expression and SQL parse at write time. Pause/resume endpoints toggle enabled + scheduler pause.
