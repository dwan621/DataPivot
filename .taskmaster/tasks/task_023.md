# Task ID: 23

**Title:** DolphinScheduler full profile, performance hardening, docs and final acceptance

**Status:** pending

**Dependencies:** 11, 20, 22

**Priority:** medium

**Description:** Add the DolphinScheduler 3.4.3 full profile with a real scheduler adapter, run full E2E/performance checks, complete documentation and execute the final 10-step acceptance with a release tag.

**Details:**

deploy/compose/docker-compose.full.yml adds DolphinScheduler api/master/worker/alert components (3.4.3 images) with its metadata database (PostgreSQL schema `dolphinscheduler`), env config, healthchecks and volumes; `make up-full` starts lite infra + backend + frontend + DS. Implement DolphinSchedulerAdapter against the SchedulerAdapter interface: ensure project, create/update workflow definition from ETL DAG (shell/SQL tasks calling the backend execution endpoint), online/offline publish, trigger, query process instances and task logs, backfill by date range, pause/resume. Profile switch via SCHEDULER_ADAPTER=full without API changes. Verify DS really schedules ETL and logs flow back. Add performance smoke (ingestion throughput, metric API p95, agent run duration), README/architecture/runbook docs, Makefile acceptance target `make verify-all`, and run acceptance steps 1-10 before tagging `v1.0-reference` (or `m4-full`).

**Test Strategy:**

`make up-full` brings up all services healthy. Publish the seeded ETL DAG to DS, trigger manually and via cron, assert Doris tables updated and logs retrievable; test backfill and pause/resume. Full Playwright suite (steps 1-10) passes against the full profile. Performance smoke meets documented thresholds (e.g., metric API p95 < 500ms on seeded data). Fresh-clone cold start documented and verified, then create the release tag.

## Subtasks

### 23.1. Create DolphinScheduler full compose profile with metadata DB, healthchecks and make up-full

**Status:** pending  
**Dependencies:** None  

Add deploy/compose/docker-compose.full.yml layering the lite infra + backend + frontend with DolphinScheduler 3.4.3 api/master/worker/alert components, including its PostgreSQL metadata database (schema `dolphinscheduler`), env configuration, healthchecks, volumes and bootstrap/init SQL.

**Details:**

Create deploy/compose/docker-compose.full.yml (profile `full`) that includes the lite stack via `-f docker-compose.lite.yml -f docker-compose.full.yml` composition. Services: ds-postgres (postgres 16 image, POSTGRES_DB=dolphinscheduler), dolphinscheduler-api, dolphinscheduler-master, dolphinscheduler-worker, dolphinscheduler-alert using pinned ${DS_*_IMAGE} vars from infra/images.env (fail fast with ${VAR:?}). Mount deploy/compose/ds/init.sql creating the `dolphinscheduler` schema and required tables/queries setup, plus DS env (DATABASE_TYPE=postgresql, SPRING_DATASOURCE_URL, API_BASE_URL, ALERT config, ZOOKEEPER disabled using standalone/embedded registry, master/worker groups and tenant `default`). Add healthchecks hitting /dolphinscheduler/actuator/health for api and process checks for master/worker/alert, named volumes for DS install/logs. Add shared network datapivot so the backend and DS workers can reach each other. Register volumes and networks. Add `make up-full` target: preflight -> check-images -> compose up -d --wait -> wait_healthy.py -> alembic upgrade head. Add `make down-full` and `make logs-ds`. Document env vars in deploy/compose/README.md.

### 23.2. Implement DolphinSchedulerAdapter against the SchedulerAdapter interface and profile switch

**Status:** pending  
**Dependencies:** 23.1  

Implement a real scheduler adapter that ensures a DS project, syncs ETL DAG definitions into DS workflows, publishes online/offline, triggers runs, queries process instances/task logs, handles backfill and pause/resume, and is selected via SCHEDULER_ADAPTER=full with no API changes.

**Details:**

Add backend/app/scheduler/dolphinscheduler_adapter.py implementing every method of SchedulerAdapter: ensure_project (find-or-create DS project), upsert_workflow(job) building a DS workflow definition JSON from the ETL DAG (SHELL/SQL task nodes invoking the backend execution endpoint with job_id/run_id payload and auth header), publish (online) / unpublish (offline), trigger_run, get_instance, get_task_logs, backfill(start,end) expanding the cron window into per-date triggers, pause/resume, delete. Use httpx.AsyncClient with DS token auth (login, cache token, refresh on 401), retries with backoff and structured error mapping to existing scheduler exceptions. Keep the interface signature unchanged; register the adapter in the factory when SCHEDULER_ADAPTER == 'full', falling back to the lite/noop adapter otherwise. Add config entry SCHEDULER_ADAPTER=full and DS_BASE_URL/DS_USERNAME/DS_PASSWORD/DS_PROJECT secrets. Add a definition-id/code mapping table or column so upsert updates existing workflows. Include unit tests with a mocked DS HTTP layer and a compatibility test asserting both adapters satisfy SchedulerAdapter.

### 23.3. Run full E2E verification: publish seeded ETL DAG to DS, manual+cron trigger, backfill and logs flowing back

**Status:** pending  
**Dependencies:** 23.2  

Validate end-to-end on the full profile that DS actually schedules ETL: publish the seeded DAG, trigger manually and via cron, assert Doris tables are updated and logs/instances are retrieved through the API, then test backfill and pause/resume.

**Details:**

Add scripts/e2e_full_scheduler.py (or pytest module tests/e2e/test_full_scheduler.py) that: builds the full profile, seeds demo data, calls the backend publish endpoint for the seeded ETL DAG, asserts the DS workflow exists and is online via the DS API, triggers a manual run and polls until success, then asserts target Doris tables contain the expected rows. Add a cron expression set to * * * * ? and wait for at least one scheduled instance. Query the backend API for process instances and task logs and assert log content is returned and non-empty. Execute a backfill over a date range and assert one instance per date. Call pause then trigger (expect no new instance) then resume and assert scheduling continues. Ensure backend exposes endpoints to read instance history/logs if missing and add them without breaking the lite profile.

### 23.4. Add performance smoke benchmarks with documented thresholds

**Status:** pending  
**Dependencies:** 23.3  

Implement a performance smoke suite measuring ingestion throughput, metric API p95 latency and agent run duration, with thresholds checked in CI and documented in the runbook.

**Details:**

Add scripts/perf_smoke.py using httpx/async to (1) push a batch of ingestion events and compute events/sec with a target threshold, (2) fire N requests at the metrics API and compute p50/p95/p99 with a p95 budget, (3) run a representative agent invocation and record wall-clock duration against a budget. Define thresholds in config/perf_budgets.yaml and fail non-zero when exceeded. Add `make perf` target that runs against the full profile and writes a JSON + markdown report to reports/perf/. Store results with git SHA and image versions for trend comparison. Ensure metrics API has lightweight load-testable endpoints and that the ingestion path is instrumented. Document how to interpret results and how to re-baseline.

### 23.5. Write README/architecture/runbook docs, add make verify-all and execute 10-step acceptance with release tag

**Status:** pending  
**Dependencies:** 23.4  

Complete project documentation, add the `make verify-all` acceptance target, execute acceptance steps 1-10 on the full profile, and tag the release as v1.0-reference (or m4-full).

**Details:**

Update README with quickstart for lite and full profiles, service matrix/ports, env vars and troubleshooting. Add docs/architecture.md covering scheduler abstraction, DS integration sequence, data flow backend<->DS<->Doris, and adapter selection. Add docs/runbook.md with start/stop, health checks, DS UI access, backfill/pause/resume procedures, perf budget interpretation and recovery steps. Add Makefile target `verify-all` chaining check-images, up-full, seed, smoke, e2e (Playwright steps 1-10), e2e_full_scheduler, perf and docs lint. Add docs/acceptance.md listing the 10 acceptance steps with pass/fail evidence pointers. Run `make verify-all` on a clean machine, record evidence, then create annotated tag `v1.0-reference` (or `m4-full`) and a CHANGELOG entry.
