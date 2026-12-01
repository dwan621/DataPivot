# DataPivot

Agent 原生的数据中台参考实现，面向中国通信服务行业**通信工程项目经营**场景。

DataPivot 把数据中台（采集、治理、数仓、指标、数据服务）与 AI 中台（模型网关、Agent 运行时、工具注册、RAG、Trace）组合成一个可本地一键启动的完整系统。它的核心不是"数据平台旁边加一个聊天框"，而是让 Agent 通过受控工具真正操作平台，完成**数据运维自治**闭环：

> 告警 → 自动只读诊断 → 证据链 → 修复方案 → 人工审批 → 执行 → 验证 → 复盘 → 记忆

## 当前状态

- 需求规格、架构、数据模型、Agent 设计、页面规格：已完成
- 实施计划：M0–M4 均已细化
- 代码实现：
  - **M0**：认证/RBAC/审计/前端壳/OpenAPI/测试/Smoke/E2E 完成；MinIO 本地镜像、`make up-infra-lite` 冷启动、Smoke/E2E 与 `m0-foundation` tag 全部完成
  - **M1**：采集/数仓/治理/指标/数据服务/看板完成；真实 MySQL 8.4 + Doris 3.1.4 全链路 E2E 通过（16000 回款 → ODS → DWD ETL → 指标 → 问数）
  - **M2**：运维 Agent 全链路完成，含 L2 步骤审批恢复、故障记忆检索、M2 UI E2E
  - **M3**：模型网关、pgvector 知识库混合检索、智能问数、AI 中台 UI 完成，M3 UI E2E 通过
  - **M4**：DolphinScheduler 适配器与 full profile 完成；`make up-full` 启动 12 个容器；真实 DS 3.4.3 发布/触发/执行/状态同步 E2E 通过；本地性能冒烟通过
- **验收状态**：最终 10 步验收 **10/10 通过**，详见 [docs/runbooks/final-acceptance.md](docs/runbooks/final-acceptance.md)；无外部基础设施阻塞

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | React 19 + TypeScript + Vite + Ant Design 5 + ECharts + React Flow + CodeMirror 6 |
| 后端 | Python 3.12 + FastAPI + SQLAlchemy 2 + Alembic + Celery |
| Agent | LangGraph + 自建工具注册与审批策略 |
| 元数据/应用库 | PostgreSQL 16 + pgvector |
| 数仓 | Apache Doris |
| 源业务库 | MySQL 8 |
| 对象存储 | MinIO |
| 缓存/队列 | Redis 7 |
| 调度 | lite：本地适配器；full：Apache DolphinScheduler |
| 模型 | OpenAI-compatible（DeepSeek/Qwen/OpenAI/Claude/Ollama）+ Mock |

## 文档

| 文档 | 内容 |
|---|---|
| [docs/requirements.md](docs/requirements.md) | 产品定位、角色、功能需求、非功能需求、验收标准 |
| [docs/architecture.md](docs/architecture.md) | 总体架构、模块划分、存储、调度、Agent 运行时、安全、部署 |
| [docs/data-model.md](docs/data-model.md) | MySQL 源模型、Doris ODS/DWD/DWS/ADS、PostgreSQL 元数据、指标口径 |
| [docs/agent-design.md](docs/agent-design.md) | 运维 Agent 状态机、工具目录、证据链、审批、四类故障剧本 |
| [docs/ui-pages.md](docs/ui-pages.md) | 信息架构、页面规格、交互细节、前端架构 |
| [docs/superpowers/plans/2026-11-30-datapivot-roadmap.md](docs/superpowers/plans/2026-11-30-datapivot-roadmap.md) | M0–M4 路线图与验收映射 |
| [docs/superpowers/plans/2026-11-30-datapivot-m0-foundation.md](docs/superpowers/plans/2026-11-30-datapivot-m0-foundation.md) | M0 基础设施与骨架详细实施计划 |
| [docs/superpowers/plans/2026-11-30-datapivot-m1-data-platform.md](docs/superpowers/plans/2026-11-30-datapivot-m1-data-platform.md) | M1 数据平台详细实施计划 |
| [docs/superpowers/plans/2026-11-30-datapivot-m2-ops-agent.md](docs/superpowers/plans/2026-11-30-datapivot-m2-ops-agent.md) | M2 运维 Agent 详细实施计划 |
| [docs/superpowers/plans/2026-11-30-datapivot-m3-ai-platform.md](docs/superpowers/plans/2026-11-30-datapivot-m3-ai-platform.md) | M3 AI 中台与问数详细实施计划 |
| [docs/runbooks/m0-verification.md](docs/runbooks/m0-verification.md) | M0 验证记录 |
| [docs/runbooks/m1-verification.md](docs/runbooks/m1-verification.md) | M1 验证记录 |
| [docs/runbooks/m2-verification.md](docs/runbooks/m2-verification.md) | M2 验证记录 |
| [docs/runbooks/m3-verification.md](docs/runbooks/m3-verification.md) | M3 验证记录 |
| [docs/runbooks/m4-verification.md](docs/runbooks/m4-verification.md) | M4 验证记录 |
| [docs/runbooks/final-acceptance.md](docs/runbooks/final-acceptance.md) | 最终 10 步验收矩阵与证据 |

## 计划中的目录结构

```text
DataPivot/
  backend/        # FastAPI + Celery + LangGraph
  frontend/       # React + AntD
  infra/          # Docker Compose、Doris/DS/PG/MySQL 配置
  scripts/        # 种子数据、API 客户端生成、smoke
  docs/           # 规格与计划
  Makefile
  .env.example
```

## 快速开始

> MinIO 镜像不可用时，可先不启动 Compose，直接连接本机 PostgreSQL（55434）运行应用；对象存储自动回退到本地目录。

```bash
cp .env.example .env
make up-infra-lite   # PostgreSQL + MySQL + Redis + MinIO（MinIO 镜像可用时）

# 后端
cd backend
uv sync --extra dev
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --port 8001

# 前端（另开终端）
cd frontend
pnpm install
pnpm dev
```

```bash
make test            # 后端 + 前端单元/集成测试
make bench           # 应用启动后的性能冒烟
make up-full         # 追加 Doris + DolphinScheduler（镜像与资源就绪时）
```

默认账号（演示环境）：

| 角色 | 用户名 | 密码 |
|---|---|---|
| 管理员 | `admin` | `DataPivot@2026` |
| 数据运维工程师 | `ops` | `DataPivot@2026` |
| 数据工程师 | `engineer` | `DataPivot@2026` |
| 数据分析师 | `analyst` | `DataPivot@2026` |
| 业务用户 | `viewer` | `DataPivot@2026` |

## 10 步验收

1. `make up-lite` + `make seed` 冷启动
2. MySQL + CSV 双源采集到 ODS
3. DWD/DWS 建模、ETL、调度、血缘
4. 质量规则、核心指标、指标 API、经营看板
5. 故障注入：新鲜度延迟 + 质量失败
6. Agent 自动诊断并生成带证据的根因
7. 审批 → 执行 → 自动验证 → 复盘
8. 智能问数：回款率问题返回 SQL/图表/口径
9. Trace 与审计完整可查
10. `make up-full` 验证 DolphinScheduler 真实调度

详见 [docs/requirements.md](docs/requirements.md) §8。

## 与 pa 的关系

DataPivot 与同工作区下的 `pa` 是**完全独立**的项目：

- 独立 git 仓库（`DataPivot/.git`）。
- 父仓库 `WorkingSpace` 通过 `.gitignore` 忽略 `DataPivot/`。
- 不共享代码、依赖、配置或运行环境。

## 范围边界

首版是**本地可运行的参考实现**，不承诺生产级高可用、多租户、实时 CDC、完整 BI 设计器、企业 SSO、模型训练/评测平台。详见 requirements §2.2。
