# M4 验证记录

- 日期：2026-12-01
- 状态：**DolphinScheduler 3.4.3 真实发布/触发/执行/状态同步 E2E 通过；compose full profile 与服务配置已对齐；MinIO 与最终 tag 仍阻塞**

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
pytest                      89 passed（含 DS 适配器 MockTransport 测试）
Playwright tests/e2e        4 passed（m0–m3）
make live-e2e-m1            PASS（MySQL 16000 行 → ODS → DWD → 指标 → 问数）
make live_m4_ds（脚本）     PASS
  workflowDefinition=191123183591872
  workflowInstance=8 state=succeeded
  probe rows=10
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
- DS 侧需先创建数据源（示例 `mysql_source`，id=2），`DS_DATASOURCE_ID` 与之一致。

## 未验证 / 阻塞

- `make up-full` 未作为一条 compose 命令实际启动：本机 Docker VM 内存不足，且 MinIO 镜像不可用；验证采用手动容器方式（Zookeeper + DS master/worker/api + PostgreSQL 元数据库）。
- MinIO 三个镜像源均确认不可用（manifest 不存在），M0 Compose 冷启动与最终 tag 仍阻塞。
- 最终 10 步验收与 release tag 未签署。

## 启动命令

```bash
make ds-driver         # 下载 MySQL JDBC 驱动
make up-full           # PostgreSQL/MySQL/Redis/MinIO + Doris + DolphinScheduler
make bench             # 应用启动后执行性能冒烟
cd backend && uv run python ../scripts/live_m4_ds.py
```

DS 初始化说明：`dolphinscheduler-tools` 首次运行执行 `upgrade-schema.sh`；DS 元数据库为同一 PostgreSQL 实例中的 `dolphinscheduler` 数据库，账号由 `DS_DB_*` 控制。应用侧设置 `SCHEDULER_ADAPTER=ds`、`DS_API_URL`、`DS_DATASOURCE_ID` 后，ETL 工作流通过 DS 发布与触发。
