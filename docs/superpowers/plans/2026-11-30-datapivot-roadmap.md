> **范围变更（2026-12-01）**：项目已收缩为纯数据中台，M2 运维 Agent 与 M3 AI 中台及其代码、测试、页面、文档已移除。以下 M2/M3 内容仅保留为历史记录。

# DataPivot Implementation Roadmap (M0–M4)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a locally runnable, Agent-native data middle platform reference implementation that demonstrates the full path from source data ingestion through Doris warehousing, governance, metrics, data services, and dashboards, to an approval-gated ops-autonomy Agent and a lightweight Q&A Agent.

**Architecture:** A modular-monolith FastAPI backend with Celery workers, React/AntD frontend, PostgreSQL metadata + pgvector, Apache Doris warehouse, MySQL source, MinIO object storage, Redis, and a scheduler abstraction with local (lite) and DolphinScheduler (full) adapters. The Agent runtime is a LangGraph state machine over a custom tool registry with evidence validation, risk-tiered approvals, and persisted traces.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Celery, Pydantic 2, LangGraph, sqlglot, pgvector; React 19, TypeScript, Vite, Ant Design 5, ECharts, React Flow, CodeMirror 6, TanStack Query, Zustand; PostgreSQL 16, MySQL 8.4, Apache Doris, MinIO, Redis 7, Apache DolphinScheduler.

**Spec:** `docs/requirements.md`, `docs/architecture.md`, `docs/data-model.md`, `docs/agent-design.md`, `docs/ui-pages.md`

## Global Constraints

- Python 3.12 in containers (host Python may differ); Node 24; pnpm 11.
- PostgreSQL 16, MySQL 8.4, Redis 7, MinIO (pin image in M0 Task 1).
- Apache Doris 3.x latest stable and Apache DolphinScheduler 3.x latest stable: verify official image compatibility and pin exact tags in M0 Task 1. Do not use floating `latest` tags in commits.
- React 19, Ant Design 5, ECharts 5, React Flow 12, CodeMirror 6.
- Docker Compose profiles: `lite` (no DolphinScheduler) and `full` (adds DolphinScheduler API/Master/Worker/Alert + ZooKeeper).
- All UI text and documentation in Chinese; code identifiers, API fields, and DB columns in English.
- Synthetic data only; no production or customer data. Fixed seed for reproducibility.
- Local accounts + JWT; RBAC + table/column data permissions; no SSO in v1.
- LLM access via OpenAI-compatible providers + deterministic Mock; all tests use Mock, never the network.
- Agent tool risk tiers: L0 auto, L1 policy/approval, L2 plan approval + step confirmation. No change-class tools (DDL/ETL/metric/API edits) in v1.
- Every non-hypothesis diagnosis conclusion must cite existing evidence IDs; server-side validation.
- All secrets via `.env`; `.env.example` only; never commit real keys.
- Windows 11 + Docker Desktop must be supported; amd64 images.
- No shared code, dependencies, or config with the sibling `pa` project.

## Review Focus

These are the failure modes most likely to bite a user of this software; each must be covered by a test in the owning milestone plan:

1. **Doris/DolphinScheduler resource exhaustion on Windows Docker Desktop** — `make up-lite` or `make up-full` hangs or OOMs; expected behavior is a clear preflight warning and documented memory floors.
2. **DolphinScheduler API drift across versions** — publish/trigger/log/backfill calls fail after an image bump; expected behavior is adapter contract tests against a recording/fake and a pinned version.
3. **LLM non-determinism in the ops chain** — a real model returns an unsupported conclusion or invalid JSON; expected behavior is schema validation, one retry, then human escalation, with Mock-based acceptance tests.
4. **SQL guard bypass** — a generated query writes data, reads a non-whitelisted table, or runs multi-statement; expected behavior is rejection before execution with an auditable error.
5. **Profile behavior divergence** — a repair that works in lite fails in full (or vice versa); expected behavior is a single `SchedulerAdapter` contract exercised by both adapters.

---

## 1. Milestone Overview

| Milestone | Deliverable | Acceptance | Detailed plan |
|---|---|---|---|
| **M0 Foundation** | Repo scaffold, lite infrastructure Compose, backend skeleton, migrations, auth/RBAC, frontend shell, OpenAPI client, health/smoke, quality gates | `make up-infra-lite` starts; locally-run backend/frontend smoke; five roles log in; `/healthz`/`/readyz` pass; `make ci` green | `2026-11-30-datapivot-m0-foundation.md` |
| **M1 Data Platform Slice** | Source schema + seed, MySQL/CSV ingestion, ODS/DWD/DWS, ETL + lineage, local scheduler, quality, metrics/semantic layer, data service API, preset dashboard | Acceptance steps 1–4 pass end-to-end in lite | To be written before M1 execution |
| **M2 Ops Autonomy Agent** | Incident model, four fault injections, L0/L1/L2 tools, LangGraph state machine, evidence validation, approvals, execution/verification, postmortem, trace/SSE, ops cockpit/incident UI | Acceptance steps 5–9 pass with Mock LLM | To be written before M2 execution |
| **M3 AI Platform & Q&A** | Model gateway UI/API, routing/quotas/cost/logs, platform knowledge base + pgvector hybrid RAG, lightweight Q&A, full module UI polish | Acceptance step 8 real-model-optional; model gateway and RAG acceptance pass | To be written before M3 execution |
| **M4 Full Profile & Hardening** | DolphinScheduler adapter, full-profile E2E, performance runs, docs/runbooks, security review, final 10-step acceptance | Acceptance step 10 passes; all 10 steps green | To be written before M4 execution |

### 1.1 Why this order

- M0 removes infrastructure and toolchain risk before domain work.
- M1 produces real data, metrics, and scheduler runs; the Agent in M2 needs a working platform to observe and repair.
- M2 delivers the primary differentiator (ops autonomy) as early as the prerequisites allow.
- M3 completes the AI-platform surface and the secondary Q&A scenario.
- M4 proves the same behavior against real DolphinScheduler and hardens the whole system.

---

## 2. Acceptance Mapping

| # | Acceptance step | Milestone |
|---|---|---|
| 1 | `make up-lite` + `make seed` cold start | M0 (up-lite), M1 (seed) |
| 2 | MySQL + CSV ingestion to ODS | M1 |
| 3 | DWD/DWS modeling, ETL, scheduling, lineage | M1 |
| 4 | Quality rules, core metrics, metric API, dashboard | M1 |
| 5 | Fault injection: freshness delay + quality failure | M2 |
| 6 | Agent auto-diagnosis with evidence | M2 |
| 7 | Approval → execution → verification → postmortem | M2 |
| 8 | Q&A: collection-rate question with SQL/chart/definition | M3 (backend can land in M1; UI/agent in M3) |
| 9 | Trace + audit complete | M2 (agent trace), M0 (audit foundation) |
| 10 | `make up-full` real DolphinScheduler scheduling | M4 |

---

## 3. Plan Strategy

The writing-plans skill requires each plan to produce working, testable software on its own. Therefore:

- **M0 is detailed now** and is the only plan that should be executed before a review of its results.
- **M1–M4 are epics in this roadmap** and get their own detailed plans before execution. This avoids speculative file/signature detail that will change after earlier milestones land.
- Each detailed plan must include: exact files, interfaces, TDD steps, verification commands, and commits.
- Each milestone ends with a runnable system and a demo script; no milestone leaves the repo unbuildable.

---

## 4. Cross-Milestone Risks

| Risk | Likelihood | Impact | Mitigation | Owner milestone |
|---|---|---|---|---|
| Doris image/version incompatibility | Medium | High | Pin official image after a probe; document memory; healthcheck | M0 |
| DolphinScheduler full stack too heavy | Medium | Medium | lite default; full opt-in; resource preflight; DS DB on existing PG | M0/M4 |
| DS API drift | Medium | High | Adapter contract tests; fake adapter; pinned version | M4 |
| LLM output instability | High | Medium | Mock acceptance; schema validation; evidence checks; retries | M2/M3 |
| SQL guard bypass | Low | Critical | sqlglot + allowlist + single statement + tests | M1/M2 |
| Scope creep in UI | High | Medium | Page specs and milestone gating; advanced config deferred | All |
| Chinese retrieval quality | Medium | Medium | jieba + tsvector + vector hybrid; keyword fallback | M3 |
| Windows path/volume issues | Medium | Medium | Compose named volumes; document WSL memory; smoke tests | M0 |

---

## 5. Definition of Done (global)

- All 10 acceptance steps pass on a clean machine with Docker Desktop.
- `make lint test` green; E2E suite green with Mock LLM.
- No real secrets or production data in repo.
- README, docs, `.env.example`, and runbooks are accurate.
- `make down` leaves no orphan containers; `make up-lite` is repeatable from scratch.
- Trace and audit can reconstruct any Agent run end-to-end.
- `pa` is untouched; DataPivot remains an independent repo.
