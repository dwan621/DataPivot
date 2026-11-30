# M0 验证记录

- 日期：2026-11-30
- 状态：**M0 代码已实现并通过自动化验证；M0 冷启动验收被 MinIO 镜像阻塞**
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
WARN readyz=503 (MinIO is blocked until a user-provided image exists)
{"status":"degraded","checks":{"database":"ok","redis":"...","doris":"...","minio":"error: RuntimeError: MinIO is disabled (MINIO_IMAGE_BLOCKED)","scheduler":"ok"}}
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

## 阻塞项：MinIO 镜像

已尝试：

- Docker Hub 直连：超时
- 多个可达镜像站：无 `minio/minio` 仓库
- 官方二进制下载：HTTP 410 Gone

你的决定：**保留 MinIO，等待你提供可用镜像**。

影响：

- Task 3（Compose lite 六服务）无法完成。
- Task 12 的 `make up-infra-lite` 冷启动与 `m0-foundation` tag 无法完成。
- `/readyz` 保持 degraded（MinIO 被显式禁用；Redis/Doris 未启动）。

解除阻塞：

1. 提供可用的 `MINIO_IMAGE`（registry/repo:tag）或可用镜像代理/预加载镜像。
2. 更新 `infra/versions.env` 的 `MINIO_IMAGE` 与 `MINIO_IMAGE_BLOCKED=0`。
3. 实现 `infra/compose/compose.yaml` + `compose.lite.yaml`（Task 3），启动六服务。
4. 运行 `make up-infra-lite && make smoke-m0 && make e2e-m0`，全部通过后打 `m0-foundation` tag。

## 已知裁决

- PostgreSQL 使用 `pgvector/pgvector:pg16`：`postgres:16-alpine` 不含 vector 扩展。
- 宿主端口使用 55434：本机原生 PostgreSQL 占用 5432。
- Playwright 使用本机 Chrome；Vitest 排除 `tests/e2e`。
- MinIO 在 `/readyz` 中显式报错，Smoke 以警告形式放行。
- 其余裁决见 `.superpowers/sdd/2026-11-30-datapivot-m0-foundation/progress.md`（本地账本，git-ignored）。
