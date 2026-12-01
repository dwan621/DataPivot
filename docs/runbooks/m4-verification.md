# M4 验证记录

- 日期：2026-12-01
- 状态：**`make up-full` 单命令启动成功；DolphinScheduler 3.4.3 在 Compose 栈上完成真实发布/触发/执行；因 Docker VM 内存紧张，验证后暂停 Doris FE/BE**

## 已完成

| M4 任务 | 内容 |
|---|---|
| 1 | `compose.yaml` + `compose.lite.yaml` + `compose.full.yaml`；Doris FE/BE、Zookeeper、DS tools/master/worker/api/alert；`make up-full` |
| 2 | `DolphinSchedulerAdapter`：登录、项目定位、SQL 任务发布、触发、实例状态同步；`SCHEDULER_ADAPTER=ds` 工厂切换 |
| 3 | 真实 DS 3.4.3 E2E：发布工作流 → 触发实例 → 状态同步 succeeded → SQL 任务实际写入 10 行 |
| 4 | `scripts/benchmark.py` + `make bench`，阈值与实测结果 |
| 5 | 本运行手册；README 状态更新 |

## 验证结果

```text
docker compose ... config   lite OK / full OK
make up-full                成功；postgres/mysql/redis/minio/zookeeper/doris/DS 全部 healthy
pytest                      89 passed（含 DS 适配器 MockTransport 测试）
Playwright tests/e2e        4 passed（m0–m3）
make live-e2e-m1            PASS（MySQL 16000 行 → ODS → DWD → 指标 → 问数）
live_m4_ds（Compose 栈）    PASS
  workflowDefinition=191182322696128
  workflowInstance=2 state=succeeded
  probe rows=20
make bench（uvicorn + PostgreSQL + Redis 7）
  healthz           p50=  2.4ms  p95=  2.8ms  PASS (<100ms)
  metrics           p50= 27.9ms  p95= 35.1ms  PASS (<500ms)
  knowledge_search  p50= 59.2ms  p95= 74.7ms  PASS (<1500ms)
  qa_ask            p50=131.6ms  p95=166.2ms  PASS (<3000ms)
```

## DS 3.4 适配要点

- 认证使用 `sessionId` 请求头；旧的 `token` 头会被拒绝，适配器仅在 401 时回退。
- 接口为 `workflow-definition`、`executors/start-workflow-instance`、`workflow-instances/{id}`（3.4 已从 `process-definition`/`executions` 重命名）。
- 工作流创建后必须 `POST .../release?releaseState=ONLINE`，否则触发报 “workflowDefinition should be online”。
- 启动响应 `data` 是实例 ID 列表（如 `[8]`），需取首元素。
- Worker 必须启用默认租户：`SPRING_APPLICATION_JSON={"worker":{"tenant-config":{"default-tenant-enabled":true,"auto-create-tenant-enabled":true}}}`。
- Worker 需要 MySQL JDBC 驱动：`make ds-driver` 下载后由 compose 挂载到 `worker-server/libs`。
- DS 侧需先创建数据源（Compose 栈示例 `mysql_source`，id=1），`DS_DATASOURCE_ID` 与之一致。

## 未验证 / 阻塞

- Docker VM 内存紧张：`make up-full` 全栈可启动，但 Worker 在内存使用率超过 80% 时会拒绝任务；验证 DS 任务时临时暂停 Doris FE/BE。
- 需要 Doris 的链路（M1 实时 E2E）已在独立验证中通过；全栈同时跑 Doris + DS + Worker 任务需要更大 Docker VM 内存。
- 最终 10 步验收矩阵见 `docs/runbooks/final-acceptance.md`。

## 启动命令

```bash
make ds-driver         # 下载 MySQL JDBC 驱动
make up-full           # PostgreSQL/MySQL/Redis/MinIO + Doris + DolphinScheduler
make bench             # 应用启动后执行性能冒烟
cd backend && uv run python ../scripts/live_m4_ds.py
```

DS 初始化说明：`dolphinscheduler-tools` 首次运行执行 `upgrade-schema.sh`；DS 元数据库为同一 PostgreSQL 实例中的 `dolphinscheduler` 数据库，账号由 `DS_DB_*` 控制。应用侧设置 `SCHEDULER_ADAPTER=ds`、`DS_API_URL`、`DS_DATASOURCE_ID` 后，ETL 工作流通过 DS 发布与触发。
