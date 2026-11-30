#!/usr/bin/env bash
# Verify pinned infrastructure images are inspectable.
# Environment:
#   REQUIRE_MINIO=1 (default) -> MinIO block is a failure (exit 2)
#   REQUIRE_MINIO=0           -> MinIO block is reported but ignored
#   ALLOW_UNVERIFIED=1        -> rate-limited/unreachable images are reported
#                                but do not fail the run (local development only)
set -euo pipefail

cd "$(dirname "$0")/.."
# shellcheck disable=SC1091
source infra/versions.env

REQUIRE_MINIO=${REQUIRE_MINIO:-1}
ALLOW_UNVERIFIED=${ALLOW_UNVERIFIED:-0}
MIRROR_PREFIX=${MIRROR_PREFIX:-docker.1ms.run/}

failures=0
blocked=0
unverified=0

inspect() {
  local image=$1
  if docker image inspect "$image" >/dev/null 2>&1; then
    echo "OK (local) $image"
    return 0
  fi
  local out
  if out=$(timeout 10 docker manifest inspect "$image" 2>&1); then
    echo "OK $image"
    return 0
  fi
  if [[ "$image" != */* || "$image" == apache/* || "$image" == minio/* ]]; then
    if out=$(timeout 10 docker manifest inspect "${MIRROR_PREFIX}${image}" 2>&1); then
      echo "OK (mirror) $image"
      return 0
    fi
  fi
  if grep -qiE 'toomanyrequests|rate.?limit|timeout|timed out|connection|dial tcp' <<<"$out"; then
    echo "UNVERIFIED (registry unreachable/rate-limited) $image" >&2
    return 3
  fi
  echo "FAIL $image: $out" >&2
  return 1
}

check() {
  local image=$1
  local rc=0
  inspect "$image" || rc=$?
  case $rc in
    0) ;;
    3) unverified=$((unverified + 1)) ;;
    *) failures=$((failures + 1)) ;;
  esac
}

check "$POSTGRES_IMAGE"
check "$MYSQL_IMAGE"
check "$REDIS_IMAGE"
check "$DORIS_FE_IMAGE"
check "$DORIS_BE_IMAGE"
check "$DOLPHINSCHEDULER_MASTER_IMAGE"
check "$DOLPHINSCHEDULER_WORKER_IMAGE"
check "$DOLPHINSCHEDULER_API_IMAGE"
check "$DOLPHINSCHEDULER_ALERT_IMAGE"
check "$DOLPHINSCHEDULER_IMAGE"

if [[ "${MINIO_IMAGE_BLOCKED:-0}" == "1" ]]; then
  echo "BLOCKED $MINIO_IMAGE (user-provided image required; see docs/adr/0001-infrastructure-versions.md)" >&2
  blocked=1
else
  check "$MINIO_IMAGE"
fi

echo "---"
echo "failures=$failures unverified=$unverified blocked=$blocked require_minio=$REQUIRE_MINIO"

if (( failures > 0 )); then
  exit 1
fi
if (( blocked == 1 && REQUIRE_MINIO == 1 )); then
  exit 2
fi
if (( unverified > 0 && ALLOW_UNVERIFIED == 0 )); then
  exit 3
fi
echo "VERSION CHECK OK"
