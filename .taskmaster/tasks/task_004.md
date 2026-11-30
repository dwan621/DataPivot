# Task ID: 4

**Title:** MySQL source schema for telecom project operations

**Status:** pending

**Dependencies:** 3 ⛔

**Priority:** high

**Description:** Create the MySQL 8.4 source database schema covering organizations, customers, projects, contracts, progress, settlement, receipts and costs for the communications engineering domain.

**Details:**

Create SQLAlchemy 2 declarative models under app/source_models/ or raw init SQL at deploy/mysql/init/01_schema.sql. Tables: org (id, name, region, level), customer (id, name, industry, credit_level), project (id, project_no, org_id, customer_id, name, category, status, budget_amount, start_date, end_date), contract (id, project_id, contract_no, amount, sign_date, status), project_progress (id, project_id, report_date, completion_pct, milestone), settlement (id, project_id, period, settled_amount, audit_status), receipt (id, project_id, settlement_id, receipt_date, amount, method), project_cost (id, project_id, cost_type, cost_date, amount, vendor). Use BIGINT PKs, DECIMAL(18,2) amounts, DATETIME created_at/updated_at (updated_at auto-update for incremental extraction), FK indexes, unique business keys, soft-delete flag. Provide idempotent DDL guarded by IF NOT EXISTS and a `make mysql-schema` target. Keep names snake_case and documented in the metadata catalog later.

**Test Strategy:**

Apply the schema to a fresh MySQL 8.4 container; assert tables, FKs, unique indexes and updated_at trigger/ON UPDATE behavior via information_schema. Insert/update/delete sample rows to verify constraints. Re-running the init script must not error.

## Subtasks

### 4.1. Create idempotent MySQL 8.4 DDL skeleton with org and customer tables

**Status:** pending  
**Dependencies:** None  

Create deploy/mysql/init/01_schema.sql as the single source of truth for the telecom project-operations source schema. Establish file conventions and create the foundational org and customer tables with BIGINT PKs, DECIMAL(18,2) where relevant, created_at/updated_at columns with ON UPDATE CURRENT_TIMESTAMP, soft-delete flags, unique business keys and FK indexes, all guarded by IF NOT EXISTS.

**Details:**

Add file header documenting MySQL 8.4 target, charset utf8mb4_0900_ai_ci, engine InnoDB and naming conventions (snake_case, <entity>_no for business keys, is_deleted TINYINT(1) DEFAULT 0). Use `CREATE DATABASE IF NOT EXISTS datapivot_source` and `USE datapivot_source`. Create `org` (id BIGINT UNSIGNED AUTO_INCREMENT PK, name VARCHAR(128) NOT NULL, region VARCHAR(64), level TINYINT, is_deleted TINYINT(1) NOT NULL DEFAULT 0, created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, unique key uk_org_name (name)) and `customer` (id, name VARCHAR(128) NOT NULL, industry VARCHAR(64), credit_level VARCHAR(16), is_deleted, created_at, updated_at, unique key uk_customer_name). Add indexes on region/industry as appropriate. Every statement must be preceded with `CREATE TABLE IF NOT EXISTS` so the script can be re-run safely. No destructive DDL (no DROP).

### 4.2. Add project and contract tables with foreign keys and unique business keys

**Status:** pending  
**Dependencies:** 4.1  

Append the core transactional tables project and contract to deploy/mysql/init/01_schema.sql, wiring org_id and customer_id foreign keys with backing indexes, unique project_no / contract_no business keys, status enums, and DECIMAL(18,2) budget/contract amounts.

**Details:**

Create `project` with id BIGINT UNSIGNED PK, project_no VARCHAR(64) NOT NULL (unique key uk_project_no), org_id BIGINT UNSIGNED NOT NULL, customer_id BIGINT UNSIGNED NOT NULL, name VARCHAR(200) NOT NULL, category VARCHAR(64), status VARCHAR(32) NOT NULL DEFAULT 'planning', budget_amount DECIMAL(18,2) NOT NULL DEFAULT 0.00, start_date DATE, end_date DATE, is_deleted, created_at, updated_at ON UPDATE CURRENT_TIMESTAMP. Add FK indexes idx_project_org (org_id), idx_project_customer (customer_id), idx_project_status_updated (status, updated_at) and constraints fk_project_org REFERENCES org(id), fk_project_customer REFERENCES customer(id) with ON DELETE RESTRICT. Create `contract` with id, project_id BIGINT UNSIGNED NOT NULL, contract_no VARCHAR(64) NOT NULL (unique uk_contract_no), amount DECIMAL(18,2) NOT NULL DEFAULT 0.00, sign_date DATE, status VARCHAR(32) NOT NULL DEFAULT 'draft', is_deleted, timestamps, FK index idx_contract_project (project_id), constraint fk_contract_project REFERENCES project(id), plus idx_contract_status_updated (status, updated_at) to support incremental extraction. Keep all DDL idempotent and snake_case.

### 4.3. Add progress, settlement, receipt and project_cost tables

**Status:** pending  
**Dependencies:** 4.2  

Append the remaining operational tables project_progress, settlement, receipt and project_cost to deploy/mysql/init/01_schema.sql with correct FKs to project/settlement, DECIMAL(18,2) amounts, unique business keys where applicable, soft-delete flags and updated_at auto-update for incremental extraction.

**Details:**

project_progress: id, project_id NOT NULL, report_date DATE NOT NULL, completion_pct DECIMAL(5,2) NOT NULL DEFAULT 0.00 (CHECK between 0 and 100), milestone VARCHAR(200), timestamps; unique uk_progress_project_date (project_id, report_date); idx_progress_project (project_id) + FK to project. settlement: id, project_id NOT NULL, period VARCHAR(16) NOT NULL, settled_amount DECIMAL(18,2) NOT NULL DEFAULT 0.00, audit_status VARCHAR(32) NOT NULL DEFAULT 'pending', timestamps; unique uk_settlement_project_period (project_id, period); FK + index. receipt: id, project_id NOT NULL, settlement_id NULL (nullable, but indexed), receipt_date DATE NOT NULL, amount DECIMAL(18,2) NOT NULL, method VARCHAR(32), timestamps; FKs to project and settlement, idx_receipt_project, idx_receipt_settlement, idx_receipt_date. project_cost: id, project_id NOT NULL, cost_type VARCHAR(64) NOT NULL, cost_date DATE NOT NULL, amount DECIMAL(18,2) NOT NULL, vendor VARCHAR(128), timestamps; FKs to project, idx_cost_project, idx_cost_type_date (cost_type, cost_date). All CREATE TABLE IF NOT EXISTS, all indexes explicit and named, updated_at ON UPDATE CURRENT_TIMESTAMP on every table.

### 4.4. Add make mysql-schema target, idempotent wrapper and schema documentation

**Status:** pending  
**Dependencies:** 4.3  

Wire the DDL into the developer workflow: add a `mysql-schema` Makefile target that applies deploy/mysql/init/01_schema.sql to the local MySQL 8.4 container, ensure auto-update behavior is explicit, and document every table/column in the metadata catalog stub for downstream ingestion.

**Details:**

Add a Makefile target `mysql-schema` that runs the init SQL through `docker compose exec -T mysql` (or `mysql` client against MYSQL_PORT) using the credentials from infra/images.env/env vars, echoing the applied file and exiting non-zero on SQL error. Verify updated_at ON UPDATE CURRENT_TIMESTAMP is present on every table so incremental extraction by updated_at works; verify an `ALTER TABLE ... MODIFY` is unnecessary (the DDL is authoritative). Add docs/schema/source_mysql.md (or extend the metadata catalog stub referenced by the task) listing each table, its business key, amount columns, soft-delete semantics, FK graph, and intended incremental watermark column (updated_at). Keep the script a no-op safe re-run (IF NOT EXISTS everywhere) and mention it in README quickstart.

### 4.5. Add automated schema verification test for tables, FKs, indexes and updated_at

**Status:** pending  
**Dependencies:** 4.4  

Write an automated verification script/pytest that applies the schema to a fresh MySQL 8.4 container and asserts tables, foreign keys, unique indexes, soft-delete defaults, updated_at ON UPDATE behavior and constraint enforcement, including a re-run idempotency check.

**Details:**

Create tests/schema/test_mysql_source_schema.py (or scripts/verify_mysql_schema.py invoked from `make test-schema`) that: (1) starts or connects to a throwaway MySQL 8.4 instance seeded from deploy/mysql/init/01_schema.sql, (2) queries information_schema.TABLES/COLUMNS/STATISTICS/KEY_COLUMN_USAGE/REFERENTIAL_CONSTRAINTS to assert the 8 tables exist, every amount column is DECIMAL(18,2), PKs are BIGINT, unique business keys exist, FK indexes exist, is_deleted defaults to 0, (3) inserts sample rows, updates a row and asserts updated_at advanced via EXTRA='on update CURRENT_TIMESTAMP' and actual value change, then deletes/soft-deletes and verifies constraints, (4) executes the init script a second time and asserts exit code 0 with no changes to table count. Wire it into CI alongside the compose lite smoke job.
