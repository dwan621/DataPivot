#!/usr/bin/env bash
# Build the pinned MinIO image locally from the official release binary.
# Docker Hub and the configured mirrors do not expose minio/minio here.
set -euo pipefail

cd "$(dirname "$0")/.."
VERSION=RELEASE.2025-04-22T22-12-26Z
CHECKSUM=53e2a2cb16c5366ea6fbbc479c19ddb4c6a0948273e752f740fb1fbf27bb817c
BIN=infra/minio/minio

mkdir -p infra/minio
if [ ! -f "$BIN" ]; then
  echo "downloading MinIO $VERSION from dl.minio.org.cn"
  curl -fL --retry 3 --retry-delay 2 -o "$BIN" \
    "https://dl.minio.org.cn/server/minio/release/linux-amd64/archive/minio.$VERSION"
fi
echo "$CHECKSUM  $BIN" | sha256sum -c -

if docker image inspect "minio/minio:$VERSION" >/dev/null 2>&1; then
  echo "MinIO image already built: minio/minio:$VERSION"
  exit 0
fi
docker build -t "minio/minio:$VERSION" -f infra/minio/Dockerfile infra/minio
echo "MinIO image ready: minio/minio:$VERSION"
