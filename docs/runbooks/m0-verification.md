# M0 验证记录

- 日期：2026-12-01
- 状态：**M0 代码与自动化验证通过；MinIO 已通过官方镜像站二进制本地构建解决，Compose MinIO 服务健康、后端 `/readyz` minio=ok；六服务整体冷启动与 tag 待执行**
- 环境：Windows 11、Docker 27.5.1、Docker Compose v2.32.4、Node 24.16、pnpm 11.21、Python 3.12（uv）、PostgreSQL 16 + pgvector（127.0.0.1:55434）

## 已验证

| 验证项 | 命令 | 结果 |
|---|---|---|
| 后端单元/集成测试 | `cd backend && uv run pytest -q` | 21 passed |
| 前端组件/契约测试 | `cd frontend && pnpm.cmd test --run` | 4 passed |
| 前端生产构建 | `cd frontend && pnpm.cmd build` | 成功（manualChunks 后无 chunk 警告） |
| 后端 lint | `make lint`（后端部分） | 通过 |
| 后端类型检查 | `make typecheck`（后端部分） | 通过 |
| 五角色 Smoke | `API_BASE=http://127.0.0.1:8000 WEB_BASE=http://127.0.0.1:5173 bash scripts/smoke-m0.sh` | `M0 SMOKE OK` |
| 浏览器 E2E | `make e2e-m0` | 1 passed（Chrome channel） |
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

- 后端：`127.0.0.1:8000`（uvicorn，后台任务）
- 前端：`127.0.0.1:5173`（Vite，后台任务）
- PostgreSQL：容器 `datapivot-pg-test`，宿主端口 `55434`
- 数据库：`datapivot`（5 用户 / 5 角色 / 9 权限）、`datapivot_test`（测试库）
- 登录账号：`admin` / `ops` / `engineer` / `analyst` / `viewer`，密码 `DataPivot@2026`

停止本地服务：

```bash
docker stop datapivot-pg-test
# 后台的 uvicorn / vite 任务由当前会话管理；如已脱离会话，按端口结束进程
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

剩余步骤：

1. 在端口空闲环境执行 `make up-infra-lite`（六服务整体冷启动）。
2. 运行 `make smoke-m0 && make e2e-m0`。
3. 全部通过后打 `m0-foundation` tag。

## 已知裁决

- PostgreSQL 使用 `pgvector/pgvector:pg16`：`postgres:16-alpine` 不含 vector 扩展。
- 宿主端口使用 55434：本机原生 PostgreSQL 占用 5432。
- Playwright 使用本机 Chrome；Vitest 排除 `tests/e2e`。
- MinIO 在 `/readyz` 中显式报错，Smoke 以警告形式放行。
- 其余裁决见 `.superpowers/sdd/2026-11-30-datapivot-m0-foundation/progress.md`（本地账本，git-ignored）。
