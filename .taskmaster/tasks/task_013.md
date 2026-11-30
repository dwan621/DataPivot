# Task ID: 13

**Title:** Metadata catalog, data standards and quality rule inspection engine

**Status:** pending

**Dependencies:** 10

**Priority:** high

**Description:** Implement the metadata catalog, lightweight naming/type standards, quality rule definitions and scheduled inspections with results and alerts.

**Details:**

Catalog: searchable metadata for sources, ODS/DWD/DWS/ADS tables, columns, owners, tags and descriptions, synced from introspection and warehouse metadata (PostgreSQL `pg_trgm` or simple ILIKE search). Standards: rule records for naming regex, required comments, allowed types; a compliance check endpoint reports violations per table. Quality: quality_rule (table, column, type in [not_null, unique, range, enum, freshness, custom_sql], threshold, severity), quality_check_run, quality_result. Executor runs generated SQL on Doris (sqlglot-built or templated custom SQL with read-only guard), computes pass rate and sample failing rows, stores results, and emits an event on severity=high failure (consumed by M2 later). Cron scheduling via the lite scheduler adapter. API for rule CRUD, manual run, trend and results.

**Test Strategy:**

Seed known-good and known-bad tables: not_null/unique/range/freshness rules produce the expected pass/fail and failing row samples. High-severity failure emits an event. Standards check flags a snake_case violation and a missing comment. Custom SQL with DDL is rejected. Scheduled run persists results and trends over two runs.

## Subtasks

### 13.1. Implement metadata catalog models, sync and search API

**Status:** pending  
**Dependencies:** None  

Create searchable metadata storage for data sources, ODS/DWD/DWS/ADS tables and columns, including owners, tags, descriptions and warehouse introspection synchronization.

**Details:**

Add SQLAlchemy models and Alembic migration for metadata_source, metadata_table and metadata_column with source/table identifiers, layer (ODS/DWD/DWS/ADS), schema, data type, nullability, ordinal position, owner, tags JSON, description and timestamps. Implement an idempotent sync service that upserts metadata from source introspection and warehouse metadata, preserves stable IDs, marks missing objects inactive, and records last_synced_at. Add a PostgreSQL pg_trgm GIN index for fuzzy search with an ILIKE fallback for unsupported databases. Expose paginated endpoints for metadata search and source/table/column detail, with filters for layer, source, owner, tag and text query. Support updating owner, tags and descriptions.

### 13.2. Implement data standards rules and compliance check endpoint

**Status:** pending  
**Dependencies:** 13.1  

Add lightweight data standard rule definitions for naming conventions, required comments and allowed data types, plus a compliance endpoint that reports per-table violations.

**Details:**

Create a data_standard_rule model and migration with rule_type in [naming_regex, required_comment, allowed_types], target scope (table/column), regex or allowed-types config, severity, enabled flag and description. Implement CRUD/read endpoints for standards. Add a compliance check service that scans metadata tables and columns, applies naming regexes to table/column names, requires non-empty descriptions, and validates column data types against allowed lists. Return violations grouped by table with rule id, object name, message and severity, and include a summary count. Ensure checks are read-only and reusable for future scheduled scans.

### 13.3. Implement quality rule models, CRUD and result persistence

**Status:** pending  
**Dependencies:** 13.1  

Define quality rules across supported rule types and persist inspection runs and per-rule results with validation and CRUD APIs.

**Details:**

Add quality_rule, quality_check_run and quality_result models with Alembic migration. quality_rule must store table reference, optional column, type in [not_null, unique, range, enum, freshness, custom_sql], threshold, severity, config JSON, cron expression, enabled flag and timestamps. quality_check_run stores trigger type, status, start/end time, totals and error details; quality_result stores pass/fail, pass rate, violation counts, sample failing rows JSON and error message. Add Pydantic schemas and CRUD/list endpoints with validation that column is present for column-scoped rules, thresholds are in range, enum config is non-empty, custom_sql config is supplied, and severity/type enums are valid. Add cascading run/result retrieval APIs.

### 13.4. Implement quality executor with SQL generation and read-only guard

**Status:** pending  
**Dependencies:** 13.1, 13.3  

Build the inspection executor that generates or validates read-only SQL, runs checks on Doris, computes pass rates and stores failing-row samples.

**Details:**

Implement rule-specific SQL generation using sqlglot or safe templates: not_null counts nulls, unique groups duplicate values, range checks min/max or out-of-range counts, enum checks values outside the allowed set, freshness compares the latest timestamp against a configured interval, and custom_sql uses templated SQL. Parse every statement with sqlglot and enforce a single read-only SELECT or CTE, rejecting DDL, DML, multiple statements and disallowed constructs. Apply query timeout and sample-row limits. Resolve table/column names from the metadata catalog, execute through the Doris adapter, compute total rows, violation count and pass rate, and fetch limited failing-row samples. Persist run and result records, including execution errors, and expose a manual-run endpoint that returns the run id and results.

### 13.5. Add cron scheduling, high-severity alerts and trend/results APIs

**Status:** pending  
**Dependencies:** 13.3, 13.4  

Schedule enabled quality rules through the lite scheduler, emit events for high-severity failures and expose trend, run and result APIs.

**Details:**

Register enabled rules with the lite scheduler adapter using each rule's cron expression, with safeguards against overlapping runs and duplicate job registration. On each scheduled trigger, invoke the executor and persist the run. When a run fails a rule with severity=high or errors under a high-severity rule, emit a quality failure event containing rule, table, run, severity and sample metadata through the existing event mechanism so M2 can consume it later; avoid duplicate events for the same run. Add APIs for rule trends (pass rate over time), run history with filters, run result details and an overall quality summary. Include trigger type and scheduling metadata in responses.
