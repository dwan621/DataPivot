# Task ID: 20

**Title:** Operations UI: cockpit, incident detail, approvals, trace and M2 E2E

**Status:** pending

**Dependencies:** 18, 19

**Priority:** medium

**Description:** Build the operations cockpit and incident workflows, including evidence drawer, approval center, agent run/Trace viewer and execution/verification/retrospective views, passing acceptance steps 5-9.

**Details:**

Pages: /ops/cockpit (incident queue by severity/status, KPI counters, fault-injection controls for demo), /ops/incidents/{id} (timeline, evidence drawer with tool input/output and source links, hypotheses, plan, risk), /ops/approvals (pending list, diff of proposed action, approve/reject with comment), /ops/runs/{id} (node graph and Trace timeline, token/cost/latency, SSE live updates with reconnect), /ops/incidents/{id}/verification and /retrospective. Use TanStack Query with optimistic updates for approvals, Ant Design Drawer/Timeline/Descriptions, and React Flow for the state graph. Restrict approve button by RBAC. Show budget/emergency-stop status and a stop control.

**Test Strategy:**

Vitest tests for evidence drawer, approval gating and trace rendering. Playwright E2E acceptance steps 5-9: inject freshness delay + quality failure, observe auto diagnosis with evidence, approve, execute, verify, view retrospective and confirm audit/trace completeness. SSE reconnect test. RBAC test hides/disables approve for unauthorized users.

## Subtasks

### 20.1. Build ops UI foundation: API/query layer, SSE reconnect hook, RBAC guard and status bar

**Status:** pending  
**Dependencies:** None  

Create the shared data and layout foundation for all /ops pages: typed API clients, TanStack Query provider and hooks, an SSE hook with reconnection/backoff, an RBAC permission guard used by approval actions, and a global header showing budget and emergency-stop status with a stop control.

**Details:**

Add web/src/api/ops.ts with typed clients for incidents (list/detail/timeline/evidence/hypotheses/plan/risk), approvals (list/diff/approve/reject), runs (detail/nodes/trace/metrics), verification, retrospective, fault-injection, and budget/emergency-stop endpoints. Define TypeScript types in web/src/types/ops.ts mirroring the backend schemas from tasks 17-19. Wrap the app in a QueryClientProvider (web/src/lib/queryClient.ts) with sensible defaults (staleTime, retry: 1) and per-resource query key factories in web/src/lib/queryKeys.ts. Implement web/src/hooks/useOpsStream.ts using EventSource: on error transition to 'reconnecting', retry with exponential backoff (1s -> 30s cap), expose status (live|reconnecting|closed), resume from Last-Event-ID, and clean up on unmount. Implement web/src/components/OpsLayout.tsx (Ant Design Layout + Sider nav to cockpit/approvals) and web/src/components/OpsStatusBar.tsx showing remaining budget, emergency-stop state, and a 'Stop all execution' button that calls the emergency-stop endpoint and invalidates budget/incident queries. Implement web/src/lib/rbac.tsx with a useCan(action) hook and <Can> component keyed on the roles returned by /me (approve requires approver|admin). All pages in this milestone consume these building blocks.

### 20.2. Implement /ops/cockpit: incident queue, KPI counters and fault-injection controls

**Status:** pending  
**Dependencies:** 20.1  

Build the operations cockpit page with KPI counters, a filterable/sortable incident queue by severity and status, and demo fault-injection controls that trigger the four scenarios.

**Details:**

Create web/src/pages/ops/Cockpit.tsx and route /ops/cockpit in the router. KPI row using Ant Design Statistic/Card: open incidents, incidents awaiting approval, incidents in diagnosing/executing, budget used today, and success rate — backed by a /ops/kpis query with a 10s refetch interval. Incident queue using Ant Design Table: columns severity (Tag color-coded), status, title, type, age, related alert count; server-side or client-side filtering by severity (multi-select) and status (multi-select), default sort by severity then age; row click navigates to /ops/incidents/{id}. Persist filters in URL query params so the view is shareable. Add a 'Fault injection (demo)' panel (Ant Design Card + Buttons + Popconfirm) with one control per scenario: scheduler failure, quality failure, freshness timeout, metric anomaly; each POSTs to the injection endpoint, shows success message with created incident id, and invalidates KPI/incident queries. Handle empty, loading (Skeleton) and error (Result with retry) states; hide injection controls unless the current role is admin or demo.

### 20.3. Implement /ops/incidents/{id} detail with evidence drawer plus verification and retrospective views

**Status:** pending  
**Dependencies:** 20.1  

Build the incident detail page containing the timeline, hypotheses, plan and risk panels, an evidence drawer exposing tool input/output and source links, and the child verification and retrospective pages.

**Details:**

Create web/src/pages/ops/IncidentDetail.tsx at /ops/incidents/:id with a header (title, severity, status Tag, type, created/updated) and Ant Design Tabs or a two-column layout. Timeline: Ant Design Timeline fed by the incident timeline endpoint, distinguishing alert/status-change/tool-call/approval/execution/verification events with icons and timestamps. Evidence: a list of evidence cards plus an Ant Design Drawer that opens on click and uses Descriptions to show tool name, tier (L0/L1/L2), input JSON, output JSON (pretty-printed, collapsible, size-capped), latency, timestamp, and clickable source links (lineage/table/run URLs). Hypotheses: ranked list with confidence bars and supporting evidence ids; Plan: ordered steps with the tool and risk level per step; Risk: risk assessment panel with guardrail notes. Add links to /ops/incidents/{id}/verification (checks with pass/fail, expected vs actual, final status) and /ops/retrospective/{id} (summary, root cause, contributing factors, action items, trace link). Poll or subscribe via useOpsStream for status changes so the incident view advances from awaiting_approval to executing to verifying without a manual reload.

### 20.4. Implement /ops/approvals with optimistic updates and /ops/runs/{id} graph + Trace viewer with SSE

**Status:** pending  
**Dependencies:** 20.1  

Build the approval center (pending list, action diff, approve/reject with comment, RBAC-gated approve button) and the agent run viewer with a React Flow node graph, Trace timeline, token/cost/latency metrics and live SSE updates.

**Details:**

Approvals: web/src/pages/ops/Approvals.tsx at /ops/approvals with a pending list (Ant Design List/Table showing incident, proposed action, tool tier, requested by, age) and a detail pane showing a diff of the proposed action versus current state (use a diff viewer or side-by-side Descriptions with highlighted additions/removals), risk notes, and Approve/Reject actions with a required comment on reject. Use useMutation with optimistic updates: remove/patch the item in the cached pending list immediately, roll back on error with an error notification, and invalidate approvals + incident queries on settle. Disable Approve when useCan('approve') is false and show a tooltip explaining the required role; show a clear warning banner when the emergency stop is active. Runs: web/src/pages/ops/RunDetail.tsx at /ops/runs/:id rendering a React Flow (@xyflow/react) state graph of agent nodes (edges from state transitions, node color by status), a Trace timeline (Ant Design Timeline or a list of spans with tool, duration, tokens, cost), and metric cards for total tokens, cost and latency (min/avg/p95). Subscribe with useOpsStream to append new spans/nodes live, show a live/reconnecting indicator, and refetch on reconnect to fill gaps.

### 20.5. Vitest coverage and Playwright M2 E2E for acceptance steps 5-9 with SSE reconnect

**Status:** pending  
**Dependencies:** 20.2, 20.3, 20.4  

Add the end-to-end and unit test suites proving the M2 acceptance steps 5-9: inject freshness delay and quality failure, observe auto diagnosis with evidence, approve, execute, verify, and review the retrospective with complete audit/trace, plus an SSE reconnect test.

**Details:**

Create e2e/m2-ops.spec.ts (Playwright) covering the full acceptance path: log in as admin/approver, open cockpit, inject the freshness-timeout scenario and the quality-failure scenario, assert both incidents appear with the expected type/severity; open the incident and assert auto-generated hypotheses and evidence with tool input/output and source links; open /ops/approvals, review the diff, approve with a comment; assert the incident transitions to executing then verifying; open the verification page and assert checks pass; open the retrospective and assert summary, root cause and action items; open the run page and assert every timeline event has a matching trace span (audit/trace completeness) and that tokens/cost/latency are shown. Add a Playwright test that forces the SSE connection to drop (route abort / offline toggle) and asserts the 'reconnecting' indicator then recovery with data catching up. Add Vitest suites for evidence drawer, approval gating/RBAC, and trace rendering. Add npm scripts (test:unit, test:e2e:m2) and wire them into CI; seed deterministic demo data so the specs are repeatable.
