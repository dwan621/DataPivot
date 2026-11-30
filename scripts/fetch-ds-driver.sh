#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
mkdir -p infra/drivers
JAR=infra/drivers/mysql-connector-j-8.4.0.jar
if [ -f "$JAR" ]; then
  echo "driver already present: $JAR"
  exit 0
fi
curl -fsSL --retry 3 --retry-delay 2 -o "$JAR" \
  https://maven.aliyun.com/repository/public/com/mysql/mysql-connector-j/8.4.0/mysql-connector-j-8.4.0.jar \
  || curl -fsSL --retry 3 --retry-delay 2 -o "$JAR" \
  https://repo1.maven.org/maven2/com/mysql/mysql-connector-j/8.4.0/mysql-connector-j-8.4.0.jar
ls -lh "$JAR"
