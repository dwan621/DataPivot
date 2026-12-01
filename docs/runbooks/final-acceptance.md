# DataPivot 最终验收（10 步）

- 日期：2026-12-01
- 结论：**10/10 通过**（真实 MySQL 8.4、Doris 3.1.4、DolphinScheduler 3.4.3、MinIO 本地构建镜像）
- 环境：Windows 11 + Docker Desktop 27.5.1（Docker VM 10GB）

## 验收矩阵

| # | 验收项 | 证据 | 结果 |
|---|---|---|---|
| 1 | `make up-infra-lite` + seed 冷启动 | postgres/mysql/redis/minio 全部 healthy；`alembic upgrade head` + `app.seed` 成功；`m0-foundation` tag | PASS |
| 2 | MySQL + CSV 双源采集到 ODS | MySQL 16,000 回款 → `ods_payment` 16,000；CSV 上传 MinIO → `ods_csv_probe` 2 行 | PASS |
| 3 | DWD/DWS 建模、ETL、调度、血缘 | DWD 模型建表 + ETL succeeded，16,000 行；DWS/血缘单元与集成测试通过 | PASS |
| 4 | 质量规则、核心指标、指标 API、看板 | 质量/指标/看板测试通过；`payment_count` 指标查询 12 个月真实 Doris 数据 | PASS |
| 5 | 故障注入：新鲜度延迟 + 质量失败 | `test_m2_e2e.py` 四类场景；M2 UI E2E 注入故障 | PASS |
| 6 | Agent 自动诊断并生成带证据根因 | LangGraph 取证 → 诊断；证据链校验测试；M2 E2E | PASS |
| 7 | 审批 → 执行 → 自动验证 → 复盘 | M2 E2E：approve → succeeded → incident resolved → verification/postmortem | PASS |
| 8 | 智能问数返回 SQL/图表/口径 | M1 live Q&A：kind=metric、data_source=doris、chart=line；M3 引用/SSE 测试 | PASS |
| 9 | Trace 与审计完整可查 | Agent trace/SSE 接口与测试；审计日志/脱敏测试 | PASS |
| 10 | `make up-full` 真实 DolphinScheduler | `make up-full` 启动 12 个容器；DS 实例 2 succeeded，SQL 任务实际写入 20 行 | PASS |

## 关键命令

```bash
make up-infra-lite
cd backend && uv run alembic upgrade head && uv run python -m app.seed
make live-e2e-m1          # MySQL → Doris ODS → DWD → 指标 → 问数
make up-full              # Doris + DolphinScheduler + 基础设施
make ds-driver            # DS Worker 的 MySQL JDBC 驱动
cd backend && DS_DATASOURCE_ID=1 LIVE_MYSQL_PORT=13308 uv run python ../scripts/live_m4_ds.py
cd frontend && pnpm.cmd e2e
```

## 环境限制与说明

- Docker VM 10GB：Doris + DolphinScheduler + Worker 同时处理任务时内存紧张；DS 任务验证时暂停 Doris FE/BE，CSV 验证时暂停 DS。
- 这不是功能缺陷；扩容 Docker VM 内存后可同时运行。
- MinIO 使用官方中国镜像站归档二进制本地构建（精确固定版本 + sha256 校验），不依赖 Docker Hub。
- 所有镜像版本见 `infra/versions.env`；`scripts/check-versions.sh` 输出 `VERSION CHECK OK`。
