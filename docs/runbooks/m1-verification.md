# M1 验证记录

- 日期：2026-12-01
- 状态：**M1 代码完成；真实 MySQL 8.4.13 + Doris 3.1.4 全链路 E2E 通过（采集→ODS→DWD ETL→指标→问数）；MinIO 仍阻塞**
- 关联计划：`docs/superpowers/plans/2026-11-30-datapivot-m1-data-platform.md`

## 已实现

| 计划任务 | 内容 |
|---|---|
| 1 | MySQL 源 schema + 确定性种子生成器（默认 50 万事实行可配置） |
| 2 | 数据源目录、Fernet 加密、Local/MinIO ObjectStore、MySQL introspection |
| 3 | Doris 客户端（Stream Load）+ ODS DDL builder |
| 4 | MySQL 全量/增量采集、水位、运行记录、Celery worker |
| 5 | CSV/Excel 接入（UTF-8 BOM/GBK/Excel、预览、ODS 导入） |
| 6 | 数仓建模 DDL、SQL 护栏、ETL 发布/运行、lite 调度适配器 |
| 7 | sqlglot 血缘解析/图服务、质量规则引擎（8 类规则）、标准字典 |
| 8 | 指标平台、维度、版本、轻量语义层、受控指标查询 |
| 9 | 数据服务网关（API/Key/日志）、预置经营看板 |
| 10 | M1 前端页面（集成/数仓/目录/质量/指标/服务/看板）与 E2E 脚本 |

## 验证结果

```text
后端 pytest        89 passed（含 M0/M1/M2/M3）
前端 Vitest        5 passed（含 M1 MetricsPage）
前端生产构建       success
make lint          pass
make typecheck     pass

MySQL 源库实测（本地 mysql:8.4.13 容器）
  generate_seed --scale 0.2 --months 12
  → 10 张源表；20 projects / 100 contracts / 240 progress
    / 16000 payments / 30000 costs
  MySqlIntrospector：10 表、payment 11 列、keyset 分页抽取正常
  修复：project_progress 按 (project_id, report_date) 唯一，新增回归测试

Playwright          tests/e2e/m1.spec.ts 1 passed（7 个 M1 页面加载）

make live-e2e-m1    PASS
  ingestion: read=16000 written=16000
  doris: ods_payment rows=16000
  etl: status=succeeded；dwd_payment_live rows=16000
  metric query: stat_month/payment_count，12 行
  qa: kind=metric source=doris chart=line
  修复：Stream Load 307 重定向、动态历史分区、dt 分区列、
        MySQL keyset 分页、pymysql 命名参数与 % 转义
```

## 未验证 / 阻塞

- MinIO 镜像不可用，对象存储仍使用 `OBJECT_STORE=local`；Compose lite 冷启动与 M0 tag 仍受阻。
- Doris/DS 当前以手动容器方式验证，`make up-full` 的 DolphinScheduler 全链路 E2E 尚未执行。
- 指标看板卡片需要使用 `dws_project_monthly` 的指标数据填充；本脚本验证的是 `ods_payment` 实时查询链路。

## 启动顺序（解除 MinIO 后）

```bash
make up-infra-lite
cd backend && uv run alembic upgrade head && uv run python -m app.seed
uv run python ../scripts/generate_seed.py --scale 1.0
# 启动 backend / worker / frontend 后执行：
cd frontend && pnpm.cmd exec playwright test --config=tests/playwright.config.ts tests/e2e/m1.spec.ts
```

## 已知裁决

- 对象存储默认 `OBJECT_STORE=local`，MinIO 可用后切换。
- 质量规则与 ETL 当前同步执行；Celery 调度与依赖 DAG 后置。
- 数据服务首版仅实现指标模式；SQL 模式后置。
- 看板卡片为占位值，待指标数据接入后填充。
