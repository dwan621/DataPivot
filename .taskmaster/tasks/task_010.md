# Task ID: 10

**Title:** Warehouse modeling: ODS/DWD/DWS/ADS metadata, visual builder and SQL editor validation

**Status:** pending

**Dependencies:** 9

**Priority:** high

**Description:** Provide warehouse layer modeling APIs and a SQL authoring experience with sqlglot validation and Doris DDL execution.

**Details:**

Models: warehouse_layer (ODS/DWD/DWS/ADS), warehouse_table (layer, name, description, doris_model, partition/keys, owner), warehouse_column (type, nullable, comment, standard_id). Visual builder endpoint accepts table definition JSON and generates Doris DDL (CREATE TABLE ... UNIQUE KEY/DUPLICATE KEY, PARTITION BY, DISTRIBUTED BY HASH). SQL editor backend endpoint POST /api/v1/warehouse/sql/validate parses with sqlglot (dialect='doris'), rejects DDL/DML when in query mode, returns formatted SQL and referenced tables/columns; POST /execute runs read-only queries with LIMIT enforcement. POST /tables creates the table in Doris and persists metadata in PostgreSQL atomically (compensating drop on failure). Expose CRUD and a layer tree for the UI. Frontend uses CodeMirror 6 with SQL syntax highlighting and inline errors.

**Test Strategy:**

Validate valid/invalid SQL and assert sqlglot error positions. Table definition -> DDL snapshot tests. Create table in Doris then introspect information_schema to confirm columns/keys/partition. Simulate Doris failure and assert Postgres metadata is not orphaned. Query mode rejects INSERT/UPDATE/DROP and enforces max rows.

## Subtasks

### 10.1. Create warehouse metadata models and database migrations

**Status:** pending  
**Dependencies:** None  

Add SQLAlchemy models and Alembic migrations for warehouse layers, tables, and columns, including constraints and relationships needed by the modeling APIs.

**Details:**

Implement warehouse_layer (ODS/DWD/DWS/ADS), warehouse_table (layer_id, name, description, doris_model, partition config, key columns, owner, timestamps), and warehouse_column (table_id, name, data_type, nullable, comment, standard_id, ordinal). Add unique constraints for layer/table names and table/column names, indexes for layer and owner lookups, and cascade rules. Include Pydantic schemas for create/update/read responses and seed the four layer records idempotently.

### 10.2. Implement Doris DDL generator and visual builder endpoint

**Status:** pending  
**Dependencies:** 10.1  

Build a service that converts visual table-definition JSON into Doris CREATE TABLE DDL and expose it through the visual builder API.

**Details:**

Create a DDL generator supporting DUPLICATE KEY and UNIQUE KEY models, column definitions with types/nullability/comments, PARTITION BY range/list expressions, and DISTRIBUTED BY HASH with bucket count. Validate required keys, partition columns, and model-specific constraints before rendering. Add POST /api/v1/warehouse/tables/preview or equivalent visual-builder endpoint that accepts table definition JSON and returns generated DDL plus normalized metadata without executing it.

### 10.3. Add sqlglot SQL validation and read-only execution endpoints

**Status:** pending  
**Dependencies:** 10.1  

Implement POST /api/v1/warehouse/sql/validate and POST /api/v1/warehouse/sql/execute with Doris dialect parsing, query-mode safety checks, formatting, and referenced object extraction.

**Details:**

Use sqlglot with dialect='doris' to parse SQL, return formatted SQL and referenced tables/columns, and surface parse errors with line/column positions. In query mode reject DDL/DML and multiple statements. For /execute, allow only read-only SELECT/WITH queries, enforce a configurable LIMIT (default and maximum), execute through the Doris connection, and return columns, rows, row count, and execution metadata. Add structured error responses for syntax, policy, and execution failures.

### 10.4. Implement atomic table creation, CRUD APIs, and layer tree

**Status:** pending  
**Dependencies:** 10.1, 10.2  

Expose warehouse table/column CRUD, layer tree retrieval, and POST /tables that creates the table in Doris while persisting metadata in PostgreSQL atomically.

**Details:**

Implement POST /api/v1/warehouse/tables to generate DDL, execute CREATE TABLE in Doris, and persist warehouse_table/warehouse_column metadata in a PostgreSQL transaction. On Doris or persistence failure, compensate by dropping any created Doris table and roll back PostgreSQL changes. Add list/detail/update/delete endpoints with layer filtering and a GET layer tree endpoint returning ODS/DWD/DWS/ADS with nested tables and columns for the UI.

### 10.5. Build CodeMirror 6 SQL editor and visual builder UI

**Status:** pending  
**Dependencies:** 10.2, 10.3, 10.4  

Create the frontend warehouse modeling experience with a CodeMirror 6 SQL editor, inline validation errors, and a visual table builder that previews generated Doris DDL.

**Details:**

Integrate CodeMirror 6 with SQL syntax highlighting, line numbers, and inline diagnostics from /api/v1/warehouse/sql/validate. Add query-mode execution with result grid and LIMIT feedback. Build a visual table builder form for layer, model, columns, keys, partition, and distribution that calls the preview endpoint and displays generated DDL. Wire table creation, layer tree navigation, and error/success states into the warehouse modeling page.
