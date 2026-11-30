# Task ID: 16

**Title:** M1 frontend pages and end-to-end acceptance (steps 1-4)

**Status:** pending

**Dependencies:** 12, 15

**Priority:** medium

**Description:** Build the React 19 + Ant Design 5 pages for data integration, warehouse modeling, metadata/quality, metrics, data services and operational dashboards, wired to generated API clients.

**Details:**

Add routes under a protected layout: /integration (datasource list/test, ingestion jobs, run history, file upload with mapping preview), /warehouse (layer tree, visual table builder, CodeMirror 6 SQL editor with validate/execute, ETL task list/runs, React Flow lineage graph), /metadata (catalog search, table detail, standards violations), /quality (rules, runs, results trend), /metrics (definition list/detail, query builder with dimension filters and ECharts preview, SQL/caliber display), /services (service + API key management, access logs), /dashboard (ECharts KPI cards and trends). Use TanStack Query for server state, Zustand only for UI state, generated TypeScript client from the OpenAPI contract, AntD tables/forms with error handling from problem+json. Include loading/empty/error states and permission-based menu visibility.

**Test Strategy:**

Vitest + React Testing Library for key components (metric query form, mapping preview, lineage rendering). Playwright E2E covering acceptance steps 1-4: cold start, MySQL+CSV ingestion to ODS, DWD/DWS ETL with lineage, quality rule + metric + metric API + dashboard, asserting visible values. TypeScript build and ESLint pass in CI.

## Subtasks

### 16.1. Set up frontend foundation: generated API client, TanStack Query, Zustand UI stores and protected routed layout

**Status:** pending  
**Dependencies:** None  

Establish the shared frontend infrastructure all six feature areas will build on: wire the OpenAPI-generated TypeScript client, add TanStack Query provider/query-key conventions, a Zustand store limited to pure UI state (sidebar collapse, table density, active filters that are not server state), and the protected layout with permission-based menu visibility for /integration, /warehouse, /metadata, /quality, /metrics, /services and /dashboard.

**Details:**

1) Regenerate/reuse the TypeScript client from the OpenAPI contract produced by the backend tasks; place it under src/api/generated and add a thin src/api/httpClient wrapper that unwraps problem+json (`type`, `title`, `status`, `detail`, `errors[]`) into a normalized ApiError and shows AntD `notification`/`message` on failure. 2) Configure QueryClient with sensible defaults (staleTime ~30s, retry 1, refetchOnWindowFocus false) in src/app/queryClient.ts, export a queryKeys factory per domain, and add mutation helpers that integrate error mapping. 3) Add src/stores/uiStore.ts (Zustand, no server data) for sidebar collapse, theme/density and persisted page filters; add a toast/notification bridge so query errors surface consistently. 4) Extend the existing protected layout (task 30) with nested routes in React Router, each route lazy-loaded and wrapped in a RouteGuard that checks the current user's permissions; build the sidebar from a route/config registry carrying `permission` and `icon`, hiding items the user cannot access and redirecting unauthorized direct navigation to /403. 5) Create reusable presentational components: PageHeader, DataTable wrapper over AntD Table (with pagination/sort/empty state), FormDrawer/ModalForm, LoadingState, EmptyState, ErrorState + a `QueryBoundary` component that maps isLoading/isError/empty to those states. 6) Add i18n key scaffolding and AntD ConfigProvider theme token file shared by all pages.

### 16.2. Implement data integration pages (/integration) and metadata/standards pages (/metadata)

**Status:** pending  
**Dependencies:** 16.1  

Build the datasource management, ingestion job, run history and file upload with mapping preview screens, plus the metadata catalog search, table detail and standards violation views, all backed by the generated client through TanStack Query.

**Details:**

/integration: datasource list (AntD Table with type, host, status) with create/edit drawer and a 'Test connection' action that surfaces backend validation errors via problem+json; ingestion job list with create form (source, target ODS table, mode); run history table filtered by job with status tags and polling via refetchInterval while any run is running; file upload using AntD Upload to MinIO presign/upload endpoint, followed by a mapping preview step that shows inferred source columns -> target columns side by side, lets the user override mappings and types before submitting the ingestion. /metadata: catalog search page with debounced ILIKE search across tables/columns/owners/tags, filter facets by layer and owner, results table linking to detail; table detail page with tabs for columns (type, nullable, comment, linked standard), tags, owner, descriptions and upstream/downstream links; standards violations view listing per-table violations (naming regex, missing comment, disallowed type) with severity badges and a link back to the offending table/column. Use AntD Form validation, disable submit while mutation is pending, invalidate the relevant query keys on success, and render LoadingState/EmptyState/ErrorState everywhere.

### 16.3. Implement warehouse modeling pages (/warehouse): layer tree, visual table builder, CodeMirror SQL editor, ETL runs and React Flow lineage

**Status:** pending  
**Dependencies:** 16.2  

Build the warehouse modeling experience: a layer tree (ODS/DWD/DWS/ADS) navigation, a visual table builder that produces Doris DDL, a CodeMirror 6 SQL editor with validate/execute, ETL task list with run history, and a React Flow lineage graph.

**Details:**

1) Left panel layer tree from warehouse_layer/warehouse_table APIs with search, expandable nodes and route-driven selection. 2) Visual table builder: form for layer, table name, description, Doris model (UNIQUE/DUPLICATE key), partition and distribution keys, and a column editor (add/remove/reorder rows with type, nullable, comment, standard). Submit calls the builder endpoint, shows the generated DDL in a read-only preview with copy/download, then creates the table and invalidates metadata queries. Handle partial failures so Postgres metadata is not left orphaned (show retry/rollback hint from problem+json). 3) SQL editor: CodeMirror 6 with SQL/doris dialect highlighting, mode switch between query and DDL/DML, 'Validate' calling /warehouse/sql/validate and rendering sqlglot formatted SQL or error positions highlighted in the editor, 'Execute' with a result table and row/time footer, and a cancel path for long queries. 4) ETL task list + runs: task form (source/target tables, transform SQL, schedule), run history table with status, duration and log drawer. 5) Lineage: React Flow graph of table/ETL nodes and edges from the lineage endpoint with dagre layout, node click focusing the graph, zoom/fit controls and a legend; guard against empty graphs. Keep server state in TanStack Query; keep selection/zoom/editor pane state in Zustand.

### 16.4. Implement quality pages (/quality) and metrics pages (/metrics) with query builder and ECharts preview

**Status:** pending  
**Dependencies:** 16.3  

Build the quality rule/run/result-trend screens and the metric definition list/detail plus the metric query builder with dimension filters, ECharts preview and SQL/caliber display.

**Details:**

/quality: quality rule list per table/column with type (not_null, unique, range, enum, freshness, custom_sql), threshold and severity, create/edit drawer with type-specific fields and a custom SQL editor reusing the CodeMirror component; trigger a manual run with status polling; runs table with pass/fail counts and a results detail drawer showing failing row samples; results trend chart (ECharts line) of pass rate over time with a date-range picker and table/severity filters. /metrics: definition list with search, owner and certification status; detail page showing definition, caliber/formula text, dimensions, related metrics and the generated SQL; query builder with metric select, dimension filters (multi-select with operators and value inputs), time range and granularity; Preview button runs the metric query API and renders an ECharts chart chosen by result shape (line for time series, bar for categories, table fallback) plus the executed SQL and caliber text in a collapsible panel. Handle loading/empty/error states, disable Preview while pending, and show problem+json error messages inline.

### 16.5. Implement services and dashboard pages, then complete Vitest component tests and Playwright E2E acceptance for steps 1-4

**Status:** pending  
**Dependencies:** 16.4  

Build /services (service and API key management, access logs) and /dashboard (ECharts KPI cards and trends), then finalize the component test suite and the end-to-end acceptance tests covering acceptance steps 1-4 with asserted visible values.

**Details:**

/services: service list with create/edit, a per-service API key management panel (create key, copy once, revoke with confirmation, show last used/status), and an access log table with time range, service and status filters plus pagination. /dashboard: KPI cards fed by the dashboard API (tables, quality pass rate, ingestion throughput, API calls) with trend sparklines and a delta indicator, plus ECharts trend charts (ingestion runs, quality pass rate, metric API calls) with time-range switching, auto-refresh via TanStack Query refetchInterval, and LoadingState/EmptyState/ErrorState for every widget. Then close out acceptance: add Vitest + RTL coverage for the key components (metric query form, mapping preview, lineage rendering, quality trend, dashboard KPI cards) using MSW fixtures, and write Playwright E2E specs for the four acceptance steps — cold start login and menu visibility by permission; MySQL + CSV ingestion ending in an ODS table with visible row counts; DWD/DWS ETL run with lineage edges visible; quality rule + metric query + metric API call + dashboard showing the asserted numeric values. Configure Playwright against the docker-compose stack, use data-testid attributes consistently, and make specs deterministic (seeded data, await explicit UI states rather than fixed sleeps).
