# Task ID: 15

**Title:** Data service gateway, API keys, rate limit/cache/logging and preset ops dashboards

**Status:** pending

**Dependencies:** 14

**Priority:** high

**Description:** Expose governed data services with API key auth, rate limiting, caching, access logs and generated OpenAPI, plus preset operational dashboards backed by ADS tables.

**Details:**

Models: data_service (name, path, type metric|sql, definition, params schema, cache_ttl, rate_limit, status), api_key (hashed key, owner, scopes, expires_at, revoked_at), service_access_log. Gateway endpoint /api/v1/ds/{service_path} authenticates X-API-Key (SHA-256 hash lookup, constant-time compare), enforces Redis sliding-window rate limit per key/service, serves Redis cache with TTL, injects row-level data permission filters, and logs latency/status/rows (never secrets). Generate OpenAPI fragments per service dynamically. Build ADS tables/views for dashboard cards (contract amount trend, completion rate, settlement, receipt rate, cost/gross margin by org/customer) and GET /api/v1/dashboard/overview + /trends endpoints. Provide API for service/key management with RBAC.

**Test Strategy:**

Valid key returns 200; missing/revoked/expired key returns 401. Exceed rate limit -> 429 with Retry-After. Second identical call is served from cache (assert via log/cache hit counter). Access log rows written and sanitized. Dashboard endpoints return values matching direct Doris queries. OpenAPI document includes the service path and params schema.

## Subtasks

### 15.1. Create data service, API key and access log models with Alembic migrations

**Status:** pending  
**Dependencies:** None  

Add SQLAlchemy 2 declarative models and Alembic migrations for data_service, api_key and service_access_log, including indexes and constraints needed by the gateway.

**Details:**

Create app models: data_service (id, name unique, path unique, type enum metric|sql, definition JSON/text, params_schema JSON, cache_ttl int default 0, rate_limit int, status enum draft|active|disabled, owner_id, timestamps); api_key (id, name, key_prefix, key_hash unique SHA-256 of raw key, owner_id, scopes JSON array, expires_at, revoked_at, last_used_at, timestamps); service_access_log (id, service_id, api_key_id, request_id, method, path, status_code, latency_ms, row_count, cache_hit bool, client_ip, error_code, created_at) with BRIN/btree indexes on created_at and (service_id, created_at). Never store raw keys. Add Alembic migration(s) that create tables, enums, FKs and indexes, plus a downgrade path. Expose model-level helpers for enum values and JSON defaults.

### 15.2. Implement service and API key management APIs with scoped RBAC and key lifecycle

**Status:** pending  
**Dependencies:** 15.1  

Build CRUD endpoints for data services and API keys, including secure key generation, rotation, revocation and RBAC-protected access with scope validation.

**Details:**

Add /api/v1/admin/data-services (list/create/get/update/delete, activate/disable) and /api/v1/admin/api-keys (create returns raw key exactly once, list with prefix only, rotate, revoke). Enforce RBAC permissions (e.g. ds:read, ds:write, ds:key:manage) via existing permission dependencies, and restrict non-admin owners to their own keys/services. Generate keys as secrets.token_urlsafe(32) with an 8-char key_prefix for lookup UX; store SHA-256 hash only; validate scopes against an allowlist of service paths or categories; reject setting expires_at in the past. Validate service definitions (metric must reference an allowed metric, sql must be a single read-only SELECT with no DDL/DML keywords) and params_schema as valid JSON Schema. Return 409 on duplicate path/name and 404 on unknown ids.

### 15.3. Build gateway endpoint with API key auth, Redis rate limiting, caching, param validation, row-level filters and sanitized access logging

**Status:** pending  
**Dependencies:** 15.1, 15.2  

Implement /api/v1/ds/{service_path} that authenticates X-API-Key, enforces a Redis sliding-window rate limit, serves Redis cache with TTL, validates params, injects data permission filters, executes metric or SQL services and logs sanitized access records.

**Details:**

Auth: parse X-API-Key, compute SHA-256, look up by hash, use hmac.compare_digest for constant-time comparison, resolve owner scopes and check service access; return 401 with WWW-Authenticate for missing/invalid/revoked/expired keys. Rate limit: Redis sorted-set sliding window keyed by (api_key_id, service_id) over 60s using the service rate_limit; on exceed return 429 with Retry-After and X-RateLimit-Remaining/Reset headers. Cache: key on service_path + canonicalized sorted params + effective permission scope/tenant; store JSON payload with TTL from cache_ttl; on hit set X-Cache: HIT and log cache_hit=true. Params: validate incoming query/body params against params_schema, reject unknown params with 422. Execution: metric type resolves a registered metric function; sql type executes a read-only query on Doris with parameter binding and mandatory tenant/org/customer row-level filters derived from the key owner's data permissions; enforce a row limit. Logging: write service_access_log (latency, status, row_count, cache_hit, request_id, client_ip) with secrets and raw params values redacted; log errors without stack traces to the client. Always emit X-Request-ID.

### 15.4. Generate per-service OpenAPI fragments dynamically and expose gateway documentation

**Status:** pending  
**Dependencies:** 15.3  

Dynamically build OpenAPI 3.1 fragments for each active data service from its params_schema and metadata, and serve them through a documentation endpoint for consumers.

**Details:**

Create a generator that maps a data_service into an OpenAPI path item at /api/v1/ds/{service_path}: GET with parameters derived from params_schema (required/optional, type, format, description), X-API-Key security scheme (type apiKey, in header), standard 200 response with a data/rows envelope plus 401/403/422/429/5xx responses with Retry-After headers, tags, summary and description from the service record. Merge fragments into a single document served at /api/v1/ds/openapi.json (public, no secrets) and render a read-only docs page; include only services with status=active and filter by caller permission when authenticated. Ensure the fragment updates automatically when a service is edited (no static files), cache the merged doc in-process with invalidation on service changes, and validate each generated fragment against the OpenAPI schema in tests.

### 15.5. Build ADS tables/views and preset operational dashboard endpoints (overview, trends)

**Status:** pending  
**Dependencies:** 15.1  

Create ADS-layer Doris tables/views for contract amount trend, completion rate, settlement, receipt rate and cost/gross margin by org/customer, and expose GET /api/v1/dashboard/overview and /api/v1/dashboard/trends with permission filtering.

**Details:**

Add Doris ADS DDL (Unique/Aggregate key models) and a scheduled or SQL-driven refresh from DWD/source tables: ads_contract_amount_trend (month, org_id, customer_id, contract_amount, signed_count), ads_project_completion (project_id, org_id, completion_pct, milestone, snapshot_date), ads_settlement_summary (period, org_id, settled_amount, contract_amount, settlement_rate), ads_receipt_summary (period, org_id, received_amount, receivable_amount, receipt_rate), ads_profit_summary (period, org_id, customer_id, cost_amount, revenue_amount, gross_margin). Implement GET /api/v1/dashboard/overview?org_id=&customer_id=&period= returning cards (contract_amount, completion_rate, settled_amount, receipt_rate, cost, gross_margin) and GET /api/v1/dashboard/trends?metric=&granularity=month returning series, both applying row-level org/customer data permissions from the current user and returning 400 for unsupported metric/granularity. Add repository/service layer, response schemas and caching with short TTL.
