# M4 验证记录

- 日期：2026-11-30
- 状态：**full profile 编排与 DolphinScheduler 适配器代码完成；本地性能冒烟通过；真实 DS/Doris 全链路 E2E 未执行（镜像未拉取）**

## 已完成

| M4 任务 | 内容 |
|---|---|
| 1 | `infra/compose/compose.yaml` + `compose.lite.yaml` + `compose.full.yaml`；Doris FE/BE、Zookeeper、DS tools/master/worker/api/alert；`make up-full` |
| 2 | `DolphinSchedulerAdapter`：登录、项目定位、SQL 任务发布、触发、实例状态同步；`SCHEDULER_ADAPTER=ds` 工厂切换 |
| 4 | `scripts/benchmark.py` + `make bench`，阈值与实测结果 |
| 5 | 本运行手册；README 收尾待最终验收时统一更新 |

## 验证结果

```text
docker compose ... config   lite OK / full OK
pytest tests/unit/test_ds_adapter.py   1 passed（MockTransport 覆盖登录/发布/触发/同步）
Playwright tests/e2e（m0–m3）          4 passed（workers=1，真实后端 + Vite）
make bench（本地 uvicorn + PostgreSQL + Redis 7）
  healthz           p50=  2.4ms  p95=  2.8ms  PASS (<100ms)
  metrics           p50= 27.9ms  p95= 35.1ms  PASS (<500ms)
  knowledge_search  p50= 59.2ms  p95= 74.7ms  PASS (<1500ms)
  qa_ask            p50=131.6ms  p95=166.2ms  PASS (<3000ms)
```

说明：Redis 正常时配额计数走 Redis key；Redis 不可用时网关熔断 30 秒并降级为进程内计数（无 Redis 时 search p95 约 679ms 的首连开销）。

## 未验证 / 阻塞

- `make up-full` 未实际启动：Doris / DolphinScheduler 镜像未拉取，资源占用高（Doris 2–3 GB、DS 全套 6–8 GB）。
- M4 任务 3（真实 DS 发布/触发/补数/日志回传 E2E）依赖上述环境，尚未执行。
- MinIO 镜像仍不可用，`make up-infra-lite` 的 MinIO 健康检查无法通过；对象存储继续使用本地适配器。
- 最终 10 步验收与 release tag 未签署。

## 启动命令（镜像可用后）

```bash
make up-full          # PostgreSQL/MySQL/Redis/MinIO + Doris + DolphinScheduler
make bench            # 应用启动后执行性能冒烟
```

DS 初始化说明：`dolphinscheduler-tools` 首次运行执行 `upgrade-schema.sh`；DS 元数据库为同一 PostgreSQL 实例中的 `dolphinscheduler` 数据库，账号由 `DS_DB_*` 控制。应用侧设置 `SCHEDULER_ADAPTER=ds`、`DS_API_URL`、`DS_PROJECT_CODE` 后，ETL 工作流通过 DS 发布与触发。
