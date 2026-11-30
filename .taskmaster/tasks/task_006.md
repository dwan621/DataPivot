# Task ID: 6

**Title:** Data source management with encrypted credentials and connection tests

**Status:** pending

**Dependencies:** 3 ⛔, 4

**Priority:** high

**Description:** Provide CRUD APIs and UI-ready services for registering MySQL, Doris, file/MinIO and API data sources, encrypting secrets, testing connectivity and introspecting schemas.

**Details:**

Alembic migration for data_source (id, name, type enum, host, port, database, username, encrypted_password, extra_json, status, created_by, timestamps). Encrypt credentials with cryptography.Fernet using a key from settings (never returned by APIs; mask in logs). Repository/service layer using SQLAlchemy 2 async/sync engine factory with pooled connections and timeouts. Endpoints: POST/GET/PUT/DELETE /api/v1/data-sources, POST /{id}/test, GET /{id}/schemas, GET /{id}/tables?schema=. Guard with RBAC permission codes (datasource:read/write). Test connection executes `SELECT 1` for SQL sources and `list_buckets`/prefix check for MinIO. Introspection reads information_schema. Record audit log for create/update/delete/test.

**Test Strategy:**

pytest with the compose MySQL and Postgres: create source, test connection 200, wrong password -> 200 with healthy=false and sanitized error, schema/table introspection returns expected tables, secrets never appear in responses or logs, RBAC denial for a role lacking permission, audit rows created.

## Subtasks

### 6.1. Add data_source model, type enum and Alembic migration

**Status:** pending  
**Dependencies:** None  

Create the SQLAlchemy model and Alembic migration for the data_source table, including the source type enum, status field, ownership and audit timestamps.

**Details:**

Add app/models/data_source.py with a DataSource model: id (PK), name (unique, indexed), type (enum: mysql, doris, minio/file, api), host, port, database, username, encrypted_password (Text), extra_json (JSONB/JSON, nullable), status (enum: unknown/healthy/unhealthy, default unknown), created_by (FK to user), created_at/updated_at with server defaults and onupdate. Create Alembic revision (down_revision = current head) that creates the enum types and table with the necessary indexes (unique on name, index on type, index on created_by). Ensure downgrade drops table and enums cleanly. Keep encrypted_password nullable for minio/api sources that use extra_json only. Use SQLAlchemy 2 typed declarative style (Mapped/mapped_column).

### 6.2. Implement Fernet credential encryption util and sanitized logging

**Status:** pending  
**Dependencies:** 6.1  

Build an encryption/decryption utility backed by cryptography.Fernet using a key loaded from settings, plus helpers to serialize/deserialize secret payloads and mask them in logs and API output.

**Details:**

Add app/core/crypto.py with encrypt_secret(plaintext: str) -> str and decrypt_secret(token: str) -> str using Fernet with DATA_SOURCE_ENCRYPTION_KEY from settings; validate key format at startup and fail fast if missing/invalid in non-test envs. Provide encrypt_dict/decrypt_dict helpers that JSON-serialize a secret payload (password, access_key, secret_key, api_token) then encrypt it into encrypted_password. Add a log filter/formatter that redacts keys matching password|secret|token|access_key from log records. Add a Pydantic model change note: response models must never expose encrypted_password. Extend .env.example and settings with the new key.

### 6.3. Implement data source repository, service and engine factory

**Status:** pending  
**Dependencies:** 6.1, 6.2  

Create the repository and service layer for data source CRUD plus a pooled SQLAlchemy engine factory with timeouts supporting MySQL, Doris and Postgres-compatible sources.

**Details:**

Add app/repositories/data_source_repository.py with async CRUD (create, get, list with pagination/filter by type/status, update, delete by id) on the async session. Add app/services/data_source_service.py that: validates input per type, encrypts secrets before persisting, decrypts only when building connection URIs, and never returns secrets in domain objects. Add app/db/engine_factory.py building per-source engines keyed by data source id (cache dict), using create_engine/create_async_engine with pool_size, max_overflow, pool_pre_ping, connect_args connect_timeout/read_timeout, and proper URL encoding via sqlalchemy URL.create. Handle minio sources via a minio client factory and api sources via httpx client with timeout. Invalidate cached engine on update/delete.

### 6.4. Expose CRUD, connection test and schema/table introspection endpoints with RBAC

**Status:** pending  
**Dependencies:** 6.3  

Implement the /api/v1/data-sources router: POST/GET/PUT/DELETE plus POST /{id}/test, GET /{id}/schemas and GET /{id}/tables?schema=, guarded by RBAC permission codes.

**Details:**

Add app/api/v1/data_sources.py with Pydantic request/response schemas that omit secrets (masked password placeholder on output). Enforce permissions datasource:read for GET endpoints and datasource:write for POST/PUT/DELETE/test using the existing RBAC dependency. Implement test_connection: SELECT 1 for mysql/doris, list_buckets or prefix check for minio, HTTP HEAD/GET with timeout for api; return {healthy: bool, latency_ms, error: sanitized message}. Implement introspection: query information_schema.schemata and information_schema.tables filtered by schema for SQL sources; bucket/prefix listing for minio. Update data_source.status based on test result. Sanitize errors to strip credentials/host details before returning.

### 6.5. Record audit logs for data source operations and add end-to-end test suite

**Status:** pending  
**Dependencies:** 6.4  

Persist audit log entries for create/update/delete/test actions and consolidate the full pytest acceptance suite covering encryption, RBAC, introspection and audit.

**Details:**

Hook the existing audit log service into data source create/update/delete/test calls, storing actor id, action (datasource.create/update/delete/test), resource id, and a diff/metadata blob that excludes secrets. Ensure audit writes happen in the same transaction as the mutation where appropriate, and failures to test connections still record the test attempt. Write tests/test_data_sources.py covering the full acceptance flow against compose MySQL/Postgres, plus a caplog assertion that plaintext secrets never appear in logs. Document the endpoints and permission codes in the OpenAPI descriptions so the generated TS client stays in sync.
