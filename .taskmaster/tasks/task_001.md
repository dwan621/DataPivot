# Task ID: 1

**Title:** Pin and lock all infrastructure images (resolve MinIO blocker)

**Status:** blocked

**Dependencies:** None

**Priority:** high

**Description:** Create a single source of truth for every infrastructure image version (PostgreSQL 16 + pgvector, MySQL 8.4, Redis 7, MinIO, Doris 3.1.4 FE/BE, DolphinScheduler 3.4.3 components), document the decision in an ADR, and add an automated check script. This unblocks M0-3 and M0-12.

**Details:**

Add infra/images.env with keys POSTGRES_IMAGE, MYSQL_IMAGE, REDIS_IMAGE, MINIO_IMAGE (NO default value; must be supplied by the user), DORIS_FE_IMAGE, DORIS_BE_IMAGE, DS_API_IMAGE, DS_MASTER_IMAGE, DS_WORKER_IMAGE, DS_ALERT_IMAGE. Compose files use ${VAR:?MINIO_IMAGE is required} so a missing value fails fast. Add scripts/check_images.sh: (1) source images.env, (2) assert every variable is non-empty, (3) run `docker manifest inspect` for each image, (4) optionally verify pinned digests. Write docs/adr/0001-infrastructure-versions.md capturing rationale (Doris 3.1.4, DS 3.4.3, pgvector tag compatibility with PG16, MinIO license/image-source note). Wire the script into `make check-images` and the CI lint job. No hardcoded image tags anywhere else.

**Test Strategy:**

Run `make check-images` with MINIO_IMAGE unset -> non-zero exit with a clear message. Run with valid pinned images -> exit 0 and every manifest resolves. Add a pytest case that invokes the script through subprocess for both scenarios. CI job must execute the check on every PR.
