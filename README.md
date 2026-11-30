# DataPivot

Agent 原生的数据中台参考实现，面向中国通信服务行业**通信工程项目经营**场景。

DataPivot 把数据中台（采集、治理、数仓、指标、数据服务）与 AI 中台（模型网关、Agent 运行时、工具注册、RAG、Trace）组合成一个可本地一键启动的完整系统。它的核心不是"数据平台旁边加一个聊天框"，而是让 Agent 通过受控工具真正操作平台，完成**数据运维自治**闭环：

> 告警 → 自动只读诊断 → 证据链 → 修复方案 → 人工审批 → 执行 → 验证 → 复盘 → 记忆

## 当前状态

- 需求规格：已完成，待评审
- 架构设计：已完成，待评审
- 实施计划：M0 已细化；M1–M4 见路线图
- 代码实现：M0 已完成（认证/RBAC/审计/前端壳/OpenAPI/测试/Smoke/E2E）
- **当前阻塞**：MinIO 镜像不可用；`make up-infra-lite` 冷启动与 `m0-foundation` tag 待提供镜像。详见 [docs/runbooks/m0-verification.md](docs/runbooks/m0-verification.md)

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

## 计划中的快速开始

> 以下命令在 M0 冷启动验收完成后可用；当前 MinIO 镜像阻塞了 `make up-infra-lite`。

```bash
cp .env.example .env
make up-lite      # PostgreSQL + MySQL + Doris + MinIO + Redis + backend + worker + frontend
make seed         # 生成并导入默认规模示例数据
make test         # 后端 + 前端单元/集成测试
make e2e          # 10 步验收脚本（lite）
make up-full      # 追加 DolphinScheduler，验证真实调度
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
