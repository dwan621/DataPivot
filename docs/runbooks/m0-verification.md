# M0 验证记录

- 日期：2026-12-01
- 状态：**M0 完成。`make up-infra-lite` 六服务冷启动成功；Smoke 与 Playwright E2E 通过；MinIO 本地镜像健康；`m0-foundation` tag 已打**
- 环境：Windows 11、Docker 27.5.1、Docker Compose v2.32.4、Node 24.16、pnpm 11.21、Python 3.12（uv）、PostgreSQL 16 + pgvector（127.0.0.1:55434）

## 已验证

| 验证项 | 命令 | 结果 |
|---|---|---|
| 后端单元/集成测试 | `cd backend && uv run pytest -q` | 89 passed |
| 前端组件/契约测试 | `cd frontend && pnpm.cmd test --run` | 5 passed |
| 前端生产构建 | `cd frontend && pnpm.cmd build` | 成功（manualChunks 后无 chunk 警告） |
| 后端 lint/类型检查 | `make lint typecheck` | 通过 |
| Compose lite 冷启动 | `make up-infra-lite` | postgres/mysql/redis/minio 全部 healthy |
| MinIO 本地镜像 | `make minio-image` | sha256 校验通过；containers healthy；上传 201 |
| 五角色 Smoke | `API_BASE=http://127.0.0.1:8001 WEB_BASE=http://127.0.0.1:5173 bash scripts/smoke-m0.sh` | `M0 SMOKE OK` |
| 浏览器 E2E | `cd frontend && pnpm.cmd e2e` | 4 passed（m0–m3） |
| OpenAPI 客户端 | `make api-client` | `openapi.json` → `src/api/generated.ts` |

Smoke 输出摘要：

```text
OK healthz
OK readyz（minio=ok；Doris 未启动时整体仍为 degraded）
{"status":"degraded","checks":{"database":"ok","redis":"ok","doris":"...","minio":"ok","scheduler":"ok"}}
OK admin
OK ops
OK engineer
OK analyst
OK viewer
OK frontend (200)
M0 SMOKE OK
```

## 当前本地运行状态

- 后端：`127.0.0.1:8001`（uvicorn）
- 前端：`127.0.0.1:5173`（Vite）
- PostgreSQL：Compose 容器 `datapivot-postgres-1`，宿主端口 `55434`
- MySQL：Compose 容器 `datapivot-mysql-1`，宿主端口 `13308`（避开本机原生 3306）
- Redis：Compose 容器 `datapivot-redis-1`，宿主端口 `6379`
- MinIO：Compose 容器 `datapivot-minio-1`，`9000/9001`（本地构建镜像）
- 数据库：`datapivot`（5 用户 / 5 角色 / 权限）、`datapivot_test`（测试库）
- 登录账号：`admin` / `ops` / `engineer` / `analyst` / `viewer`，密码 `DataPivot@2026`

停止本地服务：

```bash
make down
```

## MinIO 解决方案（已解除）

已尝试且失败的路径：

- Docker Hub 直连：超时
- 多个可达镜像站（1ms / DaoCloud / docker-cn）：无 `minio/minio` manifest
- `dl.min.io` 官方二进制：HTTP 410 Gone

最终可行路径：

1. MinIO 官方中国镜像站提供精确归档版本：
   `https://dl.minio.org.cn/server/minio/release/linux-amd64/archive/minio.RELEASE.2025-04-22T22-12-26Z`（HTTP 200）
2. 下载并校验 sha256 `53e2a2cb16c5366ea6fbbc479c19ddb4c6a0948273e752f740fb1fbf27bb817c`
3. 用 `infra/minio/Dockerfile` 将二进制构建为 `minio/minio:RELEASE.2025-04-22T22-12-26Z`
4. `make minio-image` 可重复执行；`up-infra-lite` / `up-infra-full` 已依赖该目标
5. Compose MinIO 服务启动后健康检查 `healthy`，后端 `/readyz` 返回 `minio: ok`
6. 通过 `/api/v1/ingestion/files` 上传文件，对象实际写入 MinIO 桶 `datapivot`

验证输出：

```text
make minio-image                 OK（sha256 校验通过）
docker compose ... up -d minio   healthy
/api/v1/readyz                   minio: ok
POST /api/v1/ingestion/files     201
minio list_objects               files/<uuid>/compose_minio_probe.csv
```

冷启动结果：

1. `make up-infra-lite` 成功（postgres/mysql/redis/minio 全部 healthy）。
2. `bash scripts/smoke-m0.sh` 输出 `M0 SMOKE OK`。
3. `pnpm.cmd e2e` 4 passed（m0–m3）。
4. 已打 `m0-foundation` tag。

Makefile 注意事项：Windows 下 `docker` 是 shell wrapper，`make` 的 sh 解析会失败；Makefile 已改用 `DOCKER ?= docker.exe`。

## 已知裁决

- PostgreSQL 使用 `pgvector/pgvector:pg16`：`postgres:16-alpine` 不含 vector 扩展。
- 宿主端口使用 55434：本机原生 PostgreSQL 占用 5432。
- Playwright 使用本机 Chrome；Vitest 排除 `tests/e2e`。
- MinIO 在 `/readyz` 中显式报错，Smoke 以警告形式放行。
- 其余裁决见 `.superpowers/sdd/2026-11-30-datapivot-m0-foundation/progress.md`（本地账本，git-ignored）。
