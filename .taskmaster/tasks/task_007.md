# Task ID: 7

**Title:** MySQL full and incremental extraction with MinIO landing, watermarks and rerun

**Status:** pending

**Dependencies:** 5, 6

**Priority:** high

**Description:** Implement the collection pipeline that extracts MySQL source tables in full or incremental mode, lands raw files in MinIO, tracks watermarks, logs runs and supports safe reruns.

**Details:**

Models: ingestion_job (source_id, tables, mode, schedule), ingestion_run (job_id, status, started_at, finished_at, row_counts, error, run_key), ingestion_watermark (source_id, table, last_updated_at, last_pk). Celery task `run_ingestion(job_id, mode)`: for each table select columns, apply `WHERE updated_at > :watermark` for incremental (with overlap window and PK tie-breaker), stream in chunks to Parquet/JSONL under s3://datapivot-raw/{source}/{table}/dt={date}/run={run_id}/. Use SQLAlchemy server-side cursor/yield_per. Determine watermark only after successful object upload and ODS load. Implement retries with exponential backoff (max 3), run-level idempotency key, and a rerun endpoint that reuses the original selection window. Emit structured logs and persist run stats. Add a CLI `python -m datapivot.ingest.mysql --job-id ...` for local debugging.

**Test Strategy:**

Full load: assert Parquet row count equals MySQL count and watermark set. Incremental: mutate 100 rows, rerun, assert only changed rows plus overlap are extracted. Rerun same run_key must not duplicate objects/ODS rows. Simulate MinIO failure and verify retry and failed status with error details. Verify watermarks are not advanced on failure.

## Subtasks

### 7.1. Create ingestion SQLAlchemy models and Alembic migration

**Status:** pending  
**Dependencies:** None  

Define ingestion_job, ingestion_run and ingestion_watermark models with constraints, indexes and enums, plus the Alembic migration and thin repository helpers used by the pipeline.

**Details:**

Add datapivot/ingest/models.py with: ingestion_job(id UUID pk, source_id FK to source, tables JSONB list, mode enum(full|incremental), schedule cron string, enabled bool, timestamps), ingestion_run(id UUID pk, job_id FK, mode, status enum(pending|running|succeeded|failed), started_at, finished_at, row_counts JSONB per table, error TEXT, run_key TEXT UNIQUE, selection_window JSONB, attempt int, created_at), ingestion_watermark(id, source_id, table_name, last_updated_at timestamptz nullable, last_pk TEXT nullable, updated_at) with UNIQUE(source_id, table_name). Create Alembic revision chained off the current head with matching upgrade/downgrade, indexes on ingestion_run(job_id, status) and ingestion_watermark(source_id, table_name), and enum types created via sa.Enum with native_enum. Add datapivot/ingest/repository.py with get_or_create_job, create_run(run_key idempotency via INSERT ... ON CONFLICT), mark_running, mark_succeeded(row_counts), mark_failed(error), get_watermark, upsert_watermark (only called after successful load). Wire models into the metadata import list so Alembic autogenerate sees them.

### 7.2. Implement chunked MySQL extractor and MinIO Parquet/JSONL landing

**Status:** pending  
**Dependencies:** 7.1  

Build the extraction engine that streams MySQL tables with server-side cursors, applies full or incremental predicates with overlap window and PK tie-breaker, and writes chunked files to the raw MinIO bucket.

**Details:**

Add datapivot/ingest/extractor.py. Reflect the target table to discover columns, the updated_at column (configurable, default updated_at) and the primary key. Build full-mode SELECT with an explicit column list; build incremental-mode SELECT with WHERE (updated_at > :watermark_start) OR (updated_at = :watermark_start AND pk > :last_pk) where watermark_start = last_updated_at minus a configurable overlap window (default 300s), ORDER BY updated_at, pk. Stream rows using engine.execution_options(stream_results=True) with yield_per(chunk_size) (default 50k) and buffer into pyarrow RecordBatches; always also support JSONL fallback when --format jsonl or the row schema is not Parquet-compatible. Upload to s3://datapivot-raw/{source}/{table}/dt={date}/run={run_id}/part-0000.parquet using boto3 with configurable endpoint (MinIO), writing to a temp file then put_object; use dt derived from the max updated_at of the chunk (or run date in full mode). Return an ExtractionResult(row_count, min_updated_at, max_updated_at, max_pk, object_keys, bytes_written). No watermark mutation here - this module is pure read/write.

### 7.3. Implement Celery run_ingestion task with idempotency, retries, watermarks and structured logs

**Status:** pending  
**Dependencies:** 7.1, 7.2  

Orchestrate per-table extraction, ODS load handoff, watermark commits, run lifecycle and retry/backoff so a job run is safe to retry or replay.

**Details:**

Add datapivot/ingest/tasks.py with @celery_app.task(bind=True, autoretry_for=(Exception,), max_retries=3, retry_backoff=True, retry_backoff_max=120, retry_jitter=True) def run_ingestion(self, job_id, mode=None, run_key=None). Compute run_key = sha256(job_id + mode + resolved selection window) when not supplied so repeated dispatch is idempotent; call repository.create_run and short-circuit with the stored stats if a run for that run_key already succeeded. Resolve the per-table selection window from ingestion_watermark at run start and persist it on the run row so reruns can reuse it. For each table: build engine, run extractor, call the ODS loader interface (datapivot/ingest/ods_loader.py load_table(source, table, object_keys, run_key, table_stats) - upsert by run_key+pk) and only after BOTH upload and ODS load return success call repository.upsert_watermark with max_updated_at/max_pk. Accumulate row_counts, persist them; on terminal failure mark_failed with the exception repr and full traceback in error. Emit structlog JSON events (ingestion.run.started, ingestion.table.extracted rows/duration/objects, ingestion.run.succeeded/failed, retry attempt) carrying job_id, run_id, run_key, table, attempt. Add a Celery beat-ready schedule hook that dispatches run_ingestion when ingestion_job.schedule is due.

### 7.4. Add rerun API endpoint and run history endpoints reusing the original selection window

**Status:** pending  
**Dependencies:** 7.3  

Expose POST /api/v1/ingestion/runs/{run_id}/rerun and run listing/detail endpoints that dispatch run_ingestion with the stored selection window and run_key semantics.

**Details:**

Add datapivot/api/routes/ingestion.py with: GET /api/v1/ingestion/runs (filter by job_id, status, pagination), GET /api/v1/ingestion/runs/{run_id} (stats, error, object keys), POST /api/v1/ingestion/runs/{run_id}/rerun. The rerun handler loads the original run, rejects runs still running (409), generates a new run_id but copies the persisted selection_window and date partitions into the new run so the exact same row window is re-read; the new run gets a derived run_key (original run_key + ':rerun:' + new run_id) so idempotent ODS upserts prevent duplicate rows while the second run remains auditable. Add an optional ?force=true to rerun a succeeded run, and require_permission('ingestion:write') plus audit logging. Dispatch run_ingestion.delay(...) and return the new run with 202. Reuse the existing trace-ID/audit middleware conventions.

### 7.5. Add python -m datapivot.ingest.mysql CLI and end-to-end pipeline test suite

**Status:** pending  
**Dependencies:** 7.3, 7.4  

Provide a local-debug CLI entrypoint for synchronous ingestion runs and cover the whole pipeline with end-to-end tests for full load, incremental, rerun and failure paths.

**Details:**

Add datapivot/ingest/mysql.py with argparse: --job-id (required unless --source/--tables given), --mode full|incremental (defaults to job.mode), --tables comma list override, --run-key, --format parquet|jsonl, --chunk-size, --dry-run (prints the SQL and selection window without extracting), --verbose. Load settings from env (MySQL DSN, MinIO endpoint/bucket/credentials, database URL), construct the engine, call the shared synchronous pipeline function used by run_ingestion, print a per-table stats table (rows, objects, watermark before/after, duration) and exit non-zero on failure. Add tests in tests/ingest/: full load parity (Parquet row count == MySQL COUNT(*), watermark set), incremental (mutate 100 rows, rerun, only changed rows plus overlap extracted), rerun same run_key produces no duplicate objects/ODS rows, MinIO outage triggers retries and a failed run with error details, and structlog assertions for the emitted run events. Use pytest fixtures that spin up MySQL and MinIO via the compose lite profile or testcontainers and truncate state between tests.
