#!/usr/bin/env bash
# Verify pinned infrastructure images are inspectable.
# Environment:
#   REQUIRE_MINIO=1 (default) -> MinIO block is a failure (exit 2)
#   REQUIRE_MINIO=0           -> MinIO block is reported but ignored
#   ALLOW_UNVERIFIED=1        -> rate-limited/unreachable images are reported
#                                but do not fail the run (local development only)
set -uo pipefail

cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source infra/versions.env

REQUIRE_MINIO=${REQUIRE_MINIO:-1}
ALLOW_UNVERIFIED=${ALLOW_UNVERIFIED:-0}
MIRROR_PREFIX=${MIRROR_PREFIX:-docker.1ms.run/}

failures=0
unverified=0
blocked=0

images=(
  "$POSTGRES_IMAGE"
  "$MYSQL_IMAGE"
  "$REDIS_IMAGE"
  "$DORIS_FE_IMAGE"
  "$DORIS_BE_IMAGE"
  "$DOLPHINSCHEDULER_MASTER_IMAGE"
  "$DOLPHINSCHEDULER_WORKER_IMAGE"
  "$DOLPHINSCHEDULER_API_IMAGE"
  "$DOLPHINSCHEDULER_ALERT_IMAGE"
  "$DOLPHINSCHEDULER_IMAGE"
)

check_one() {
  local image=$1
  if docker image inspect "$image" >/dev/null 2>&1; then
    echo "OK (local) $image"
    return 0
  fi

  local mirror="${MIRROR_PREFIX}${image}"
  local out rc
  out=$(timeout 15 docker manifest inspect "$mirror" 2>&1)
  rc=$?
  if [ "$rc" -eq 0 ]; then
    echo "OK (mirror) $image"
    return 0
  fi
  if [ "$rc" -eq 124 ] || [ -z "$out" ] || grep -qiE 'toomanyrequests|rate.?limit|timeout|timed out|connection|dial tcp|unauthorized' <<<"$out"; then
    echo "UNVERIFIED (registry unreachable/rate-limited) $image" >&2
    return 3
  fi
  echo "FAIL $image: $out" >&2
  return 1
}

for image in "${images[@]}"; do
  rc=0
  check_one "$image" || rc=$?
  case "$rc" in
    0) ;;
    3) unverified=$((unverified + 1)) ;;
    *) failures=$((failures + 1)) ;;
  esac
done

if [ "${MINIO_IMAGE_BLOCKED:-0}" = "1" ]; then
  echo "BLOCKED $MINIO_IMAGE (user-provided image required; see docs/adr/0001-infrastructure-versions.md)" >&2
  blocked=1
else
  rc=0
  check_one "$MINIO_IMAGE" || rc=$?
  case "$rc" in
    0) ;;
    3) unverified=$((unverified + 1)) ;;
    *) failures=$((failures + 1)) ;;
  esac
fi

echo "---"
echo "failures=$failures unverified=$unverified blocked=$blocked require_minio=$REQUIRE_MINIO"

if [ "$failures" -gt 0 ]; then
  exit 1
fi
if [ "$blocked" -eq 1 ] && [ "$REQUIRE_MINIO" -eq 1 ]; then
  exit 2
fi
if [ "$unverified" -gt 0 ] && [ "$ALLOW_UNVERIFIED" -eq 0 ]; then
  exit 3
fi
echo "VERSION CHECK OK"
