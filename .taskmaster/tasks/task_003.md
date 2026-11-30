# Task ID: 3

**Title:** M0 cold-start orchestration, smoke and foundation tag

**Status:** blocked

**Dependencies:** 2 ⛔

**Priority:** high

**Description:** Provide one-command cold start (`make up-lite` + `make seed`), five-role login smoke, Playwright login/logout E2E, and tag the M0 foundation milestone once the MinIO blocker is cleared.

**Details:**

Makefile targets: `up-lite` (compose lite + wait-for-healthy + alembic upgrade head), `seed` (idempotent RBAC/system settings seed + demo users for the 5 roles), `smoke` (calls /healthz, /readyz, login for each role, /me, refresh) and `e2e` (Playwright). scripts/wait_healthy.py polls compose health status. scripts/smoke_m0.py drives the API with httpx, asserts access/refresh token types and 401 on missing auth. Playwright spec e2e/m0-auth.spec.ts performs login -> sidebar visible -> logout. Add a `make verify-m0` aggregate target, documentation in README, and only after it passes create git tag `m0-foundation` (tagging manual or via scripts/tag_m0.sh). Do not change existing M0-1..11 behavior.

**Test Strategy:**

Destroy volumes, run `make up-lite && make seed && make verify-m0` from scratch; all five role logins return 200, wrong password returns 401, expired token returns 401, Playwright login/logout passes headless, and `git tag` exists. Run the sequence twice to confirm seed idempotency.
