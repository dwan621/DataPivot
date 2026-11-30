# Task ID: 14

**Title:** Metrics platform, lightweight semantic layer and metric API

**Status:** pending

**Dependencies:** 11, 13

**Priority:** high

**Description:** Define governed metrics with calculation caliber, dimensions and source models, compile them to SQL through a lightweight semantic layer and expose a parameterized metrics API.

**Details:**

Models: metric (code, name, definition, caliber_text, formula/aggregation, source_model, dimensions[], filters, unit, owner, version, status), metric_dimension, metric_source join. Semantic layer maps logical fields (project, org, customer, month) to physical DWS/ADS columns and join paths; compile metric + requested dimensions + filters into Doris SQL using sqlglot or a controlled Jinja builder with identifier allowlists. Seed core metrics: 合同额, 产值/完成率, 结算额, 回款额, 回款率, 成本, 毛利率. Endpoints: GET /api/v1/metrics, GET /api/v1/metrics/{code}, POST /api/v1/metrics/{code}/query {dimensions, filters, timeRange} -> {sql, columns, rows, caliber}. Cache results briefly in Redis keyed by normalized query. Record metric lineage to source table.

**Test Strategy:**

Golden SQL tests per metric and dimension combination. Query 回款率 for a period and verify value equals a hand-computed SQL result. Invalid dimension/filter identifier returns 422 (no SQL injection). Unauthorized data scope is filtered. Response includes the caliber text and generated SQL.

## Subtasks

### 14.1. Create metric governance models and Alembic migration

**Status:** pending  
**Dependencies:** None  

Define SQLAlchemy 2 models for metric, metric_dimension, metric_source (plus optional metric_version history) with ownership, versioning and status fields, and generate the Alembic migration.

**Details:**

Create app/models/metric.py with: metric(id, code UNIQUE, name, definition TEXT, caliber_text TEXT, aggregation ENUM(sum/avg/count/distinct_count/ratio/custom), formula TEXT, source_model, unit, owner, version INT default 1, status ENUM(draft/published/deprecated), created_at, updated_at, created_by). metric_dimension(id, metric_id FK, logical_field, physical_column, table_alias, agg_hint, sort_order, is_default, UNIQUE(metric_id, logical_field)). metric_source(id, metric_id FK, source_table, source_alias, join_path TEXT/JSON, join_type, is_primary, UNIQUE(metric_id, source_table)). Add indexes on metric.code, metric.status, metric_dimension.metric_id. Use JSONB/JSON for filters defaults if the project uses PostgreSQL metadata DB (confirm via existing config). Generate migration with alembic revision --autogenerate, verify upgrade/downgrade on a fresh DB. Keep naming conventions consistent with existing Task 11 metadata models.

### 14.2. Implement semantic layer registry mapping logical fields to physical DWS/ADS columns

**Status:** pending  
**Dependencies:** 14.1  

Build the semantic layer module that resolves logical dimension names (project, org, customer, month, region, category, etc.) to physical table/column mappings and join paths, with identifier allowlists.

**Details:**

Create app/semantic/registry.py exposing SemanticLayer with: get_field(logical_name) -> FieldMapping(table, alias, column, data_type, default_agg); list_dimensions(); resolve_join_path(base_alias, target_alias) using a declared join graph (DWS/ADS tables such as dws_project_metric_df, ads_contract_summary, dim_project, dim_org, dim_customer, dim_date). Load base mappings from config/YAML (app/semantic/mappings.yaml) merged with per-metric metric_dimension/metric_source overrides. Maintain ALLOWED_TABLES and ALLOWED_COLUMNS sets derived from mappings plus DWS/ADS physical schemas. Raise SemanticLayerError (mapped to HTTP 422) for unknown logical fields. Provide a validation helper is_allowed_identifier() used by the compiler. Include unit tests for alias resolution and cycle-free join path building.

### 14.3. Build SQL compiler with allowlist validation and time/filter rendering

**Status:** pending  
**Dependencies:** 14.2  

Compile a metric definition plus requested dimensions, filters and timeRange into a parameterized Doris SQL statement (sqlglot-validated or controlled Jinja) that is safe against injection.

**Details:**

Create app/semantic/compiler.py: compile_metric(metric, dimensions, filters, time_range) -> CompiledQuery(sql, params, columns, resolved_dimensions). Steps: (1) validate every logical dimension/filter key against the semantic layer, reject unknown identifiers with 422; (2) resolve source tables and join paths from metric_source; (3) build SELECT list: dimension columns plus aggregated measure (SUM/AVG/ratio formula with explicit division guards and numeric casts); (4) render WHERE from whitelisted filter operators (=, !=, in, between, >=, <=, like) using bound parameters, never string interpolation; (5) apply timeRange on the configured month/date column; (6) GROUP BY dimensions, add deterministic ORDER BY; (7) always append a LIMIT guard (e.g. 10000, configurable) and inspect sqlglot-parseable output, asserting only SELECT statements and allowlisted tables/columns. Use a controlled Jinja template with autoescape off but identifier-substitution filters that only emit pre-validated names. Support ratio metrics (回款率, 毛利率, 完成率) via numerator/denominator expressions stored in metric.formula.

### 14.4. Seed core metrics and implement parameterized metrics API endpoints

**Status:** pending  
**Dependencies:** 14.3  

Seed the seven core metrics with caliber text, dimensions and source models, then expose GET /api/v1/metrics, GET /api/v1/metrics/{code} and POST /api/v1/metrics/{code}/query returning sql, columns, rows and caliber.

**Details:**

Add app/seeds/metrics_seed.py (or Alembic data migration) creating published metrics: 合同额, 产值, 完成率, 结算额, 回款额, 回款率, 成本, 毛利率 with formula/aggregation, source_model, unit, owner, version=1, status=published, caliber_text describing calculation rules, plus their metric_dimension and metric_source rows. Implement app/api/v1/metrics.py: list endpoint with pagination and status filter; detail endpoint returning definition, caliber_text, dimensions, sources; query endpoint accepting {dimensions: string[], filters: object, timeRange: {start, end} | {preset}}, resolving the metric by code (404 if missing/not published), compiling SQL, executing against Doris via the existing async Doris client (Task 13) with statement timeout and row limit, and returning {sql, columns, rows, caliber, effectiveFilters, rowCount, elapsedMs}. Enforce data-scope authorization by injecting mandatory org/project scope predicates for the caller's permitted scope. Handle errors: 404 unknown metric, 422 invalid dimension/filter, 400 bad time range, 502 upstream Doris failure. Wire router into the main app.

### 14.5. Add Redis query cache and metric lineage recording

**Status:** pending  
**Dependencies:** 14.4  

Cache normalized metric query results briefly in Redis and record metric lineage from each metric to its source tables and columns on publish and on query.

**Details:**

Create app/services/metric_cache.py: normalize the query request (sorted dimensions, canonical filter/timeRange ordering), build key metric:{code}:v{version}:{sha256(normalized_json, data_scope)} with TTL from config (default 60-120s), store JSON {columns, rows, sql, caliber, cachedAt}. Invalidate by metric code + version prefix on metric update/publish. Integrate into the query endpoint: cache hit returns payload with cached=true; add ?refresh=true bypass. Create app/services/lineage.py: on seed/publish and on execution, upsert lineage edges metric -> source_table / source_column (plus org scope) into a metric_lineage table or existing lineage store (align with Task 11 catalog if present); expose GET /api/v1/metrics/{code}/lineage. Ensure cache keys are scoped by the caller's data scope so unauthorized rows are never served. Add a small unit test with fakeredis and an integration test that the second identical query is served from cache (assert Doris call count == 1).
