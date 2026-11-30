# Task ID: 22

**Title:** Metrics/semantic-layer-driven Q&A agent and AI platform UI

**Status:** pending

**Dependencies:** 14, 21

**Priority:** medium

**Description:** Build the lightweight smart Q&A agent that answers business questions using the semantic layer and governed SQL, returning SQL, chart and caliber citations, plus the model gateway and knowledge base UI.

**Details:**

Q&A flow: classify question -> resolve metric(s) and dimensions from the semantic layer (embedding + keyword match) -> if fully resolvable call the metric API directly; otherwise generate read-only Doris SQL constrained to allowlisted tables/columns validated by sqlglot -> execute with LIMIT and timeout -> choose chart type from result shape (line for time series, bar for categories, table fallback) -> compose answer with caliber text and RAG citations. Use the model gateway for language understanding and narration; never allow raw model SQL to bypass validation. Conversation state persisted per session; follow-up questions reuse prior filters. Endpoints POST /api/v1/qa/ask (JSON or SSE) and GET /api/v1/qa/sessions/{id}. UI: /qa chat page rendering ECharts, SQL (CodeMirror read-only), metric caliber and citations; /ai/gateway model/provider config and call logs; /ai/knowledge document upload, chunk preview and search test.

**Test Strategy:**

Golden test: ask "上季度回款率是多少" -> response contains SQL, a chart spec, the 回款率 caliber and source citations, and the numeric result matches the metric API. Unsafe/ambiguous questions are refused or clarified. Non-permitted table request is blocked. Follow-up filter reuse works. Playwright covers acceptance step 8 and the AI platform pages; SSE streaming test.

## Subtasks

### 22.1. QA orchestration service: question classifier, metric/dimension resolver and session state

**Status:** pending  
**Dependencies:** None  

Create the qa module scaffolding, persistence for conversation sessions, and the first two stages of the QA pipeline: question classification and semantic-layer metric/dimension resolution combining embedding and keyword match.

**Details:**

Add backend/app/qa package with models qa_session (id, tenant_id, user_id, title, created_at, updated_at) and qa_message (id, session_id, role, question, answer, resolved_metric_codes, filters JSONB, sql, chart_spec JSONB, citations JSONB, latency_ms, status, error_code). Implement QuestionClassifier producing a task_type in {metric_lookup, analytic_sql, chitchat, unsafe, ambiguous} using the model gateway with a strict JSON schema plus deterministic keyword heuristics as fallback (so the MockProvider path is stable). Implement MetricResolver: take the classified question, run embedding similarity against metric name/definition/aliases and dimension synonyms via the knowledge base hybrid retriever, merge with exact keyword/alias matches, score and return resolved metrics, dimensions, time granularity and filters; mark the question 'fully_resolvable' when every requested field maps to a governed metric/dimension and no free-form expression is needed. Reuse the Task 14 semantic layer and Task 21 retriever via their service interfaces rather than duplicating logic. Also implement a ConversationState service that loads prior messages, reuses prior filters when the new question omits them, and records clarification turns.

### 22.2. Governed SQL fallback: read-only Doris SQL generation, sqlglot validation and safe execution with chart selection

**Status:** pending  
**Dependencies:** 22.1  

Implement the analytic_sql branch: generate read-only Doris SQL restricted to semantic-layer allowlisted tables/columns, validate it with sqlglot, execute with LIMIT and timeout, and derive a chart spec from the result shape.

**Details:**

Add qa/sql_generator.py that builds SQL from the resolved metric query plan (preferring the Task 14 semantic-layer compiler; the model is only allowed to pick metrics/dimensions/filters through a constrained JSON plan, never to emit raw SQL). Add qa/sql_guard.py using sqlglot with dialect='doris': enforce a single statement, SELECT-only (reject INSERT/UPDATE/DELETE/DDL/UNION of write ops, information_schema, system tables), all tables and columns present in the semantic-layer allowlist, mandatory tenant/data-scope predicate injection, forced LIMIT (default 500, max 5000) and a statement timeout (settings QA_SQL_TIMEOUT_SECONDS default 15). Execution goes through the existing read-only Doris engine/connection pool; map execution errors to user-safe messages without leaking schema. Add qa/chart_selector.py: time dimension -> line, single categorical dimension -> bar, two+ dimensions or >1 numeric measure -> grouped bar or table, non-numeric/row overflow -> table; return an ECharts-compatible spec {type, xField, yFields, series, title}. Never allow model output to bypass these guards.

### 22.3. Answer composer with caliber text and RAG citations, plus POST /qa/ask (JSON+SSE) and GET /qa/sessions/{id} endpoints

**Status:** pending  
**Dependencies:** 22.1, 22.2  

Compose the final grounded answer (narration, SQL, chart spec, metric caliber text, RAG citations) using the model gateway, and expose the QA REST endpoints with JSON and SSE streaming variants.

**Details:**

Add qa/answer_composer.py: assemble AnswerBundle {answer_text, sql, chart_spec, metrics[{code,name,value,unit,caliber_text}], citations[{doc_id,title,snippet,score,url}], refusal_reason?}. Narration is generated by the model gateway with a prompt constrained to the retrieved numbers (no invented figures); when a question is fully_resolvable, the metric API result is used as the numeric source of truth and the SQL is the compiled semantic-layer SQL. Refusals return a structured refusal with a suggested clarification question. Add api/v1/qa.py with POST /api/v1/qa/ask accepting {session_id?, question, options{stream, chart}}, returning either JSON AnswerBundle or text/event-stream emitting events: stage (classify/resolve/validate/execute/compose), delta tokens, and a final answer payload; GET /api/v1/qa/sessions/{id} returns session with ordered messages and pagination. Enforce tenant/auth scoping, request_id propagation, latency and token cost logging via model_call_log, and persist every turn.

### 22.4. QA chat UI with ECharts, read-only SQL viewer, caliber text and citation cards

**Status:** pending  
**Dependencies:** 22.3  

Build the /qa chat page that renders answers as a conversation with charts, read-only SQL, metric caliber panels and citation links, including session history and streaming rendering.

**Details:**

Add frontend route /qa with a chat composer, message list and a right-side context drawer. Components: QaChatMessage (markdown narration, refusal/clarification card with suggested follow-up chips), ChartRenderer using ECharts (line/bar/table fallback driven by chart_spec, responsive resize, empty/error states), SqlViewer using CodeMirror 6 in read-only mode with dialect='sql', copy button and collapsed-by-default, CaliberPanel listing metric name/value/unit and caliber_text from the semantic layer, CitationList rendering RAG citations with title, snippet, score and source link. Support SSE streaming via fetch ReadableStream (progressive stage indicator: classifying/resolving/validating/executing/composing), session list sidebar backed by GET /qa/sessions/{id} with pagination, follow-up questions reusing the current session_id, and persisted session state across reloads. Follow existing design system, add loading skeletons and error toasts, and cover i18n strings.

### 22.5. AI platform UI: model gateway/provider config with call logs and knowledge base upload/chunk preview/search test

**Status:** pending  
**Dependencies:** 22.1, 22.3  

Build the /ai area with two pages: model gateway configuration and call logs, plus knowledge base document management with upload, chunk preview and retrieval search testing.

**Details:**

Add routes /ai/gateway and /ai/knowledge. Gateway page: provider/model registry table (name, base_url, masked api_key with rotate action, model, context window, price per 1k tokens, capabilities, priority, enabled), create/edit dialogs with client-side validation, routing policy editor mapping task_type -> ordered model chain, quota display per key/tenant, and a call-log table with filters (time range, model, status, request_id) showing tokens, latency, cost and status derived from model_call_log; a 'test connection' action calling the gateway health/test endpoint. Knowledge page: document list with upload (drag-drop, PDF/Markdown/DOCX/TXT), ingestion status polling, chunk preview drawer showing chunk text, index, token count and embedding status, delete/reindex actions, and a search test panel that runs the hybrid retriever and shows ranked chunks with scores and citations plus permission-filter behavior indicator. Wire all calls through the typed API client, add permission guards (admin-only config), loading/error/empty states and i18n.
