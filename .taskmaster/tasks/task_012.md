# Task ID: 12

**Title:** Table- and column-level lineage capture and graph API

**Status:** pending

**Dependencies:** 11

**Priority:** medium

**Description:** Derive and persist table- and column-level lineage from ETL/warehouse SQL and expose it as a graph for visualization.

**Details:**

Use sqlglot to parse INSERT/CREATE TABLE AS SELECT statements, resolve CTEs and aliases, and map output columns to source columns with expression transformation text. Persist lineage_edge (upstream_type, upstream_id, downstream_type, downstream_id, column_map JSON, task_id, created_at), replacing edges for a task on each successful run. Handle SELECT * by expanding against warehouse_column metadata when available and flag unresolved columns. Provide GET /api/v1/lineage/table/{id}?direction=up|down&depth=3 returning nodes/edges for React Flow, plus GET /api/v1/lineage/column/{id}. Guard against cycles in traversal.

**Test Strategy:**

Unit tests with representative SQL (joins, CTEs, aliases, aggregations, SELECT *) assert exact table and column mappings. Traversal returns expected depth-limited subgraph and terminates on cycles. Re-running a changed task replaces old edges rather than duplicating them.

## Subtasks

### 12.1. Add lineage_edge model, migration, and repository layer

**Status:** pending  
**Dependencies:** None  

Create the lineage_edge persistence model (upstream_type, upstream_id, downstream_type, downstream_id, column_map JSON, task_id, created_at) with indexes, an Alembic migration, and a repository that supports replace-all-edges-for-task semantics.

**Details:**

Define SQLAlchemy model LineageEdge in the metadata models module: id PK, upstream_type/upstream_id (e.g. 'table'|'column'), downstream_type/downstream_id, column_map JSONB holding [{source_column, target_column, transformation}], task_id FK to task (ON DELETE CASCADE), created_at server_default now(). Add unique-ish indexes on (upstream_type, upstream_id) and (downstream_type, downstream_id) plus task_id index for traversal performance. Write Alembic migration revision creating the table and indexes, and a LineageRepository with methods: replace_task_edges(task_id, edges) that deletes existing rows for the task inside a single transaction then bulk-inserts new ones, and fetch_edges_by_node(node_type, node_id, direction) returning upstream or downstream rows. Ensure JSON column_map serialization is stable (sorted keys) so re-runs of identical SQL produce byte-identical rows.

### 12.2. Implement sqlglot lineage extractor for INSERT/CTAS with CTE and alias resolution

**Status:** pending  
**Dependencies:** 12.1  

Build a lineage extraction service that parses ETL/warehouse SQL with sqlglot (dialect='doris'), resolves CTEs, subqueries and aliases, and produces table- and column-level mappings with transformation expression text.

**Details:**

Create lineage/extractor.py exposing extract_lineage(sql: str, task_id) -> LineageExtraction with tables: list[TableMapping] and columns: list[ColumnMapping]. Use sqlglot.parse with dialect='doris'; accept statements of the form INSERT INTO/OVERWRITE <target> SELECT ... and CREATE TABLE <target> AS SELECT ...; skip other statements with a structured warning. Resolve CTEs by building a name->expression scope map, expand subqueries and derived tables, and map aliases to qualified column references. For every output column, walk the projection expression to collect source (table, column) pairs and retain the original SQL text via expression.sql(dialect='doris') as transformation. Handle joins (business columns keep their owning table alias), aggregations (COUNT/SUM etc. keep referenced source columns), literals (no source columns -> mark as constant), and UNION ALL by unioning per-branch sources. Return deterministic ordering of edges and column_map entries.

### 12.3. Handle SELECT * expansion via warehouse_column metadata and flag unresolved columns

**Status:** pending  
**Dependencies:** 12.2  

Extend the extractor so unqualified or qualified star projections expand against warehouse_column metadata, and any column that cannot be resolved is flagged rather than silently dropped.

**Details:**

In the projection walker, detect exp.Star and exp.Column with star; lookup the resolved source tables (from the FROM/join tree) and query WarehouseColumn metadata (grouped by warehouse_table name, cached per extraction call) to expand into concrete source columns. When metadata for a table is missing or the table is not a known warehouse_table, emit a single unresolved marker entry: {source_column: null, target_column: '<table>.*', transformation: 'SELECT *', resolved: false} and add a warnings[] entry with the table name and reason. When metadata exists, generate one column_map entry per expanded column. Also flag columns referenced in expressions that are absent from warehouse_column metadata with resolved=false instead of raising. Keep expansion deterministic by ordering on ordinal position of warehouse_column.

### 12.4. Wire extraction into the task run lifecycle with atomic edge replacement

**Status:** pending  
**Dependencies:** 12.2, 12.3  

Invoke lineage extraction after each successful ETL task run and persist the derived edges, replacing the task's previous edges so changed SQL does not duplicate or leave stale lineage.

**Details:**

Add a lineage service invoked from the task runner success hook (after the platform has marked the run successful) that loads the task's SQL, calls extract_lineage, and calls LineageRepository.replace_task_edges within one transaction. On parse failure, log a warning with the sqlglot error position, record extraction status on the task run (e.g. lineage_status='failed' plus message), and leave previous edges untouched rather than deleting them. On success store lineage_status='ok'. Ensure idempotency: running the same SQL twice yields identical edges (compare by natural key). Guard against tasks whose SQL is unavailable or empty by skipping with a warning.

### 12.5. Expose table and column lineage graph API with depth-limited cycle-safe traversal

**Status:** pending  
**Dependencies:** 12.4  

Implement GET /api/v1/lineage/table/{id}?direction=up|down&depth=3 and GET /api/v1/lineage/column/{id} returning React Flow-compatible nodes and edges, with cycle protection in BFS traversal.

**Details:**

Add router lineage/api.py with Pydantic response schemas LineageGraph {nodes: [{id, type, label, data}], edges: [{id, source, target, label, data:{column_map, task_id}}]}. Node ids must be namespaced like 'table:123' / 'column:456' to avoid collisions. Traversal: iterative BFS from the start node in the requested direction, honoring depth (max 1-10, default 3), tracking a visited set to terminate on cycles, and skipping already-visited nodes. direction query param validated via Enum with up/down only, defaulting up. For column endpoints, edges traverse column-level edges but nodes include their owning table id in data for grouping. Return an empty graph (200) when the node has no lineage, and 404 when the table/column id does not exist. Register the router under /api/v1/lineage.
