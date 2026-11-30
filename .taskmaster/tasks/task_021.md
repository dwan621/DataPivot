# Task ID: 21

**Title:** Model gateway with routing/fallback/quota/cost logging and hybrid RAG knowledge base

**Status:** pending

**Dependencies:** 15

**Priority:** high

**Description:** Implement the OpenAI-compatible model gateway and the platform knowledge base with pgvector + keyword hybrid retrieval, citations and permission filtering.

**Details:**

Gateway: provider/model registry (base_url, api_key encrypted, model name, context window, price per 1k tokens, capabilities, priority), routing policy (task type -> model chain), fallback on timeout/5xx/rate limit, per-key/tenant quota in Redis, cost calculation and model_call_log (tokens, latency, cost, status, request_id). OpenAI-compatible client via httpx; deterministic MockProvider selected by settings/MOCK_MODEL for tests and offline demo; support DeepSeek/Qwen/OpenAI/Claude/Ollama. RAG: knowledge_document (type metadata|metric|standard|sop|retrospective, source_id, acl_tags), knowledge_chunk (content, embedding vector(1536ish), tsvector), ingestion pipeline chunking + embedding via gateway, hybrid retrieval combining pgvector cosine and PostgreSQL full-text with Reciprocal Rank Fusion, optional rerank. Retrieval applies ACL/permission filters before returning chunks; answers must include citations (document/chunk ids, source link). API for gateway config, calls, knowledge upload/search. UI pages for model gateway and knowledge base (task 22 includes UI wiring).

**Test Strategy:**

Fallback test: primary provider returns 503, secondary succeeds and both calls logged with costs. Quota exhaustion -> 429. Mock provider deterministic output. Retrieval test: a query about 回款率 returns metric and SOP chunks with correct citations; a restricted document is excluded for a user without the tag permission. Embedding dimension/version migration test. Cost arithmetic unit tests.

## Subtasks

### 21.1. Model gateway data model, encryption and provider registry

**Status:** pending  
**Dependencies:** None  

Create the database schema and models for the model gateway: provider/model registry with encrypted API keys, routing policy, and model_call_log.

**Details:**

Add SQLAlchemy 2 models and Alembic migration for: model_provider (id, name, base_url, api_key_encrypted, type enum for openai/deepseek/qwen/claude/ollama/mock, enabled, priority); model_definition (id, provider_id FK, model_name, context_window, input_price_per_1k, output_price_per_1k, capabilities JSONB e.g. chat/embedding/rerank, priority, enabled); routing_policy (id, task_type, chain JSONB of model_definition ids, timeout_s, max_retries, enabled); model_call_log (id, request_id uuid, tenant_id, api_key_id, task_type, model_definition_id, prompt_tokens, completion_tokens, total_tokens, latency_ms, cost, status enum success/error/fallback, error_code, created_at, indexes on request_id/tenant_id/created_at). Implement app/core/crypto.py using AES-GCM via pgcrypto or Fernet with a key from settings (ENCRYPTION_KEY) and expose encrypt_api_key/decrypt_api_key helpers; store only ciphertext. Provide a provider base protocol (abstract search_adapter no) with ProviderAdapter Protocol: chat_completion(request) -> response, embeddings(texts), rerank(query, docs). Seed providers/model definitions for OpenAI, DeepSeek, Qwen, Claude (Anthropic via openai-compatible shim), Ollama, and Mock via an idempotent seed script. No secrets are logged or returned by APIs (mask as sk-***last4).

### 21.2. OpenAI-compatible HTTP client, MockProvider and routing with fallback

**Status:** pending  
**Dependencies:** 21.1  

Implement the httpx-based OpenAI-compatible client, a deterministic MockProvider, and the routing engine with timeout/5xx/rate-limit fallback along the configured model chain.

**Details:**

Create app/gateway/client.py using httpx.AsyncClient: POST {base_url}/chat/completions and /embeddings with Bearer api_key, configurable timeout, parse usage prompt/completion tokens, normalize errors (timeout -> GatewayTimeout, 429 -> RateLimited, 5xx -> ProviderUnavailable, 4xx -> BadRequest). Create app/gateway/mock_provider.py: deterministic canned responses and deterministic pseudo-embeddings (e.g. hash-based vector of dimension 1536) selected when settings.MOCK_MODEL is true or provider type is mock; no network calls. Create app/gateway/router.py: resolve task_type -> ordered model chain from routing_policy; try each model in priority order, falling back on timeout/5xx/rate-limit (not on 4xx validation errors); track attempt metadata. Create app/gateway/service.py orchestrator: generate request_id, resolve routing, call adapters, compute cost = (prompt_tokens/1000)*input_price + (completion_tokens/1000)*output_price, persist a model_call_log row per attempt with status and fallback flags, and return normalized ChatResponse with content, model, usage, request_id, attempts. Add settings for MOCK_MODEL, timeouts, and default routing policy bootstrap.

### 21.3. Redis per-key/tenant quota enforcement and 429 handling

**Status:** pending  
**Dependencies:** 21.2  

Implement Redis-backed rate limiting and quota for gateway traffic per API key and per tenant, returning HTTP 429 with retry hints when exhausted.

**Details:**

Use Redis INCR with expiry atomically (Lua script or INCR+EXPIRE pipeline) in app/gateway/quota.py to implement fixed-window counters: key `quota:{tenant_id}:{api_key_id}:{window_start}` and a tenant aggregate `quota:{tenant_id}:{window_start}`. Support configurable limits per api key and tenant (requests/min, tokens/day, cost budget) stored in DB or settings. Enforce before provider dispatch in service.py; on exhaustion return GatewayQuotaExceeded with error code QUOTA_EXCEEDED, remaining/reset headers (X-RateLimit-Limit/Remaining/Reset). Decrement/refund logic not needed, but token usage should be recorded after successful call. Fail-open or fail-closed controlled by settings (default fail-closed with logging). Add a small admin CLI/endpoint to set quotas. Handle Redis unavailability gracefully with a logged warning.

### 21.4. Knowledge base schema, ingestion pipeline and gateway embedder

**Status:** pending  
**Dependencies:** 21.1, 21.2  

Create knowledge_document and knowledge_chunk tables with pgvector and tsvector, and build an ingestion pipeline that chunks and embeds documents through the gateway.

**Details:**

Add migration enabling `CREATE EXTENSION IF NOT EXISTS vector` and models: knowledge_document (id, doc_type enum metadata/metric/standard/sop/retrospective, title, source_id, source_url, acl_tags text[], owner_tenant_id, created_by, created_at, updated_at); knowledge_chunk (id, document_id FK, chunk_index, content, embedding vector(1536), content_tsv tsvector generated via to_tsvector('simple'/'zh' config), token_count, metadata JSONB, GIN index on content_tsv and ivfflat/hnsw index on embedding with cosine ops). Implement app/kb/chunker.py (split by headings/paragraphs with token overlap, max chunk size ~800 tokens). Implement app/kb/ingest.py: accept upload (text/markdown, later file parsers), persist document, chunk, call gateway embeddings endpoint (task_type=embedding routing) in batches, store chunks; idempotent re-ingest by source_id (replace chunks transactionally). Expose admin endpoints POST /api/v1/knowledge/documents (upload/ingest), GET /api/v1/knowledge/documents, DELETE. If pgvector is unavailable fall back gracefully with a clear error. Include a seed script with sample telecom domain docs (回款率 metric, SOP for settlement) tagged with acl_tags.

### 21.5. Hybrid retrieval with RRF, ACL filtering, citations API and config endpoints

**Status:** pending  
**Dependencies:** 21.3, 21.4  

Implement hybrid pgvector + full-text retrieval with Reciprocal Rank Fusion, ACL/permission filtering, citation assembly, and the remaining gateway/knowledge configuration APIs with searches.

**Details:**

Implement app/kb/retrieval.py: embed query via gateway, run vector search (ORDER BY embedding <=> query_vec LIMIT N) and full-text search (content_tsv @@ plainto_tsquery ranked by ts_rank_cd), then combine with Reciprocal Rank Fusion (score = sum 1/(k+rank), k=60). Apply ACL/permission filters in BOTH subqueries BEFORE ranking: only documents whose acl_tags intersect the caller's allowed tag set or where acl_tags empty/public, and matching owner_tenant_id when tenant-scoped. Optional rerank step via gateway rerank capability, enabled by request param. Return chunks with document/chunk ids, title, source_url, snippet and fused score; assemble citations list [{document_id, chunk_id, title, source_url}] and require them on answer payloads (helper build_cited_answer). Endpoints: POST /api/v1/knowledge/search {query, top_k, filters{...}} -> chunks + citations; GET /api/v1/knowledge/documents/{id}; gateway admin endpoints GET/PUT /api/v1/gateway/providers, GET/PUT /api/v1/gateway/routing, GET /api/v1/gateway/calls (paginated, filters), all behind require_permission('gateway.manage'|'knowledge.read' etc). Add service layer for KB CRUD with ACL tag validation.
