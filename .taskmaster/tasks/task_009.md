# Task ID: 9

**Title:** Idempotent ODS loading into Doris with run lineage

**Status:** pending

**Dependencies:** 7, 8

**Priority:** high

**Description:** Load extracted and normalized data into Doris ODS tables using Stream Load with partition-level idempotency and record per-run lineage.

**Details:**

Create ODS DDL generator: one table per source table, DUPLICATE or UNIQUE KEY model, columns mapped from source, plus dt (date) and ingestion_run_id. Use Doris Stream Load HTTP API (`/api/{db}/{table}/_stream_load`) with label `{table}_{run_key}` so duplicate labels are rejected safely; for reruns use a new label plus partition overwrite (`DELETE FROM ... WHERE dt=...` then load) in a transaction-like sequence. Read Parquet from MinIO via arrow/pyarrow, convert to CSV/JSON stream in batches. Persist ods_load_run (run_key, table, rows_read, rows_loaded, label, status, error). Verify row counts after load by querying Doris. Record lineage edge raw_object -> ods_table. Expose API to list ODS tables and preview rows.

**Test Strategy:**

Load a batch, assert Doris count equals Parquet count. Replay the same run_key: no duplicates (count unchanged) and second status marked duplicate/skipped. Run a corrected reload and assert partition contains only new rows. Kill the task mid-load and verify no partial commit or a clearly failed run that can be retried.

## Subtasks

### 9.1. ODS DDL generator: DDL models and Writer for source tables

**Status:** pending  
**Dependencies:** None  

Create an ODS DDL generator that maps each MySQL source table to a Doris ODS table, with a DUPLICATE/UNIQUE KEY model, source-mapped columns plus dt and ingestion_run_id.

**Details:**

Add module app/ods/ddl.py: (1) introspect source table metadata (name, columns, types, PK) from the configured source schema; (2) emit CREATE TABLE IF NOT EXISTS statements in Doris dialect. Use UNIQUE KEY model on the business key + dt for tables with a natural unique key (project, contract, settlement, receipt, cost) and DUPLICATE KEY model for append-only/log-like tables (project_progress, lineage-adjacent). Map MySQL types to Doris types (BIGINT, DECIMAL(18,2), VARCHAR(n), DATE, DATETIME). Always append dt DATE NOT NULL and ingestion_run_id VARCHAR(64) NOT NULL. Configure DISTRIBUTED BY HASH(<key>) BUCKETS 4 and a dynamic partition or partition-by-list on dt where appropriate, with replication_num=1 for lite stack. Expose `python -m app.ods.ddl --emit-sql > out.sql` and an apply mode using the Doris MySQL protocol. Store generated DDL under deploy/doris/ods/ for review.

### 9.2. Parquet -> Stream Load reader/loader with batch CSV/JSON conversion

**Status:** pending  
**Dependencies:** 9.1  

Read extracted Parquet files from MinIO with pyarrow and stream them into Doris via the Stream Load HTTP API in bounded batches, including dt and ingestion_run_id columns.

**Details:**

Add app/ods/loader.py: use pyarrow.dataset to read Parquet from the MinIO path (s3://datapivot-raw/... using s3fs or configured pyarrow.fs.S3FileSystem), project only source-mapped columns and inject constants dt=DATE and ingestion_run_id. Convert each batch (default 50k rows) to CSV or JSON-lines bytes, POST to http://{doris_fe}:8030/api/{db}/{table}/_stream_load with headers: label={table}_{run_key}, format=csv, column_separator=,, columns header, expect=E tag or -1, strict_mode=true, max_filter_ratio=0 for ODS tables, enclose/escape configured. Parse the JSON response (Status: Success/Publish Timeout/Fail/Label Already Exists). Retry transient errors with exponential backoff respecting idempotency. Return a per-batch result summary with rows_read, rows_filtered, rows_loaded and the label used.

### 9.3. Run orchestration with label-based idempotency and partition overwrite for reruns

**Status:** pending  
**Dependencies:** 9.2  

Implement the load orchestrator that assigns run_key-based labels, handles duplicate-label rejection, and performs partition overwrite (DELETE FROM ... WHERE dt=...) followed by load for corrected reruns.

**Details:**

Add app/ods/orchestrator.py implementing load_table(table, run_key, dt, mode): compose label as `{table}_{run_key}` (run_key must be a stable deterministic hash of source snapshot + dt + table for replays). Flow: (a) check existing ods_load_run for (table, run_key) and short-circuit with status 'duplicate/skipped' if already Success; (b) for 'overwrite' mode issue DELETE FROM {table} WHERE dt='{dt}' (or ALTER TABLE ... DROP PARTITION for partition-level overwrite) before load, in a transactional-like sequence; (c) call loader with the computed label; (d) treat 'Label Already Exists' as a safe duplicate no-op; (e) on Fail, leave partition empty/isolation by relying on Doris label atomicity so no partial commit is visible. Wrap per-table work with structured logging and a run context object holding run_key, started_at, per-table counters.

### 9.4. ods_load_run tracking table, row-count verification and lineage edges

**Status:** pending  
**Dependencies:** 9.3  

Persist one ods_load_run row per (run_key, table) with metrics and status, verify Doris row counts post-load, and record lineage edge raw_object -> ods_table.

**Details:**

Add an ods_load_run table: id, run_key, table_name, dt, rows_read, rows_loaded, rows_filtered, label, status (pending/success/failed/duplicate), error text, started_at, finished_at, duration_ms. Implement app/ods/tracking.py with an upsert that writes 'pending' before load and final status after, capturing exceptions in error. After a successful load, query Doris `SELECT COUNT(*) FROM {table} WHERE dt=...` (and compare against rows_loaded and Parquet row count within tolerance) and fail the run if mismatch. Add lineage.py to insert an edge raw_object(path/bucket/key) -> ods_table(table, dt, run_key) into the existing lineage store, idempotent on (raw_object, ods_table, dt). All DB writes go through SQLAlchemy with a single transaction per state change.

### 9.5. ODS API: list tables and preview rows

**Status:** pending  
**Dependencies:** 9.4  

Expose read-only API endpoints to list ODS tables with row counts and to preview a bounded number of rows from a given ODS table filtered by dt.

**Details:**

Add FastAPI router app/api/ods.py: GET /api/ods/tables returns [{name, key_model, columns[], latest_dt, row_count}] from Doris information_schema + a lightweight count; GET /api/ods/tables/{table}/preview?dt=&limit=50&offset=0 returns bounded rows (limit capped at 200) queried via the Doris MySQL protocol using a pooled connection, rejecting unknown table names against the known DDL registry to prevent SQL injection. Include the dt and ingestion_run_id columns in responses. Mount the router into the main app and document the endpoints in OpenAPI.
