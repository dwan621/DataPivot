# M1 验证记录

- 日期：2026-11-30
- 状态：**M1 代码实现完成（10/10 计划任务）；后端测试与前端构建通过；MySQL 源库实测通过；M1 服务级 E2E 待 Doris/MinIO**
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
后端 pytest        24+ passed（含 M0 与 M1 单元/集成测试）
前端 Vitest        5 passed（含 M1 MetricsPage）
前端生产构建       success
make lint          pass
make typecheck     pass

MySQL 源库实测（本地 mysql:8.0 容器；固定版本 8.4 镜像待拉取）
  generate_seed --scale 0.2 --months 12
  → 10 张源表；20 projects / 100 contracts / 240 progress
    / 16000 payments / 30000 costs
  MySqlIntrospector：10 表、payment 11 列、明细抽取正常
  修复：project_progress 按 (project_id, report_date) 唯一，新增回归测试

Playwright          tests/e2e/m1.spec.ts 1 passed（7 个 M1 页面加载）
                    M1 数据链路 E2E 仍待 Doris/MinIO
```

## 未验证 / 阻塞

- M1 服务级 E2E（`frontend/tests/e2e/m1.spec.ts`）需要同时运行：
  - PostgreSQL（已有 `datapivot-pg-test`，宿主 55434）
  - MySQL 8.4 源库
  - Apache Doris 3.1.4 FE/BE
  - Redis 7
  - MinIO（仍被镜像阻塞；当前可用 `OBJECT_STORE=local`）
- 由于 MinIO 镜像不可用，Compose lite 仍未完成（M0 Task 3），因此未执行完整 10 步验收。
- 指标看板卡片当前返回空值，需在真实 Doris 上创建 `dws_project_monthly` 并种入指标后才能显示数值。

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
