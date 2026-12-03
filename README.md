# DataPivot

面向中国通信服务行业**通信工程项目经营**场景的数据中台参考实现。

DataPivot 覆盖数据中台的完整链路：

> 数据采集 → 数据仓库 → 数据治理 → 指标体系 → 数据服务 → 经营看板

平台为本地可运行参考实现：MySQL 作为源业务库，Apache Doris 承载 ODS/DWD/DWS/DWM/APP（v1 基线为 ADS，v2 起迁移为 APP），PostgreSQL 保存元数据与应用数据，MinIO 保存文件对象，Redis 提供缓存，DolphinScheduler 负责 full profile 调度。

> **v2 白皮书对齐**：当前分支 `feature/whitepaper-v1` 正按 `resources/数通V智操作手册白皮书.docx` 进行全量功能对齐。规划文档见 `docs/requirements.md`（v2）、`docs/whitepaper-traceability.md` 和 `docs/acceptance/whitepaper-acceptance.md`；任务库为 Task Master tag `whitepaper-v1`。

## 当前状态

- 需求、架构、数据模型、页面规格：已完成
- **M0 基础**：认证/RBAC/审计/前端壳/OpenAPI/测试/Smoke/E2E、Compose lite 冷启动、MinIO 本地镜像均已完成
- **M1 数据中台**：采集、目录、数仓、治理、指标、数据服务、经营看板前后端完成；真实 MySQL 8.4 + Doris 3.1.4 全链路 E2E 通过
- **M4 调度**：DolphinScheduler 3.4.3 适配器与 full profile 完成，真实发布/触发/执行/状态同步 E2E 通过
- **P1 系统管理**：用户/角色/权限、数据权限策略（表/字段/脱敏）、审计查询与导出、运行时参数与健康检查已完成
- **P2 开发链路**：数据源测试/同步、采集任务与历史、CSV/Excel 预览导入、数仓模型 CRUD、SQL 工作台、ETL 发布/运行、调度工作流与运行记录已完成
- **P3 治理链路**：元数据筛选/详情、React Flow 血缘与影响分析、质量规则 CRUD/巡检/样本/趋势、标准字典与命名规范已完成
- **P4 资产链路**：指标 CRUD/维度/版本/认证/预览/血缘、指标驱动经营看板、数据服务（指标/SQL、Key、限流、缓存、日志、调试）与 `make demo` 已完成
- 本项目**不包含** AI/Agent 能力：没有模型网关、知识库、RAG、智能问数、运维 Agent、审批与事件处置链
- **V2 白皮书对齐（已完成主干）**：13 章菜单与核心闭环已实现；统一入口、组织权限、审批、DAG 引擎、画布、集成/元数据/规范设计/标准/质量/开发/资产/服务/工作台/统一大后台全部落地；局部深度交互（API 资产模式执行、专项任务导入 UI、推送任务与工单强关联）为简化实现

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | React 19 + TypeScript + Vite + Ant Design 5 + ECharts + React Flow + CodeMirror 6 |
| 后端 | Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic + Celery |
| 元数据/应用库 | PostgreSQL 16 |
| 数仓 | Apache Doris 3.1.4 |
| 源业务库 | MySQL 8.4 |
| 对象存储 | MinIO |
| 缓存/队列 | Redis 7 |
| 调度 | lite：本地适配器；full：Apache DolphinScheduler 3.4.3 |

## 文档

| 文档 | 内容 |
|---|---|
| [docs/project-architecture-guide.md](docs/project-architecture-guide.md) | 项目架构讲解书：技术选型、前后端与数据架构、关键流程、安全、操作手册与开发手册 |
| [docs/requirements.md](docs/requirements.md) | 产品定位、角色、功能需求、非功能需求、验收标准 |
| [docs/architecture.md](docs/architecture.md) | 总体架构、模块划分、存储、调度、安全、部署 |
| [docs/data-model.md](docs/data-model.md) | MySQL 源模型、Doris 分层模型、PostgreSQL 元数据、指标口径 |
| [docs/ui-pages.md](docs/ui-pages.md) | 信息架构、页面规格、交互细节、前端架构 |
| [docs/whitepaper-traceability.md](docs/whitepaper-traceability.md) | 白皮书章节 → 需求 → 页面 → 数据表 → 任务 → 验收的追踪矩阵 |
| [docs/acceptance/whitepaper-acceptance.md](docs/acceptance/whitepaper-acceptance.md) | 白皮书 13 章验收清单 |
| [docs/runbooks/](docs/runbooks/) | M0 / M1 / M4 验证记录与运行说明 |
| [docs/superpowers/plans/](docs/superpowers/plans/) | M0 / M1 详细计划与路线图 |

## 目录结构

```text
DataPivot/
  backend/        # FastAPI + Celery
  frontend/       # React + AntD
  infra/          # Docker Compose、MinIO 本地镜像、版本锁定
  scripts/        # 种子数据、API 客户端生成、Smoke、E2E、基准
  docs/           # 规格、计划与运行手册
  Makefile
  .env.example
```

## 一键演示

```bash
make demo
```

自动完成：启动 PostgreSQL/MySQL/Redis/MinIO/Doris FE+BE → 执行迁移与账号初始化 → 生成 24 个月合成数据并装载 MySQL → 同步元数据、采集 ODS、创建维度/指标/质量规则/标准字典/数据 API → 启动后端与前端。

打开 `http://127.0.0.1:5173`，使用 `admin / 123456` 登录。首次演示的 API Key 会打印在命令输出中，也可在“数据服务”页面重新创建。停止：`make demo-stop`。

演示前如需恢复干净数据（清除联调产生的测试任务、测试指标与测试 Key，并重建账号与演示数据）：

```bash
make demo-reset
```

重置会清空 PostgreSQL 中的业务数据并重新生成演示数据；MySQL 源库与 Doris 中已有表不会被删除。重置后需要重新登录。

## 快速开始

```bash
cp .env.example .env
make up-infra-lite      # PostgreSQL + MySQL + Redis + MinIO（MinIO 由官方二进制本地构建）

cd backend
uv sync --extra dev
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --port 8001

# 另开终端
cd frontend
pnpm install
pnpm dev
```

打开 `http://127.0.0.1:5173`，登录账号：

| 角色 | 用户名 | 密码 |
|---|---|---|
| 管理员 | `admin` | `123456` |
| 数据运维工程师 | `ops` | `123456` |
| 数据工程师 | `engineer` | `123456` |
| 数据分析师 | `analyst` | `123456` |
| 业务用户 | `viewer` | `123456` |

常用命令：

```bash
make test            # 后端 + 前端单元/集成测试
make lint typecheck  # 质量门禁
make bench           # 应用启动后的性能冒烟
make up-full         # 追加 Doris + DolphinScheduler（镜像与资源就绪时）
```

## 验收范围

1. `make up-infra-lite` + seed 冷启动
2. MySQL + CSV 双源采集到 ODS
3. DWD/DWS 建模、ETL、调度、血缘
4. 质量规则、核心指标、指标 API、经营看板
5. `make up-full` 验证 DolphinScheduler 真实调度

## 与 pa 的关系

DataPivot 与同工作区下的 `pa` 是**完全独立**的项目：

- 独立 git 仓库（`DataPivot/.git`）。
- 父仓库 `WorkingSpace` 通过 `.gitignore` 忽略 `DataPivot/`。
- 不共享代码、依赖、配置或运行环境。

## 范围边界

首版是**本地可运行的数据中台参考实现**，不承诺生产级高可用、多租户、实时 CDC、完整 BI 设计器、企业 SSO。AI/Agent 能力不在本项目范围内。
