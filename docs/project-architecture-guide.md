# DataPivot 项目架构讲解书

> 面向通信工程项目经营场景的数据中台参考实现  
> 从技术选型、代码架构、数据链路，到部署运维与二次开发

| 项目 | 内容 |
|---|---|
| 文档版本 | v1.0 |
| 编写日期 | 2026-12-03 |
| 适用代码 | `main` / `feature/whitepaper-v1`，提交 `49b3a7f` |
| 文档状态 | 可交付 |
| 读者 | 架构师、后端/前端工程师、测试工程师、实施与运维人员 |
| 关联文档 | `README.md`、`docs/requirements.md`、`docs/architecture.md`、`docs/data-model.md`、`docs/ui-pages.md`、`docs/whitepaper-traceability.md`、`docs/acceptance/whitepaper-acceptance.md` |

---

## 阅读指南

不同角色可按以下路径阅读：

| 角色 | 建议阅读 |
|---|---|
| 新加入的工程师 | 第 1、2、3、4、5、6 章 → 第 10 章开发手册 |
| 架构评审 | 第 2、3、4、5、8 章 |
| 测试工程师 | 第 7、9、11 章 |
| 实施/运维 | 第 2、9、11 章，附录 A/B/C/E |
| 产品/业务 | 第 1、7 章 |

文档中的命令默认在仓库根目录执行。Windows 下 `make` 命令通过 Git Bash 运行；`pnpm`、`uv`、`docker` 需提前安装。

---

# 第一部分 项目全景

## 1.1 项目定位

DataPivot 是一个**本地可运行的通信工程项目经营数据中台参考实现**。它覆盖数据中台的完整链路：

```text
数据采集 → 数据仓库 → 数据治理 → 指标体系 → 数据服务 → 经营看板
```

目标不是交付一个生产级 SaaS，而是提供一套**可启动、可演示、可验收、可二次开发**的完整实现：

- 业务侧：项目、合同、进度、结算、回款、成本等通信工程经营数据。
- 平台侧：采集、建模、治理、标准、质量、开发、资产、服务、看板。
- 管理侧：组织、用户、角色、功能资源、数据权限、审计、系统设置。

## 1.2 业务背景

通信服务行业的工程项目经营具有以下特点：

- 项目周期长，合同、进度、结算、回款、成本分散在多个系统。
- 经营分析需要按区域、业务线、客户、项目状态等多维度汇总。
- 数据质量与口径一致性直接影响收入、回款率、毛利率等指标。
- 数据需要分级授权，字段级脱敏和导出审计是刚需。

DataPivot 用一套合成数据把上述场景完整串起来，便于演示和验证。

## 1.3 范围与非目标

**本版包含：**

- 数据采集：MySQL 源库、CSV/Excel/TXT/LOG 文件导入。
- 数仓建模：ODS/DWD/DWS/DWM/APP 五层。
- 数据治理：元数据、血缘、质量、标准、规范设计。
- 数据开发：离线/实时任务、DAG 画布、资源库、SQL 探索。
- 数据资产与服务：资产目录、权限申请、API 发布/订阅/调用。
- 经营看板与指标中心。
- 统一大后台：组织、权限、审计、数据策略、系统设置。

**本版不包含：**

- AI/Agent、知识库、RAG、智能问数。
- 生产级高可用、多租户、企业 SSO。
- 实时 CDC（当前用轮询/线程模拟）。
- 完整 BI 设计器、跨集群调度。
- 模型审批、执行对比等白皮书“待开发”能力。

## 1.4 角色与权限

系统内置 5 个角色，种子账号密码统一为 `123456`：

| 角色 | 账号 | 主要权限 |
|---|---|---|
| 平台管理员 | `admin` | 全部权限，含统一大后台 |
| 数据运维工程师 | `ops` | 只读运维、治理、审批 |
| 数据工程师 | `engineer` | 数据开发、治理、指标、服务 |
| 数据分析师 | `analyst` | 指标、服务、目录与看板 |
| 业务用户 | `viewer` | 目录、指标、看板只读 |

权限码共 12 个：`ops:read`、`dev:write`、`governance:write`、`metric:write`、`service:write`、`system:admin`、`catalog:read`、`catalog:write`、`metric:read`、`dashboard:read`、`approval:manage`、`admin:access`。

用户可属于多个部门（`admin` 同时属于总部与华东大区），登录时必须选择部门，登录后可在顶栏切换。

## 1.5 功能地图

| 白皮书章节/模块 | 前端入口 | 核心能力 | 后端模块 |
|---|---|---|---|
| 统一入口与登录 | `/login`、`/portal` | 验证码、选部门、双入口 | `auth`、`org` |
| 工作台 | `/workbench` | 待办、收藏、全局搜索 | `workbench` |
| 数据集成 | `/dev/integration` | 业务板块、离线/实时同步、文件导入 | `ingestion` |
| 元数据管理 | `/metadata` | 元模型包、元模型、关系、元数据维护 | `metamodel`、`catalog` |
| 规范设计 | `/design` | 主题域、表分层、逻辑/物理模型、数据表 | `design` |
| 数据标准 | `/standards` | 标准规范、数据元、码表、词根 | `standards` |
| 数据质量 | `/quality` | 规则、任务、结果、问题、白名单、专项任务 | `governance/quality` |
| 数据开发 | `/development` | 离线/实时开发、资源库、数据探索 | `development`、`workflow` |
| 数据资产 | `/assets` | 目录、发布、权限申请/审核/授权 | `asset` |
| 数据服务 | `/services` | API 生命周期、集市、订阅、应用、推送 | `service_gateway` |
| 管理中心 | `/management` | 数据源、数据湖、全局配置 | `management`、`catalog` |
| 统一大后台 | `/admin/*`、`/system/*` | 用户/角色/部门/权限/审计/设置 | `users`、`org`、`audit`、`system` |
| 指标中心（扩展） | `/assets/metrics` | 指标 CRUD、维度、版本、认证、预览 | `metrics` |
| 经营看板（扩展） | `/assets/dashboard` | 合同、产值、收入、回款概览 | `dashboard` |
| 工作流画布 | `/development/workflows` | DAG 画布、节点配置、保存、执行 | `workflow` |

## 1.6 术语表

| 术语 | 说明 |
|---|---|
| ODS | 贴源数据层，保留源系统原始结构 |
| DWD | 数据明细层，清洗后的明细事实 |
| DWS | 数据服务层，按主题汇总 |
| DWM | 标签数据层，面向标签/宽表 |
| APP | 应用数据层，直接服务看板/接口 |
| 元模型 | 描述“元数据”的模型，如 Table、Column、Job |
| 主题域 | 业务对象的分组，默认 L1/L2/L3 三层 |
| 物理模型 | 可生成 DDL 并落到 Doris 的表结构 |
| 质量规则 | 字段级、表级、跨表级的校验规则 |
| 数据资产 | 可发布、可授权、可订阅的数据对象 |
| 数据服务 | 通过 API Key 鉴权对外提供数据的接口 |
| 工作流 | 由节点和边组成的 DAG 定义 |
| 审批票据 | 通用审批对象，服务资产、API、推送等场景 |

---

# 第二部分 总体架构

## 2.1 架构原则

1. **模块化单体**：一个 FastAPI 应用按领域分模块，避免早期微服务复杂度。
2. **本地优先**：所有基础设施可 Docker Compose 一键启动。
3. **契约先行**：FastAPI OpenAPI 是前后端唯一契约。
4. **执行可追溯**：任务、审批、授权、调用都有运行记录与审计。
5. **默认安全**：SQL 只读、表白名单、审批、脱敏、密钥加密。
6. **可测试**：外部依赖均有适配器，测试不依赖真实网络。
7. **渐进演进**：新增能力以 additive migration 和独立模块接入。
8. **统一入口**：一个 SPA，通过入口页区分“数据治理实施平台”和“统一大后台”。

## 2.2 逻辑架构

```mermaid
flowchart TB
    subgraph Client["浏览器"]
        PORTAL["统一入口 /portal"]
        GOV["数据治理实施平台<br/>React + AntD + ECharts + React Flow + CodeMirror"]
        ADMIN["统一大后台<br/>React + AntD"]
    end

    subgraph App["DataPivot 应用（模块化单体）"]
        API["FastAPI /api/v1"]
        MW["TraceId / CORS / 异常处理"]
        CORE["核心服务<br/>auth / org / rbac / approval / audit"]
        DOMAIN["领域模块<br/>catalog / metamodel / design / standards<br/>ingestion / quality / development / workflow<br/>asset / service_gateway / management<br/>metrics / dashboard"]
        WF["Workflow Engine<br/>DAG 校验 / 拓扑执行 / 节点日志"]
        RT["RealtimeManager<br/>后台线程轮询"]
    end

    subgraph Worker["异步能力（可选）"]
        CELERY["Celery Worker / Redis Broker"]
    end

    subgraph Data["数据与基础设施"]
        PG[("PostgreSQL 16<br/>元数据/组织/审批/审计")]
        DORIS[("Apache Doris 3.1.4<br/>ODS/DWD/DWS/DWM/APP")]
        MYSQL[("MySQL 8.4<br/>源业务库")]
        MINIO[("MinIO<br/>文件/脚本/导出")]
        REDIS[("Redis 7<br/>缓存/队列/限流")]
        DS["DolphinScheduler 3.4.3（可选）"]
    end

    PORTAL --> GOV
    PORTAL --> ADMIN
    GOV --> API
    ADMIN --> API
    API --> MW
    MW --> CORE
    MW --> DOMAIN
    DOMAIN --> WF
    RT --> DORIS
    RT --> MYSQL
    WF --> CELERY
    CELERY --> DORIS
    CELERY --> MYSQL
    CELERY --> MINIO
    DOMAIN --> PG
    DOMAIN --> DORIS
    DOMAIN --> MINIO
    WF --> PG
    CORE --> PG
    API --> REDIS
    WF -. 可选 .-> DS
```

## 2.3 分层职责

| 层 | 职责 | 代码位置 |
|---|---|---|
| 表现层 | 页面、路由、权限可见性、交互反馈 | `frontend/src` |
| 接口层 | HTTP 路由、参数校验、鉴权依赖 | `backend/app/modules/*/router.py` |
| 服务层 | 业务规则、事务、编排 | `backend/app/modules/*/service.py` |
| 集成层 | Doris、MySQL、MinIO、调度器、SQL 护栏 | `backend/app/integrations` |
| 模型层 | SQLAlchemy 模型、Pydantic Schema | `backend/app/modules/*/models.py`、`schemas.py` |
| 基础设施层 | 配置、数据库会话、Redis、日志、异常 | `backend/app/config.py`、`db.py`、`redis.py`、`errors.py`、`logging.py` |

## 2.4 部署拓扑

### lite 模式

用于本地开发与 M0/M1 验证：

```text
Docker Compose:
  postgres:16-alpine     → 127.0.0.1:55434
  mysql:8.4              → 127.0.0.1:13308
  redis:7-alpine         → 127.0.0.1:6379
  minio (本地构建镜像)    → 9000 / 9001

本机进程:
  FastAPI (uvicorn)      → 127.0.0.1:8001
  Vite dev server        → 127.0.0.1:5173
```

### full 模式

追加 Doris 与 DolphinScheduler：

```text
Doris FE  → 8030 / 9030 / 9010
Doris BE  → 8040 / 9050 / 9060
ZooKeeper → 2181（容器内）
DS API    → 12345
DS Master → 5678
DS Worker → 1234
DS Alert  → 50052
```

> full 模式对 Docker VM 内存要求较高。Doris FE/BE 与 DS Worker 同时运行建议至少 12–16GB 可用内存；否则 Worker 可能因内存阈值拒绝任务。

## 2.5 关键数据流

1. **同步读**：浏览器 → FastAPI → 领域服务 → PostgreSQL/Doris → JSON。
2. **同步写**：浏览器 → FastAPI → 领域服务 → PostgreSQL；关键操作写审计。
3. **采集**：MySQL/文件 → `ingestion` → Doris ODS。
4. **建模执行**：`design` 生成 DDL → Doris 建表 → 注册 `data_tables`。
5. **ETL**：`warehouse` → SQL 护栏 → LocalScheduler/DolphinScheduler → Doris。
6. **服务调用**：API Key → 限流 → 缓存 → SQL 执行 → 调用日志。
7. **实时任务**：`RealtimeManager` 后台线程 → 轮询 → 更新实例计数。

## 2.6 架构决策摘要

| 决策 | 选择 | 理由 | 代价/边界 |
|---|---|---|---|
| 应用形态 | 模块化单体 | 降低本地运行与联调成本 | 高并发需拆分 |
| 前端形态 | 单 SPA + 双布局 | 统一登录与权限 | 首包较大，已做 manualChunks |
| 元数据库 | PostgreSQL | JSONB、事务、生态成熟 | 与 DS 共用实例需隔离库 |
| 数仓 | Apache Doris | 实时分析、MySQL 协议、Stream Load | 本地资源占用高 |
| 源库 | MySQL | 贴近通信行业常见业务库 | 需处理字符集与时区 |
| 调度 | Local + DS 适配器 | 本地可跑，生产可接 | 适配器能力有限 |
| 文件存储 | 本地/MinIO 双实现 | 离线可用，线上可切对象存储 | 需配置切换 |
| 异步 | Celery 可选 + 同步默认 | 演示简单，保留扩展 | 默认不启动 Worker |
| 实时 | 后台线程轮询 | 不引入 CDC 组件 | 非真正实时 |

---

# 第三部分 技术选型

## 3.1 选型总表

| 层 | 技术 | 版本 | 用途 |
|---|---|---|---|
| 前端框架 | React + TypeScript | 19 / 5.7 | SPA |
| 构建 | Vite | 6 | 开发与生产构建 |
| UI | Ant Design | 5 | 组件库 |
| 路由 | React Router | 7 | 路由与布局 |
| 数据请求 | TanStack Query | 5 | 查询缓存与失效 |
| 状态 | Zustand | 5 | 登录态 |
| 图表 | ECharts + echarts-for-react | 5 | 经营看板 |
| 画布 | @xyflow/react | 12 | DAG 画布 |
| 编辑器 | CodeMirror 6 | 6 | SQL 编辑 |
| 后端框架 | FastAPI | ≥0.115 | HTTP API |
| ORM | SQLAlchemy | 2 | 模型与事务 |
| 迁移 | Alembic | ≥1.13 | 20 个版本迁移 |
| 校验 | Pydantic | 2 | 请求/响应模型 |
| 配置 | pydantic-settings | 2 | `.env` 加载 |
| 认证 | PyJWT + Argon2 | — | JWT / 密码哈希 |
| SQL 解析 | sqlglot | ≥25 | 只读与 ETL 护栏 |
| 文件处理 | pandas + openpyxl | — | CSV/Excel 预览导入 |
| 异步 | Celery + Redis | 5.4 | 可选异步任务 |
| 日志 | structlog | — | JSON 日志与脱敏 |
| 元数据库 | PostgreSQL | 16 | 应用数据 |
| 数仓 | Apache Doris | 3.1.4 | 分层建模 |
| 源库 | MySQL | 8.4 | 业务源数据 |
| 对象存储 | MinIO | 2025-04-22 | 文件对象 |
| 缓存 | Redis | 7 | 缓存/限流/队列 |
| 调度 | DolphinScheduler | 3.4.3 | full 模式调度 |
| 测试 | pytest / Vitest / Playwright | — | 单元/契约/E2E |

## 3.2 前端选型理由

- **React 19 + TypeScript**：生态成熟、类型安全，适合复杂中后台。
- **Ant Design 5**：表格、表单、树、抽屉等中后台组件齐全，中文场景友好。
- **TanStack Query**：把服务端状态与 UI 状态分离，`useApi` 统一封装查询。
- **Zustand**：登录态轻量，避免 Redux 样板代码。
- **React Flow**：DAG 画布事实标准，支持拖拽、连线、缩放、适配视口。
- **ECharts**：经营看板图表能力完整，中文文档好。
- **CodeMirror 6**：SQL 高亮与编辑，体积小于 Monaco。

## 3.3 后端选型理由

- **FastAPI**：类型驱动、OpenAPI 自动生成、依赖注入适合权限与事务。
- **SQLAlchemy 2**：显式模型与关系，支持 JSONB、复杂查询。
- **Alembic**：可追踪的 schema 演进，20 个迁移覆盖全部模块。
- **Pydantic 2**：请求校验、响应序列化、配置管理一体化。
- **sqlglot**：数据库方言无关的 SQL AST，可实现只读/白名单/ETL 校验。
- **structlog**：结构化日志，配合 trace id 与敏感字段脱敏。

## 3.4 存储选型理由

| 存储 | 为什么 | 不适合放什么 |
|---|---|---|
| PostgreSQL | 元数据、组织、审批、审计等事务数据；JSONB 存配置 | 海量明细事实 |
| Doris | 列式分析、五层建模、Stream Load 导入 | 高频事务更新 |
| MySQL | 模拟源业务库，贴近真实采集场景 | 平台自身元数据 |
| MinIO | 文件、脚本、导出物；S3 兼容 | 结构化明细 |
| Redis | API 缓存、限流计数、Celery broker | 持久业务数据 |

## 3.5 调度与执行选型

- **Local 适配器**：默认模式，直接执行 ETL SQL，记录 `scheduler_runs`，零外部依赖。
- **DolphinScheduler 适配器**：登录、项目定位、SQL 任务发布、上线、触发、状态同步。
- **工作流引擎**：应用内 DAG，负责节点拓扑、执行、日志、重试/停止/补数。
- **实时任务**：`RealtimeManager` 使用后台线程轮询，模拟微批增量。

## 3.6 版本锁定与可重复构建

`infra/versions.env` 固定基础设施镜像版本：

```text
postgres:16-alpine
mysql:8.4
redis:7-alpine
zookeeper:3.9
apache/doris:fe-3.1.4 / be-3.1.4
apache/dolphinscheduler-*:3.4.3
minio/minio:RELEASE.2025-04-22T22-12-26Z
```

MinIO 因镜像源问题采用官方中国镜像下载二进制后本地构建，`make minio-image` 可重复执行并校验 sha256。

## 3.7 选型边界

| 场景 | 当前选择 | 生产建议 |
|---|---|---|
| 高并发 | 单 uvicorn 进程 | Gunicorn/Uvicorn workers + 负载均衡 |
| 任务异步 | 默认同步，Celery 可选 | 启动独立 Worker + Beat |
| 实时采集 | 线程轮询 | Flink/CDC/Debezium |
| 多租户 | 单租户 + 部门维度 | 租户隔离与行级安全 |
| 对象存储 | 本地/MinIO | S3/OSS + 生命周期策略 |
| 认证 | 本地账号 | SSO/OIDC/LDAP |

---

# 第四部分 后端架构

## 4.1 目录结构

```text
backend/
  alembic/
    versions/                 # 0001–0020 迁移
  app/
    main.py                   # 应用工厂与路由注册
    config.py                 # pydantic-settings 配置
    db.py                     # Engine / Session
    redis.py                  # Redis 客户端
    errors.py                 # ApiError + RFC7807 处理
    logging.py                # structlog JSON + 脱敏
    deps.py                   # 公共依赖（IP、trace）
    openapi.py                # 导出 OpenAPI
    seed.py                   # 权限/角色/用户/部门/分层
    demo_seed.py              # 演示数据（模型、指标、API）
    demo_reset.py             # 重置演示数据
    audit/                    # trace 中间件、审计服务与查询
    security/                 # 当前用户、RBAC、密码、密钥
    integrations/
      doris.py                # 查询、建表、Stream Load
      doris_ddl.py            # DDL 生成
      mysql_source.py         # MySQL 源采集
      sql_guard.py            # SELECT / ETL 护栏
      lineage.py              # 血缘与影响分析
      object_store.py         # 本地/MinIO
      scheduler/              # base / local / dolphinscheduler / factory
    workers/                  # Celery 应用与任务
    modules/                  # 领域模块（见 4.8）
  tests/
    unit/                     # 单元与集成测试
```

## 4.2 请求生命周期

```text
请求
  → TraceIdMiddleware（X-Request-ID）
  → CORS
  → FastAPI 路由匹配
  → 依赖注入
      ├─ DbDep：数据库会话
      ├─ CurrentUser：解析 JWT
      └─ require_permission(...)：RBAC 校验
  → Router：参数校验（Pydantic）
  → Service：业务规则与事务
  → SQLAlchemy / Doris / MinIO / Redis
  → 响应模型序列化
  → 异常：ApiError → application/problem+json
```

统一错误响应：

```json
{
  "type": "about:blank",
  "title": "forbidden",
  "status": 403,
  "detail": "缺少权限: system:admin",
  "details": null,
  "trace_id": "…"
}
```

前端 `ApiError` 读取 `title/code`、`detail`、`details`，401 时自动清理 token 并跳转登录。

## 4.3 配置系统

配置来自环境变量与仓库根 `.env`：

```python
model_config = SettingsConfigDict(
    env_file=(REPO_ROOT / ".env", ".env"),
    extra="ignore",
    case_sensitive=False,
)
```

关键配置：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `APP_ENV` | `dev` | `dev/test/prod`；`test` 时验证码返回 debug_code |
| `SECRET_KEY` | 必填 ≥32 字符 | JWT、验证码、数据源密码加密 |
| `DATABASE_URL` | PostgreSQL DSN | 元数据库 |
| `REDIS_URL` | `redis://localhost:6379/0` | 缓存/限流 |
| `CORS_ORIGINS` | `["http://localhost:5173"]` | 允许的来源 |
| `JWT_ACCESS_TTL_MINUTES` | 15 | 访问令牌有效期 |
| `JWT_REFRESH_TTL_DAYS` | 7 | 刷新令牌有效期 |
| `CAPTCHA_ENABLED` | true | 登录验证码开关 |
| `REQUIRE_DEPARTMENT_SELECTION` | true | 多部门必须选择 |
| `REGISTRATION_ENABLED` | false | 注册开关 |
| `SCHEDULER_ADAPTER` | local | `local` / `ds` |
| `OBJECT_STORE` | local | `local` / `minio` |
| `MINIO_*` | — | MinIO 连接与桶 |
| `DORIS_*` | — | Doris 连接 |
| `MYSQL_SOURCE_URL` | 空 | 源库 DSN |
| `DS_*` | — | DolphinScheduler 连接 |

## 4.4 统一错误模型

- `ApiError(code, message, status_code, details)`。
- 通过 `@app.exception_handler(ApiError)` 返回 `application/problem+json`。
- `title` 是机器可读错误码，`detail` 是中文提示，`details` 放结构化补充信息。
- 前端根据 `title` 做分支，例如 `department_required` 弹出部门选择。

常见错误码：

| 错误码 | 含义 |
|---|---|
| `invalid_credentials` | 用户名或密码错误 |
| `captcha_required` / `captcha_invalid` | 验证码缺失/错误/过期 |
| `department_required` | 多部门账号需选择部门 |
| `forbidden` | 缺少权限 |
| `not_found` | 资源不存在 |
| `conflict` | 唯一键冲突 |
| `invalid_dag` / `cycle` / `invalid_edge` | 工作流定义非法 |
| `rate_limited` | 数据服务调用超限 |
| `captcha_invalid` | 验证码错误 |

## 4.5 认证与会话

- 登录：账号 + 密码 + 图形验证码；多部门账号需选择部门。
- JWT：访问令牌 15 分钟，刷新令牌 7 天。
- 刷新：`POST /api/v1/auth/refresh`。
- 当前用户：`GET /api/v1/auth/me`，返回角色、权限、部门列表、当前部门。
- 切换部门：`POST /api/v1/auth/switch-department`，返回新的 token bundle。
- 密码：Argon2 哈希。
- 验证码：4 位大写字母/数字，JWT 载荷保存 5 分钟；SVG 直接渲染。
- 注册：默认关闭；开启后走 `REGISTRATION_ENABLED` 与部门校验。

> 安全说明：演示验证码把字符直接渲染在 SVG 文本中，便于自动化测试和演示；生产环境应替换为图片扭曲、行为验证或短信验证码。

## 4.6 RBAC 与数据权限

**功能权限：**

```text
用户 ──< 用户角色 >── 角色 ──< 角色权限 >── 权限码
```

- `require_permission("dev:write")` 作为 FastAPI 依赖。
- 多角色权限取并集。
- 前端 `navigation.tsx` 用 `roles`/`permissions` 控制菜单可见性；`RequireAccess` 控制路由访问。

**数据权限（`data_policies`）：**

| 字段 | 说明 |
|---|---|
| `subject_type` | `user` / `role` / `*` |
| `subject` | 用户名、角色码或 `*` |
| `table_name` | 目标表 |
| `column_name` | 目标字段（可空=整表） |
| `effect` | `allow` / `deny` |
| `mask_type` | `full` / `partial` / `hash` |
| `enabled` | 是否启用 |

脱敏规则：

- `full` → `***`
- `partial` → 保留首尾各 2 位
- `hash` → SHA-256 前 8 位

## 4.7 审计与可观测性

- **Trace**：`TraceIdMiddleware` 为每个请求生成/透传 `X-Request-ID`，写入响应头与错误体。
- **审计**：`AuditService.record(...)` 记录操作者、动作、资源、前后值、IP、UA、trace_id。
- **查询**：`GET /api/v1/audit-logs`，支持筛选与 CSV 导出。
- **日志**：structlog JSON；对 `password/secret/token/api_key/authorization` 等键自动脱敏。
- **健康检查**：
  - `GET /healthz`：进程存活。
  - `GET /readyz`：数据库、Redis、Doris、MinIO、调度器逐项检查；任一失败返回 503 `degraded`。
  - `GET /api/v1/system/health`：运行态健康信息。

## 4.8 模块清单

| 模块 | 路由前缀（均在 `/api/v1` 下） | 职责 | 关键表 |
|---|---|---|---|
| `auth` | `/auth` | 验证码、登录、刷新、当前用户、切部门、注册 | `users`、`departments` |
| `users` | `/users`、`/roles`、`/permissions` | 用户、角色、权限管理 | `users`、`roles`、`permissions` |
| `org` | `/departments`、`/function-resources`、`/role-resources` | 部门树、功能资源、角色授权 | `departments`、`function_resources` |
| `approval` | `/approvals` | 通用审批票据 | `approval_tickets` |
| `workbench` | `/workbench` | 待办、收藏、全局搜索 | `favorites` |
| `asset` | `/assets`、`/asset-directories`、`/asset-permission-requests`、`/asset-grants` | 资产目录、发布、权限申请与授权 | `assets`、`asset_*` |
| `management` | `/management`、`/management/config` | 数据湖、全局配置 | `data_lakes`、`system_settings` |
| `metamodel` | `/metamodel-packages`、`/metamodels` | 元模型包、元模型、关系 | `metamodel_*` |
| `standards` | `/standard-norms`、`/data-elements`、`/code-tables`、`/word-roots` | 标准规范、数据元、码表、词根 | `standard_*`、`data_elements` |
| `design` | `/theme-domain-*`、`/table-layers`、`/design-models`、`/data-tables` | 主题域、分层、逻辑/物理模型、建表 | `theme_*`、`design_models`、`data_tables` |
| `development` | `/resource-*`、`/udfs`、`/explore`、`/realtime-tasks` | 资源库、UDF、SQL 探索、实时任务 | `resource_*`、`udfs` |
| `workflow` | `/workflows`、`/workflow-runs` | DAG 定义、校验、执行、运行记录 | `workflows`、`workflow_nodes`、`workflow_edges`、`workflow_runs` |
| `catalog` | `/datasources`、`/catalog` | 数据源、表/字段、同步、血缘、影响分析 | `datasources`、`catalog_tables`、`catalog_columns` |
| `ingestion` | `/business-domains`、`/tasks`、`/runs`、`/files`、`/file-imports` | 业务板块、采集任务、文件导入 | `ingestion_*`、`file_*` |
| `warehouse` | `/warehouse`、`/scheduler` | 数仓模型、DDL、SQL 预览、ETL、调度运行 | `warehouse_models`、`etl_tasks`、`scheduler_*` |
| `governance` | `/quality`、`/standards` | 规则、质量结果、标准字典 | `quality_*`、`standard_dicts` |
| `metrics` | `/metrics`、`/dimensions` | 指标、维度、版本、认证、查询 | `metrics`、`metric_*`、`dimensions` |
| `policy` | `/policies` | 数据权限策略 | `data_policies` |
| `dashboard` | `/dashboards` | 经营看板聚合 | 视图/查询 |
| `service_gateway` | `/data-apis`、`/service-catalog` | API、Key、限流、缓存、日志、订阅、应用、推送 | `data_apis`、`api_keys`、`api_call_logs`、`service_*` |
| `system` | `/system` | 设置、环境信息、健康 | `system_settings` |
| `audit` | `/audit-logs` | 审计查询与导出 | `audit_logs` |
| `admin` | `/healthz`、`/readyz`（无 `/api/v1` 前缀） | 存活与就绪 | — |

## 4.9 DAG 工作流引擎

**模型：**

- `workflows`：名称、编码、类型、状态、全局变量。
- `workflow_nodes`：`node_key`、`node_type`、`name`、`config`、`position_x/y`、`sort_order`。
- `workflow_edges`：`source_node_key` → `target_node_key`。
- `workflow_runs` / `workflow_node_runs`：运行实例与节点日志。

**校验：**

- `validate_dag(node_keys, edges)`：检查边引用存在、无环。
- 保存时先删除旧定义并 `flush`，再写入新定义，避免唯一约束冲突（本次修复点）。

**执行：**

1. `POST /workflows/{id}/run`。
2. `topological_order` 计算拓扑序。
3. 按拓扑序执行节点（当前为串行实现，保留并行扩展点）。
4. 节点执行器注册表：`data_sync`、`sql_script`、`quality_task`、`data_push`。
5. 记录每个节点的状态、读写行数、日志、错误；失败停止下游。
6. 支持立即执行、实时启动/停止/心跳、运行记录查询。

**实时：**

- `RealtimeManager` 为每个实时工作流启动后台线程。
- `REALTIME_POLLER_ENABLED=true` 时按 `REALTIME_INTERVAL_SECONDS` 轮询。
- 通过 `realtime/status` 查看计数。

## 4.10 调度适配器

```text
SchedulerAdapter (base)
  ├─ LocalSchedulerAdapter
  └─ DolphinSchedulerAdapter
```

- 工厂 `build_scheduler(db, doris, settings)` 根据 `SCHEDULER_ADAPTER` 选择。
- Local：校验 `INSERT INTO ... SELECT`，直接执行 Doris，写 `scheduler_runs`。
- DS：登录拿 `sessionId`，定位/创建项目，发布 SQL 任务，`release` 上线，触发实例，轮询状态。
- DS 3.4 要点：接口 `workflow-definition`、`executors/start-workflow-instance`、`workflow-instances/{id}`；必须 release；Worker 需默认租户与 MySQL JDBC 驱动。

## 4.11 数据集成与文件导入

- 业务板块 CRUD，采集任务按板块/名称/编码筛选。
- 离线同步：任务定义、启停、立即执行、运行实例、读写行数。
- 实时同步：任务启动/停止、计数。
- 文件导入：
  - 上传 → 对象存储（本地/MinIO）。
  - 预览前 N 行、识别列与类型。
  - 字段映射 + 简单清洗（trim、类型转换、空值、去重）。
  - 写入 Doris ODS。
  - 导入任务与导入记录可下载原文件、查看日志。

## 4.12 数仓与 ETL

- 模型定义：层（ODS/DWD/DWS/DWM/APP）、列、分区列、分桶数。
- DDL 生成与编辑；执行建表并注册数据表。
- SQL 试跑：`POST /warehouse/sql/preview`，只读护栏 + 行数限制。
- ETL 任务：目标表、SQL、cron；立即执行或交给调度适配器。
- 调度运行记录：`scheduler/workflows`、`scheduler/runs`。

## 4.13 指标引擎

- 指标模型：编码、名称、口径 SQL 模板、来源表、维度、版本、认证状态。
- 维度：`dimensions` 表，指标与维度多对多（`metric_dimensions`）。
- SQL 构建：
  - `{{dimensions}}` 替换为维度列。
  - `{{filters}}` 替换为过滤条件。
  - 维度与过滤值白名单校验，过滤值正则限制。
  - 自动补 `stat_month` 范围参数。
- 查询：`POST /metrics/{code}/query`，返回列与行。
- 版本：`GET /metrics/{code}/versions`；认证：`POST /metrics/{code}/certify`。
- 血缘：`GET /metrics/{code}/lineage`。

## 4.14 数据服务网关

**生命周期：**

```text
创建 → 测试 → 提交审核 → 发布 → 集市订阅 → 应用绑定 → API Key 调用 → 日志
```

**调用链：**

```text
POST /data-apis/{code}/invoke
  → API Key 鉴权（Bearer/X-API-Key）
  → Redis 限流（rate_limit_per_min）
  → Redis 缓存（cache_ttl）
  → 执行 SQL 模板
  → 写调用日志（应用、成功/失败、耗时、行数）
  → 返回 columns + rows + cached
```

**推送服务：**

- 推送申请 → 工单审核 → 工单配置 → 推送任务启用/执行 → 模拟投递记录。
- 当前为模拟投递，不做真实外部系统调用。

## 4.15 SQL 安全护栏

```python
validate_readonly(sql, allowed_tables)
  - 只允许单条语句
  - 只允许 SELECT / UNION
  - 表必须在白名单
  - 无 LIMIT 自动补 200

validate_etl(sql)
  - 只允许 INSERT INTO ... SELECT
```

指标查询另有维度/过滤值白名单与正则校验。

## 4.16 异步执行能力

- Celery 应用：`app/workers/celery_app.py`，Redis 作为 broker/backend。
- 任务：
  - `ingestion.run_task`
  - `etl.run_task`
- 当前 API 路由默认**同步执行**并直接返回结果；Celery 任务用于需要异步化的部署形态。
- 实时任务使用进程内线程，不依赖 Celery。
- Demo/Makefile 不强制启动 Worker；需要异步时单独运行 `celery -A app.workers.celery_app worker`。

## 4.17 外部集成适配器

| 适配器 | 文件 | 能力 |
|---|---|---|
| Doris | `integrations/doris.py` | 查询、建表、Stream Load、重定向重试 |
| MySQL 源 | `integrations/mysql_source.py` | 连接、表发现、批量读取 |
| SQL 护栏 | `integrations/sql_guard.py` | 只读/ETL 校验 |
| 血缘 | `integrations/lineage.py` | 表/字段上下游 |
| 对象存储 | `integrations/object_store.py` | 本地/MinIO |
| 调度 | `integrations/scheduler/*` | Local/DS |
| DDL | `integrations/doris_ddl.py` | 模型转 Doris DDL |

## 4.18 数据库迁移

- Alembic 迁移 `0001`–`0020`，覆盖认证、目录、采集、文件、数仓、治理、指标、服务、策略、组织审批资产、工作流、质量归档、文件导入、元模型、标准、设计、质量任务、开发、资产权限、服务目录。
- 常用命令：

```bash
cd backend
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "feat: xxx"
uv run alembic downgrade -1
uv run alembic current
uv run alembic history
```

> 不要手工修改 `alembic/versions` 中已应用的迁移；新增变更一律新建 revision。

---

# 第五部分 数据架构

## 5.1 三库分工

| 存储 | 数据库/模式 | 内容 |
|---|---|---|
| PostgreSQL | `datapivot` | 平台元数据、组织、审批、审计、资产、服务 |
| PostgreSQL | `datapivot_test` | 测试库 |
| PostgreSQL | `dolphinscheduler` | DS 元数据库（full 模式） |
| MySQL | `datapivot_source` | 模拟源业务库 |
| Doris | `datapivot` | ODS/DWD/DWS/DWM/APP |
| MinIO | `datapivot` 桶 | 文件、脚本、导出 |

## 5.2 MySQL 源模型

合成数据覆盖 10 张表：

```text
org            组织
customer       客户
supplier       供应商
project        项目
contract       合同
subcontract    分包合同
project_progress 项目进度
settlement     结算
payment        回款
cost           成本
```

生成脚本：

```bash
uv run python ../scripts/generate_seed.py --scale 0.2 --months 24
```

- 默认 24 个月。
- `--scale 0.2` 用于演示，减小数据量。
- `--seed` 固定随机种子，保证可重复。
- 会先 `TRUNCATE` 源表再批量插入。

## 5.3 Doris 分层模型

| 层 | 表/内容 | 说明 |
|---|---|---|
| ODS | `ods_org`、`ods_customer`、`ods_supplier`、`ods_project`、`ods_contract`、`ods_subcontract`、`ods_project_progress`、`ods_settlement`、`ods_payment`、`ods_cost`、`ods_project_ledger_file`、`ods_payment_flow_file` | 贴源，保留原始字段 |
| DWD | `dwd_project` 等明细 | 清洗、标准化、维度关联 |
| DWS | `dws_project_monthly`、`dws_region_monthly`、`dws_customer_monthly` | 项目/区域/客户月度汇总 |
| DWM | 标签/宽表 | 面向标签与画像 |
| APP | `app_project_ops_monthly`、`app_project_health_snapshot` | 看板与接口直接使用 |

Doris 表通常使用：

- `DUPLICATE KEY` 或 `UNIQUE KEY` 模型。
- ODS 表按 `dt` 分区，动态分区保留 24 个月、预建 3 个月。
- DWD/DWS/APP 事实表通常按 `stat_month` 分区。
- 分桶数按数据量配置（演示默认 4）。
- 通过 Stream Load 批量写入。

## 5.4 PostgreSQL 元数据域

| 域 | 主要表 |
|---|---|
| 组织与权限 | `users`、`roles`、`permissions`、`departments`、`user_roles`、`role_permissions`、`function_resources` |
| 审批 | `approval_tickets`、`approval_actions` |
| 数据源/数据湖 | `datasources`、`data_lakes`、`business_domains` |
| 采集 | `ingestion_tasks`、`ingestion_runs`、`file_assets`、`file_import_tasks`、`file_import_records` |
| 工作流 | `workflows`、`workflow_nodes`、`workflow_edges`、`workflow_runs`、`workflow_node_runs` |
| 元模型 | `metamodel_packages`、`metamodels`、`metamodel_relations` |
| 规范设计 | `theme_domain_layers`、`theme_domains`、`table_layers`、`design_models`、`design_model_columns`、`data_tables` |
| 数据标准 | `standard_norms`、`data_element_categories`、`data_elements`、`code_table_categories`、`code_tables`、`code_items`、`word_root_categories`、`word_roots` |
| 数据质量 | `quality_rules`、`quality_rule_templates`、`quality_results`、`quality_tasks`、`quality_issues`、`quality_whitelists` |
| 数据开发 | `resource_folders`、`resource_files`、`udfs`、`explorations` |
| 数据资产 | `asset_directories`、`assets`、`asset_permission_requests`、`asset_grants` |
| 数据服务 | `data_apis`、`api_keys`、`api_call_logs`、`service_catalog_*`、`applications`、`subscriptions`、`push_*` |
| 指标 | `metrics`、`metric_versions`、`dimensions`、`metric_dimensions` |
| 看板 | 查询视图/聚合 |
| 系统 | `data_policies`、`system_settings`、`audit_logs` |

> 全部表以 UUID 为主键，带 `created_at/updated_at`（部分表只有 `created_at`）。

## 5.5 指标口径示例

| 指标 | 口径 |
|---|---|
| 合同额 | 按签约月份汇总合同金额 |
| 产值 | 按项目进度确认的产值 |
| 收入 | 结算确认收入 |
| 回款率 | 回款 / 应收 |
| 毛利率 | (收入 - 成本) / 收入 |
| 项目健康度 | 进度、成本、回款、质量综合评分 0–100 |
| 逾期项目数 | 计划结束日期已过且未完成的项目数 |

## 5.6 演示数据生成

`make demo` 的执行顺序：

1. `uv sync --extra dev`
2. `alembic upgrade head`
3. `python -m app.seed`：权限、角色、用户、部门、主题域分层、表分层。
4. `scripts/generate_seed.py --scale 0.2`：生成 24 个月合成数据并写入 MySQL。
5. `python -m app.demo_seed`：
   - 注册 MySQL 数据源。
   - 同步元数据。
   - 创建 ODS 采集任务。
   - 构建 DWD/DWS 模型与 ETL。
   - 创建指标、维度、数据 API、标准字典、质量规则。
6. 启动后端 8001 与前端 5173。

## 5.7 数据权限与脱敏

详见 4.6。补充：

- 数据权限策略按 `user`/`role`/`*` 主体匹配。
- 字段级策略仅影响查询输出，不改变底层数据。
- 导出走权限检查；资产下载与查询授权有有效期。
- 策略优先级：`deny` 优先于 `allow`（实现上先收集命中策略再判断）。

## 5.8 分区、保留与容量

- Doris ODS 表按 `dt` 动态分区（默认保留 24 个月）；DWD/DWS/APP 事实表通常按 `stat_month` 分区。
- 质量错误数据归档可配置数据湖、表前缀、保留天数。
- 审计日志建议按时间归档；当前未内置自动清理。
- MinIO 对象建议配置生命周期策略。
- Demo 数据量约 50 万事实行（`scale=1`），默认演示使用更小规模。

---

# 第六部分 前端架构

## 6.1 技术栈

| 能力 | 技术 |
|---|---|
| 框架 | React 19 + TypeScript 5.7 |
| 构建 | Vite 6 |
| UI | Ant Design 5 + 图标 |
| 路由 | React Router 7 |
| 服务端状态 | TanStack Query 5 |
| 客户端状态 | Zustand 5 |
| 图表 | ECharts 5 |
| 画布 | @xyflow/react 12 |
| SQL 编辑 | CodeMirror 6 |
| 测试 | Vitest + Testing Library + Playwright |

## 6.2 目录结构

```text
frontend/
  src/
    app/
      router.tsx            # 路由表
      navigation.tsx        # 菜单与权限
      providers.tsx         # AntD + React Query
      RequireAccess.tsx     # 路由级权限
      layout/               # AppLayout / Sidebar / Topbar
    api/
      client.ts             # fetch 封装、token、ApiError
      hooks.ts              # useApi / apiPost / apiPut / apiDelete / apiUpload
      queryClient.ts        # QueryClient
      generated.ts          # OpenAPI 生成类型
    components/             # PageHeader、QueryFeedback、WorkflowCanvas 等
    features/
      auth/                 # Login / Register / ProtectedRoute / authStore
      portal/               # 统一入口
      workbench/            # 工作台
      integration/          # 数据集成
      development/          # 数据开发 + 工作流画布
      design/               # 规范设计
      metadata/             # 元数据管理
      standards/            # 数据标准
      quality/              # 数据质量
      assets/               # 数据资产
      services/             # 数据服务
      management/           # 管理中心
      metrics/              # 指标中心
      dashboard/            # 经营看板
      catalog/              # 元数据与血缘
      scheduling/           # 调度中心
      warehouse/            # 数仓开发
      system/               # 用户/角色/部门/权限/审计/设置
    styles/                 # theme / global
    utils/                  # labels、dashboard 等
  tests/
    e2e/                    # Playwright 用例
```

## 6.3 路由与双布局

- `/login`、`/register`：无布局。
- `/portal`：统一入口页。
- `/`：`AppLayout` 包裹受保护页面。
- `/admin/*`、`/system/*`：`AppLayout` 自动切换为“统一大后台”模式。
- `*`：重定向 `/`。

`AppLayout` 根据路径前缀决定品牌与侧边栏模式：

```tsx
const adminMode =
  location.pathname.startsWith("/admin") ||
  location.pathname.startsWith("/system");
```

## 6.4 导航与权限控制

`navigation.tsx` 定义 `NAV_GROUPS`，每个菜单项包含：

- `path`、`label`、`description`、`group`、`icon`
- 可选 `roles` 或 `permissions`

可见性规则：

```ts
canAccess(user, item):
  - 未登录 → false
  - admin 角色 → true
  - roles 命中任意一个 → 继续
  - permissions 命中任意一个 → 继续
```

三层防护：

1. 侧边栏隐藏无权限菜单。
2. `RequireAccess` 阻止直接输入 URL。
3. 后端 `require_permission` 最终兜底。

## 6.5 API 层

`apiFetch<T>(path, options, token)`：

- 自动拼接 `/api/v1`。
- 自动带 `Authorization: Bearer`。
- 401 时清理 token 并触发登出回调。
- 解析 `application/problem+json` 为 `ApiError(status, code, message, details)`。
- 204 返回 `undefined`。

封装：

```ts
useApi<T>(path)          // React Query 查询
apiPost / apiPut / apiDelete
apiUpload                // FormData
useRefreshAll()          // 写操作后失效所有查询
```

## 6.6 状态管理

- **服务端状态**：TanStack Query；key 默认为 `[path]`。
- **客户端状态**：Zustand `authStore`，持久化 token 到 `localStorage["datapivot.tokens"]`。
- **刷新策略**：写操作成功后调用 `useRefreshAll`，避免跨页数据过期。

## 6.7 通用组件

| 组件 | 作用 |
|---|---|
| `PageHeader` | 页面标题、描述、操作区 |
| `QueryFeedback` / `QueryError` | 加载/错误/重试 |
| `StatusTag` | 状态标签 |
| `StatCard` | 指标卡片 |
| `WorkflowCanvas` | DAG 画布、组件区、节点配置抽屉 |
| `PermissionGate` | 按钮级权限 |
| `RequireAccess` | 路由级权限 |

## 6.8 页面地图

**数据治理实施平台：**

| 菜单 | 路径 |
|---|---|
| 工作台 | `/workbench` |
| 数据集成 | `/dev/integration` |
| 数仓开发 | `/dev/warehouse` |
| 调度中心 | `/dev/scheduling` |
| 元数据与血缘 | `/governance/catalog` |
| 数据质量 | `/quality` |
| 数据标准 | `/standards` |
| 资产目录与权限 | `/assets` |
| 指标中心 | `/assets/metrics` |
| 数据服务 | `/services` |
| 经营看板 | `/assets/dashboard` |
| 开发任务与资源 | `/development` |
| 主题域与模型 | `/design` |
| 元模型与元数据 | `/metadata` |
| 数据源与数据湖 | `/management` |
| 工作流画布 | `/development/workflows`（从开发页进入） |

**统一大后台：**

| 菜单 | 路径 |
|---|---|
| 部门管理 | `/admin/departments` |
| 功能资源配置 | `/admin/function-resources` |
| 权限管理 | `/admin/permissions` |
| 用户与角色 | `/system/users` |
| 数据权限 | `/system/policies` |
| 审计日志 | `/system/audit` |
| 系统设置 | `/system/settings` |

## 6.9 工作流画布实现（含本次修复）

**组件：**

- `WorkflowPalette`：4 类节点按钮（数据同步、SQL 脚本、质量任务、数据推送）。
- `WorkflowCanvas`：React Flow 画布 + 背景 + 控制条。
- `WorkflowNodeConfigDrawer`：节点名称、类型、JSON 配置。

**状态模型：**

```text
WorkflowsPage
  ├─ selected: WorkflowDetail
  ├─ nodes: WorkflowCanvasNode[]
  ├─ edges: WorkflowCanvasEdge[]
  └─ WorkflowCanvas
       ├─ localNodes / localEdges
       ├─ nodesRef / edgesRef
       └─ emittedNodesRef / emittedEdgesRef
```

**关键修复：**

1. **节点可见性**：新增节点按网格布局，并在节点数量变化后 `fitView`，避免新节点落在视口外。
2. **状态同步**：使用 `applyNodeChanges` / `applyEdgeChanges` + ref 计算下一次状态，避免在 `setState` 更新函数中调用父组件 `onChange`。
3. **删除持久化**：`onEdgesChange` 使用最新的 `edgesRef`，删除连线后上报删除后的数组。
4. **保存 500**：后端 `_replace_definition` 先清空旧定义并 `flush`，再插入新定义，避免 `(workflow_id, node_key)` 唯一约束。
5. **连线可见性**：2px 深绿 `smoothstep` 连线 + 闭合箭头。

**保存载荷：**

```json
{
  "nodes": [
    {
      "node_key": "node_...",
      "node_type": "data_sync",
      "name": "数据同步",
      "config": {},
      "position_x": 275.66,
      "position_y": 64.77,
      "sort_order": 0
    }
  ],
  "edges": [{ "source_node_key": "node_a", "target_node_key": "node_b" }]
}
```

**回归用例：** `frontend/tests/e2e/canvas.spec.ts` 覆盖新增、拖动、连线、配置、保存、刷新、删除连线、删除节点与持久化。

## 6.10 构建与性能

```bash
pnpm dev          # Vite 开发服务器
pnpm build        # tsc --noEmit && vite build
pnpm typecheck    # tsc --noEmit
pnpm lint         # eslint
pnpm test --run   # Vitest
pnpm e2e          # Playwright
```

手动分块：

- `react`：React、React DOM、React Router
- `antd`：Ant Design、图标
- `charts`：ECharts
- `state`：TanStack Query、Zustand

> 构建仍会提示 `charts`、`index`、`antd` 超过 1.1MB 的体积警告；这是按包分块后的结果，不影响运行。

---

# 第七部分 关键业务流程

## 7.1 登录与多部门

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as 前端
    participant A as FastAPI
    participant DB as PostgreSQL

    U->>F: 输入账号/密码/验证码
    F->>A: POST /auth/login
    A->>A: 校验验证码
    A->>DB: 查询用户与密码
    alt 多部门
        A-->>F: 409 department_required + 部门列表
        F-->>U: 弹出部门选择
        U->>F: 选择部门
        F->>A: POST /auth/login + department_id
    end
    A-->>F: access_token + refresh_token
    F->>A: GET /auth/me
    A-->>F: 用户、角色、权限、部门
    F-->>U: 进入 /portal
```

## 7.2 数据采集到 ODS

```text
数据源注册 → 连接测试 → 元数据同步 → 创建采集任务
  → 选择源表/目标表/字段映射
  → 执行任务
  → MySQL 读取 → 清洗 → Doris Stream Load → ODS
  → 记录运行实例（状态、读写行数、日志）
```

文件导入类似：上传 → 预览 → 映射 → 导入 → ODS → 记录可下载。

## 7.3 建模到 APP

```text
主题域/分层配置
  → 逻辑模型（属性可引用数据元）
  → 实例化物理模型
  → DDL 预览/编辑
  → 执行建表（Doris）
  → 注册数据表
  → 编写 ETL（INSERT INTO ... SELECT）
  → 调度执行
  → DWS/APP 汇总
  → 指标/看板/API
```

## 7.4 质量巡检

```text
规则库/模板 → 表规则配置（字段/表/跨表）
  → 质量任务（一表一任务）
  → 立即/周期/补数执行
  → 质量结果（通过/失败、失败行数、错误数据）
  → 质检问题（草稿/发布）
  → 整改数据导入 → 比对
  → 白名单/归档
```

## 7.5 资产发布与授权

```text
表/视图/指标/API 详情 → 发布为资产 → 选择目录
  → 用户提交权限申请（查询/下载、有效期、说明）
  → 管理员审核
  → 通过生成授权（valid_from ~ valid_to）
  → 有效期内可查询/下载
  → 过期自动失效；可撤销
  → 有有效授权时禁止下架资产
```

## 7.6 API 发布、订阅与调用

```text
创建接口（脚本模式/资产模式）
  → 配置 path、返回形式、分页、参数
  → 测试
  → 提交审核 → 通过 → 发布
  → 接口集市展示
  → 应用申请订阅
  → 工单审批
  → 生成订阅与 API Key
  → 调用（鉴权 + 限流 + 缓存 + SQL）
  → 调用日志
  → 可中止调用
```

## 7.7 画布保存与执行

```text
选择/新建工作流
  → 组件区添加节点
  → 拖动布局
  → 连线定义上下游
  → 点击节点配置名称/类型/JSON
  → 保存（PUT /workflows/{id}）
  → 校验 DAG（无环、边引用有效）
  → 立即执行（POST /workflows/{id}/run）
  → 拓扑执行节点
  → 运行记录与节点日志
```

## 7.8 审批

- 通用票据：创建、通过、拒绝、取消、历史。
- 业务复用：资产权限、API 发布、服务订阅、推送工单。
- 工作台聚合“待我审批”的票据。

## 7.9 工作台

- **待办**：API 待审核、资产权限、推送工单、质检问题、失败任务。
- **收藏**：表、指标、API、资产。
- **搜索**：表/字段/指标/API/资产/质量规则，按类型分组。
- 数据来源：跨模块查询聚合，不额外落待办表。

---

# 第八部分 安全设计

## 8.1 身份与密码

- Argon2 哈希，不存明文。
- JWT HS256，`SECRET_KEY` ≥32 字符。
- 访问令牌短、刷新令牌长；401 自动登出。
- 验证码 5 分钟有效，服务端只存 JWT 签名载荷。
- 注册默认关闭；开启后可配置部门。

## 8.2 授权模型

- RBAC：用户-角色-权限码。
- 功能资源树：菜单/按钮级资源，角色勾选。
- 数据权限：主体（用户/角色/`*`）+ 表/字段 + allow/deny + 脱敏。
- 资产授权：按资产 + 用户 + 有效期，过期自动失效。
- 前端隐藏不等于安全，后端依赖是最终防线。

## 8.3 SQL 安全

- 视图/探索/指标只读：`SELECT/UNION` + 表白名单 + 自动 LIMIT。
- ETL：只允许 `INSERT INTO ... SELECT`。
- 指标维度/过滤值白名单与正则。
- 数据源密码 Fernet 加密存储，界面不回显。

## 8.4 数据脱敏

- `full`、`partial`、`hash` 三种方式。
- 字段级策略。
- 下载/导出走导出权限检查。

## 8.5 审计与日志

- 关键写操作记录审计：操作者、动作、资源、前后值、IP、UA、trace。
- JSON 日志自动脱敏敏感键。
- `/readyz` 不暴露连接串。
- 错误响应带 trace_id，便于关联日志。

## 8.6 密钥与配置

- `.env` 不入库；`.gitignore` 已排除。
- `SECRET_KEY` 必须替换为随机 32+ 字符。
- 数据源密码使用 `SECRET_KEY` 派生 Fernet 密钥加密。
- MinIO/DS 密码仅用于本地演示，生产应使用密钥管理服务。

## 8.7 生产加固清单

- [ ] 替换 `SECRET_KEY`、数据库/Redis/MinIO/DS 密码。
- [ ] 关闭演示账号或修改默认密码。
- [ ] 限制 CORS 来源。
- [ ] 启用 HTTPS/TLS。
- [ ] 关闭 `CAPTCHA` 的 SVG 明文实现，接入真实验证码。
- [ ] 启动 Celery Worker 并限制并发。
- [ ] 配置日志采集与审计归档。
- [ ] 配置备份与恢复演练。
- [ ] 最小权限运行数据库账号。
- [ ] 限制 `/readyz`、`/healthz` 的访问范围。

---

# 第九部分 操作手册

## 9.1 环境要求

| 依赖 | 建议版本 | 用途 |
|---|---|---|
| Docker | 27+ | 基础设施 |
| Docker Compose | v2.32+ | 编排 |
| Python | 3.12 | 后端 |
| uv | 最新 | Python 依赖 |
| Node.js | 24+ | 前端 |
| pnpm | 11+ | 前端依赖 |
| Git Bash | — | Windows 下运行 make/脚本 |
| 内存 | lite 4GB+；full 12GB+ | full 含 Doris/DS |

## 9.2 一键演示

```bash
cp .env.example .env      # 首次
make demo
```

完成：

1. 启动 PostgreSQL/MySQL/Redis/MinIO/Doris。
2. 迁移、种子、生成数据、演示数据。
3. 启动后端 8001 与前端 5173。

访问 `http://127.0.0.1:5173`，使用 `admin / 123456`。

停止：

```bash
make demo-stop
```

重置演示数据：

```bash
make demo-reset
```

> 重置会清空 PostgreSQL 业务数据并重新生成；MySQL 源库与 Doris 表不会删除。重置后需重新登录。

## 9.3 分步启动（开发）

```bash
# 1. 基础设施
make up-infra-lite

# 2. 后端
cd backend
uv sync --extra dev
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --host 127.0.0.1 --port 8001

# 3. 前端（新终端）
cd frontend
pnpm install
pnpm dev
```

## 9.4 full 模式

```bash
make ds-driver       # 下载 MySQL JDBC 驱动
make up-full         # 基础设施 + Doris + DolphinScheduler
```

启用 DS 调度：

```bash
# .env
SCHEDULER_ADAPTER=ds
DS_API_URL=http://localhost:12345
DS_DATASOURCE_ID=1
```

> full 模式内存紧张时，Doris BE 与 DS Worker 可能互相挤占。建议按需启停或增大 Docker VM 内存。

## 9.5 初始化顺序

严格按以下顺序，避免外键/数据依赖问题：

```text
1. docker compose up（基础设施健康）
2. alembic upgrade head（建表）
3. python -m app.seed（权限/角色/用户/部门/分层）
4. scripts/generate_seed.py（MySQL 源数据）
5. python -m app.demo_seed（元数据/模型/指标/API/标准）
6. 启动后端
7. 启动前端
```

## 9.6 账号与登录

| 账号 | 密码 | 部门 |
|---|---|---|
| `admin` | `123456` | 总部 / 华东大区 |
| `ops` | `123456` | 华东大区 |
| `engineer` | `123456` | 华东大区 |
| `analyst` | `123456` | 总部 |
| `viewer` | `123456` | 总部 |

多部门账号登录会弹出部门选择；顶栏可切换。

## 9.7 日常运维命令

| 操作 | 命令 |
|---|---|
| 启动演示栈 | `make demo` |
| 停止应用进程 | `make demo-stop` |
| 重置演示数据 | `make demo-reset` |
| 启动 lite 基础设施 | `make up-infra-lite` |
| 启动 full | `make up-full` |
| 停止基础设施 | `make down` / `make down-full` |
| 后端测试 | `make test-backend` |
| 前端测试 | `make test-frontend` |
| 全部测试 | `make test` |
| Lint | `make lint` |
| 类型检查 | `make typecheck` |
| 性能冒烟 | `make bench` |
| 生成 API 客户端 | `make api-client` |
| 冒烟脚本 | `make smoke-m0` |
| E2E | `cd frontend && pnpm e2e` |
| 真实 M1 链路 | `make live-e2e-m1` |

## 9.8 配置项详解

| 分组 | 变量 | 说明 |
|---|---|---|
| 应用 | `APP_ENV` | dev/test/prod |
| | `APP_VERSION` | 版本号 |
| | `SECRET_KEY` | 必填，≥32 字符 |
| | `DATABASE_URL` | PostgreSQL DSN |
| | `TEST_DATABASE_URL` | 测试库 |
| | `REDIS_URL` | Redis DSN |
| | `CORS_ORIGINS` | JSON 数组 |
| 认证 | `JWT_ACCESS_TTL_MINUTES` | 默认 15 |
| | `JWT_REFRESH_TTL_DAYS` | 默认 7 |
| | `CAPTCHA_ENABLED` | 默认 true |
| | `REQUIRE_DEPARTMENT_SELECTION` | 默认 true |
| | `REGISTRATION_ENABLED` | 默认 false |
| | `SEED_PASSWORD` | 种子账号密码 |
| 调度 | `SCHEDULER_ADAPTER` | local/ds |
| | `REALTIME_POLLER_ENABLED` | 默认 true |
| | `REALTIME_INTERVAL_SECONDS` | 默认 5 |
| | `DS_*` | DS 连接与项目 |
| 存储 | `DORIS_*` | Doris 连接 |
| | `MYSQL_SOURCE_URL` | 源库 DSN |
| | `MINIO_*` | MinIO 连接 |
| | `OBJECT_STORE` | local/minio |
| | `OBJECT_STORE_ROOT` | 本地对象目录 |

## 9.9 端口与地址

| 服务 | 地址 |
|---|---|
| 前端 | `http://127.0.0.1:5173` |
| 后端 | `http://127.0.0.1:8001` |
| OpenAPI | `http://127.0.0.1:8001/docs` |
| 健康 | `http://127.0.0.1:8001/healthz` |
| 就绪 | `http://127.0.0.1:8001/readyz` |
| PostgreSQL | `127.0.0.1:55434` |
| MySQL | `127.0.0.1:13308`（演示） |
| Redis | `127.0.0.1:6379` |
| MinIO API | `http://127.0.0.1:9000` |
| MinIO 控制台 | `http://127.0.0.1:9001` |
| Doris FE | `127.0.0.1:9030`（MySQL 协议）/`8030`（HTTP） |
| Doris BE | `8040` / `9050` / `9060` |
| DS API | `http://127.0.0.1:12345` |

> MySQL 宿主端口由 `.env` 的 `MYSQL_PORT` 决定；`.env.example` 为 3306，演示环境常改为 13308 以避开本机 MySQL。以 `docker ps` 为准。

## 9.10 健康检查

```bash
curl http://127.0.0.1:8001/healthz
curl http://127.0.0.1:8001/readyz
curl http://127.0.0.1:8001/api/v1/system/health
```

`/readyz` 检查：

- `database`
- `redis`
- `doris`
- `minio`
- `scheduler`

任一失败返回 503 + `degraded`；lite 模式未启动 Doris 时属预期。

## 9.11 日志

| 日志 | 位置 |
|---|---|
| 后端 | `.demo/backend.log`（demo 启动） |
| 前端 | `.demo/frontend.log` |
| 容器 | `docker logs <container>` |

后端为 JSON 结构化日志，敏感键自动脱敏。请求可通过 `X-Request-ID` 关联。

## 9.12 备份与恢复

### PostgreSQL

```bash
docker exec datapivot-postgres-1 \
  pg_dump -U datapivot -d datapivot -Fc > backup/datapivot.dump

docker exec -i datapivot-postgres-1 \
  pg_restore -U datapivot -d datapivot --clean < backup/datapivot.dump
```

### MySQL

```bash
docker exec datapivot-mysql-1 \
  mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" --single-transaction datapivot_source \
  > backup/source.sql

docker exec -i datapivot-mysql-1 \
  mysql -uroot -p"$MYSQL_ROOT_PASSWORD" datapivot_source < backup/source.sql
```

### Doris

- 小规模：可用 MySQL 客户端导出表结构与样例数据；全量数据使用 Doris `EXPORT`。
- 生产：使用 Doris `BACKUP` 到对象存储。
- 演示：可用 `make demo` 重建 ODS/DWD/DWS/APP。

### MinIO

```bash
docker run --rm \
  -v datapivot-miniodata:/data \
  -v "$PWD/backup":/backup \
  alpine tar czf /backup/minio.tgz -C /data .
```

## 9.13 升级与回滚

```bash
git pull
cd backend && uv sync --extra dev && uv run alembic upgrade head
cd ../frontend && pnpm install && pnpm build
```

回滚：

```bash
git checkout <previous-commit>
cd backend && uv run alembic downgrade -1   # 仅在必要时
```

> 生产升级前先备份 PostgreSQL；Alembic downgrade 不保证数据可逆，需演练。

## 9.14 故障排查

| 现象 | 原因 | 处理 |
|---|---|---|
| 8001/5173 端口占用 | 旧进程未退出 | `make demo-stop`；或按端口杀进程 |
| `readyz` 返回 503 | Doris/MinIO 未启动 | lite 模式属预期；full 模式检查容器 |
| MinIO 镜像拉取失败 | Docker Hub 不可达 | `make minio-image` 使用中国镜像构建 |
| DS 任务报 “should be online” | 工作流未 release | 适配器已自动 release，检查 DS 状态 |
| DS Worker 拒绝任务 | 内存超过阈值 | 增大 Docker VM 内存或暂停 Doris |
| DS Worker 缺 JDBC 驱动 | 未挂载驱动 | `make ds-driver` |
| 登录提示选择部门 | 多部门账号 | 选择部门后重新登录 |
| 401 | token 过期 | 自动刷新/重新登录 |
| 403 | 缺少权限码 | 检查角色授权 |
| CORS 错误 | 来源不在 `CORS_ORIGINS` | 修改 `.env` 并重启后端 |
| 工作流保存 500 | 旧版本唯一约束问题 | 使用 `49b3a7f` 及之后版本 |
| 画布新增节点不可见 | 旧版本未 fitView | 升级到当前版本 |
| Alembic 多 head | 并行迁移 | `alembic heads` 后合并/升级 |
| 前端请求 404 | Vite 代理目标错误 | 确认 `vite.config.ts` 指向 8001 |
| 演示数据重复 | 多次 demo_seed | `make demo-reset` |

## 9.15 性能与容量

当前基准（`make bench`）：

| 接口 | 阈值 | 参考结果 |
|---|---|---|
| `/healthz` | <100ms | p95 约 2.8ms |
| `/api/v1/metrics` | <500ms | p95 约 35ms |
| `/api/v1/dashboards/project-ops` | <500ms | 依赖数据规模 |

建议：

- 演示数据 `scale=0.2`；压测可提高到 1.0。
- Doris 分区与分桶按月份/数据量调整。
- 指标查询依赖 APP/DWS 宽表，避免直接扫 ODS。
- 数据服务开启 `cache_ttl` 与限流。
- 前端生产构建使用 CDN/压缩。

---

# 第十部分 开发手册

## 10.1 本地开发

```bash
# 后端
cd backend
uv sync --extra dev
uv run alembic upgrade head
uv run pytest -q
uv run ruff check app tests
uv run mypy app
uv run uvicorn app.main:app --reload --port 8001

# 前端
cd frontend
pnpm install
pnpm dev
pnpm test --run
pnpm typecheck
pnpm lint
```

## 10.2 代码规范

**后端：**

- Python 3.12，Ruff（E/F/I/UP/B/SIM），行宽 100。
- Mypy：`disallow_untyped_defs = true`。
- 模块内分层：`router.py` → `service.py` → `models.py` / `schemas.py`。
- 错误统一抛 `ApiError`，不要在路由里返回裸 dict 错误。
- 事务在 Service 层提交；只读查询避免无谓 commit。

**前端：**

- TypeScript 严格模式，ESLint + Prettier。
- 页面放 `src/features/<domain>/`，通用组件放 `src/components/`。
- 服务端数据用 `useApi`，写操作后 `useRefreshAll()`。
- 权限控制同时考虑菜单、路由、按钮与后端。

## 10.3 新增后端模块

以 `foo` 为例：

1. 创建 `backend/app/modules/foo/{models,schemas,service,router}.py`。
2. 在 `models.py` 定义表，继承 `Base`，主键 UUID。
3. 在 `schemas.py` 定义 Create/Update/Read/List。
4. 在 `service.py` 实现业务与事务。
5. 在 `router.py` 定义路由与 `require_permission`。
6. `backend/app/main.py` 注册 router（`prefix="/api/v1"`）。
7. 生成迁移：

```bash
cd backend
uv run alembic revision --autogenerate -m "feat: add foo"
uv run alembic upgrade head
```

8. 在 `tests/unit/test_foo_api.py` 增加 API 测试。
9. 前端增加 `features/foo/FooPage.tsx`、路由、导航。

## 10.4 新增前端页面

1. 在 `src/features/<domain>/<Name>Page.tsx` 创建页面。
2. 在 `src/app/router.tsx` 注册路由。
3. 在 `src/app/navigation.tsx` 增加菜单与权限。
4. 使用 `PageHeader`、`Card`、`Table`、`QueryError` 保持一致。
5. 数据请求用 `useApi`；写操作后用 `useRefreshAll`。
6. 增加 Vitest 组件测试（必要时）与 Playwright E2E。

## 10.5 API 契约生成

```bash
make api-client
```

流程：

1. `APP_ENV=test` 生成 `openapi.json`。
2. `openapi-typescript` 生成 `frontend/src/api/generated.ts`。
3. 前端可使用生成类型约束接口。

> 需要测试库可连接（默认 `datapivot_test`）。

## 10.6 测试策略

| 层级 | 工具 | 覆盖 |
|---|---|---|
| 后端单元/集成 | pytest | Service、Router、DAG、SQL 护栏、适配器 |
| 前端组件 | Vitest + Testing Library | 页面渲染、导航权限 |
| 契约 | openapi-typescript | OpenAPI 类型 |
| E2E | Playwright | 登录、门户、大后台、画布 |
| 冒烟 | `scripts/smoke-m0.sh` | 健康、五角色登录、前端 |
| 真实链路 | `scripts/live_m1_e2e.py` | MySQL → Doris → 指标 |
| 调度 | `scripts/live_m4_ds.py` | DS 发布/触发/状态 |

## 10.7 提交与发布

- 提交信息建议：`feat(module): ...`、`fix(module): ...`、`docs: ...`、`test: ...`。
- 合并前必须通过：`make lint typecheck test`。
- 迁移必须随代码提交。
- 不提交 `.env`、密钥、`resources/` 白皮书、`test-results/`、`node_modules/`。

---

# 第十一部分 质量与验收

## 11.1 质量门禁

```bash
make lint typecheck test
```

等价于：

```bash
cd backend && uv run ruff check app tests
cd frontend && pnpm lint
cd backend && uv run mypy app
cd frontend && pnpm typecheck
cd backend && uv run pytest -q
cd frontend && pnpm test --run
```

## 11.2 当前基线

截至本版本（2026-12-03）：

| 项目 | 结果 |
|---|---|
| 后端测试 | 121 passed |
| 后端 Ruff | 通过 |
| 后端 Mypy | 通过（173 files） |
| 前端测试 | 14 passed |
| 前端 Typecheck | 通过 |
| 前端 Build | 通过（chunk 体积警告） |
| 画布 E2E | 1 passed |
| 13 章页面 E2E | 通过 |
| 真实 M1 链路 | 通过 |
| DS 真实调度 | 通过（full 模式） |

> 数字会随代码演进变化；以实际命令输出为准。

## 11.3 验收矩阵

| 验收项 | 证据 |
|---|---|
| 冷启动 | `make up-infra-lite` + seed |
| 采集 | MySQL/CSV → ODS |
| 建模 | DWD/DWS/APP、ETL、调度、血缘 |
| 治理 | 质量规则、标准、元模型 |
| 资产 | 发布、申请、审核、授权、过期 |
| 服务 | API 发布、订阅、Key、限流、缓存、日志 |
| 看板 | 合同/产值/收入/回款 |
| 画布 | 新增、拖动、连线、配置、保存、删除、持久化 |
| 权限 | 五角色菜单与接口 |
| 审计 | 查询与导出 |

详细清单见 `docs/acceptance/whitepaper-acceptance.md` 与 `docs/whitepaper-traceability.md`。

## 11.4 已知边界

- API“资产模式”执行仍回退 SQL 模板。
- 专项任务快速建表/字段映射复用模型与导入能力，前端覆盖核心闭环。
- 推送工单与推送任务强关联仅做状态展示。
- 模型审批、执行对比未实现。
- 实时任务为线程轮询，非 CDC。
- Celery 任务未默认接入 API 路由。
- 演示验证码为 SVG 明文，生产需替换。

---

# 第十二部分 演进路线

| 方向 | 内容 |
|---|---|
| 执行异步化 | API 路由接入 Celery，增加 Worker/Beat 编排 |
| 实时化 | 引入 CDC/Flink，替换线程轮询 |
| 多租户 | 租户隔离、行级安全、资源配额 |
| 安全加固 | SSO/OIDC、真实验证码、密钥管理、TLS |
| 可观测性 | OpenTelemetry、指标监控、告警 |
| 调度增强 | DS 多项目/多数据源、任务依赖、补数 |
| 数据服务 | 资产模式动态取数、OpenAPI 网关、OAuth |
| 前端 | 路由级代码分割、虚拟滚动、主题切换 |
| 测试 | 覆盖率门禁、契约测试、性能回归 |

---

# 附录 A：Makefile 命令

| 命令 | 说明 |
|---|---|
| `make bootstrap` | 安装后端/前端依赖 |
| `make lint` | Ruff + ESLint |
| `make typecheck` | Mypy + tsc |
| `make test-backend` | pytest |
| `make test-frontend` | 生成 API 客户端 + Vitest |
| `make test` | 后端 + 前端 |
| `make minio-image` | 构建本地 MinIO 镜像 |
| `make up-infra-lite` | 启动 PostgreSQL/MySQL/Redis/MinIO |
| `make up-infra-full` | 追加 Doris/DS |
| `make up-full` | full 基础设施 |
| `make down` / `down-full` | 停止 |
| `make api-client` | 生成 TypeScript 客户端 |
| `make smoke-m0` | 冒烟 |
| `make e2e-m0` | Playwright M0 |
| `make bench` | 性能冒烟 |
| `make live-e2e-m1` | 真实 M1 链路 |
| `make ds-driver` | 下载 DS MySQL 驱动 |
| `make ci` | lint + typecheck + test |
| `make demo` | 一键演示 |
| `make demo-stop` | 停止演示进程 |
| `make demo-reset` | 重置演示数据 |

---

# 附录 B：API 路由总表

| 分组 | 代表路由 |
|---|---|
| 认证 | `GET /auth/captcha`、`POST /auth/login`、`POST /auth/refresh`、`GET /auth/me`、`POST /auth/switch-department` |
| 用户/角色 | `GET/POST /users`、`PUT /users/{id}`、`POST /users/{id}/reset-password`、`/roles`、`/permissions` |
| 组织 | `GET/POST /departments`、`POST /departments/{id}/move`、`/function-resources`、`/role-resources` |
| 审批 | `GET/POST /approvals`、`POST /approvals/{id}/approve`、`POST /approvals/{id}/reject`、`POST /approvals/{id}/cancel` |
| 工作台 | `GET/POST/DELETE /workbench/favorites`、`GET /workbench/search`、`GET /workbench/todos` |
| 资产 | `GET/POST /assets`、`/asset-directories`、`/asset-permission-requests`、`/asset-grants` |
| 管理中心 | `GET/POST/DELETE /management`、`/management/config` |
| 元模型 | `GET/POST/PUT/DELETE /metamodel-packages`、`/metamodels`、`/metamodels/{id}/relations` |
| 标准 | `GET/POST/PUT/DELETE /standard-norms`、`/data-elements`、`/code-tables`、`/word-roots` |
| 设计 | `GET/POST/DELETE /theme-domain-layers`、`/theme-domains`、`/table-layers`、`/design-models`、`/data-tables` |
| 开发 | `GET/POST/DELETE /resource-folders`、`/resource-files`、`/udfs`、`POST /explore`、`/realtime-tasks` |
| 工作流 | `GET/POST/PUT/DELETE /workflows`、`POST /workflows/{id}/validate`、`POST /workflows/{id}/run`、`POST /workflows/{id}/status`、`GET /workflows/{id}/runs` |
| 数据源/目录 | `GET/POST/PUT/DELETE /datasources`、`POST /datasources/{id}/test`、`POST /catalog/sync`、`GET /catalog/tables`、`/catalog/lineage/{table}`、`/catalog/impact/{table}` |
| 采集 | `GET/POST/DELETE /business-domains`、`/tasks`、`POST /tasks/{id}/run`、`GET /runs`、`POST /files`、`/file-imports` |
| 数仓 | `GET/POST /warehouse/models`、`POST /warehouse/sql/preview`、`/warehouse/etl-tasks`、`/scheduler/workflows`、`/scheduler/runs` |
| 质量 | `GET/POST/PUT/DELETE /quality/rules`、`POST /quality/rules/{id}/run`、`/quality/results` |
| 指标 | `GET/POST/PUT/DELETE /metrics`、`POST /metrics/{code}/query`、`/metrics/{code}/certify`、`/metrics/{code}/versions`、`/dimensions` |
| 数据策略 | `GET/POST/PUT/DELETE /policies` |
| 看板 | `GET /dashboards/project-ops` |
| 数据服务 | `/data-apis`、`POST /data-apis/{code}/invoke`、`/data-apis/keys`、`/data-apis/{code}/logs`、`/service-catalog`、`/applications`、`/subscriptions`、`/push-*` |
| 系统 | `GET/PUT /system/settings`、`GET /system/environment`、`GET /system/health` |
| 审计 | `GET /audit-logs`、`GET /audit-logs/export.csv` |
| 健康 | `GET /healthz`、`GET /readyz` |

---

# 附录 C：数据表速查

| 域 | 表 |
|---|---|
| 用户权限 | `users`、`roles`、`permissions`、`departments`、`user_roles`、`role_permissions`、`function_resources` |
| 审计 | `audit_logs` |
| 审批 | `approval_tickets`、`approval_actions` |
| 数据源 | `datasources`、`data_lakes`、`business_domains` |
| 采集 | `ingestion_tasks`、`ingestion_runs`、`file_assets`、`file_import_tasks`、`file_import_records` |
| 目录 | `catalog_tables`、`catalog_columns`、`catalog_lineage` |
| 工作流 | `workflows`、`workflow_nodes`、`workflow_edges`、`workflow_runs`、`workflow_node_runs` |
| 元模型 | `metamodel_packages`、`metamodels`、`metamodel_relations` |
| 设计 | `theme_domain_layers`、`theme_domains`、`table_layers`、`design_models`、`design_model_columns`、`data_tables` |
| 标准 | `standard_norms`、`data_element_categories`、`data_elements`、`code_tables`、`code_items`、`word_roots` |
| 质量 | `quality_rules`、`quality_results`、`quality_tasks`、`quality_issues`、`quality_whitelists` |
| 开发 | `resource_folders`、`resource_files`、`udfs`、`explorations` |
| 资产 | `asset_directories`、`assets`、`asset_permission_requests`、`asset_grants` |
| 服务 | `data_apis`、`api_keys`、`api_call_logs`、`applications`、`subscriptions`、`push_*` |
| 指标 | `metrics`、`metric_versions`、`dimensions`、`metric_dimensions` |
| 策略/系统 | `data_policies`、`system_settings` |

---

# 附录 D：文档索引

| 文档 | 内容 |
|---|---|
| `README.md` | 项目简介、快速开始 |
| `docs/requirements.md` | 需求、角色、功能、验收标准 |
| `docs/architecture.md` | 架构原则、模块、部署 |
| `docs/data-model.md` | MySQL/Doris/PostgreSQL 模型、指标口径 |
| `docs/ui-pages.md` | 页面规格、路由、交互 |
| `docs/whitepaper-traceability.md` | 白皮书 → 需求 → 页面 → 表 → 任务 |
| `docs/acceptance/whitepaper-acceptance.md` | 13 章验收清单 |
| `docs/runbooks/m0-verification.md` | M0 冷启动与冒烟 |
| `docs/runbooks/m1-verification.md` | M1 数据链路 |
| `docs/runbooks/m4-verification.md` | DolphinScheduler 验证 |
| `docs/adr/0001-infrastructure-versions.md` | 基础设施版本决策 |
| `docs/superpowers/plans/` | M0/M1 计划与路线图 |

---

# 附录 E：故障速查卡

```text
1. 先看进程与端口
   netstat -ano | findstr :8001
   netstat -ano | findstr :5173
   docker ps

2. 再看健康
   curl http://127.0.0.1:8001/healthz
   curl http://127.0.0.1:8001/readyz

3. 再看日志
   .demo/backend.log
   .demo/frontend.log
   docker logs datapivot-postgres-1
   docker logs datapivot-doris-be-1
   docker logs datapivot-dolphinscheduler-worker-1

4. 数据问题
   cd backend && uv run alembic current
   make demo-reset

5. 依赖问题
   cd backend && uv sync --extra dev
   cd frontend && pnpm install

6. 全量回归
   make lint typecheck test
   cd frontend && pnpm e2e
```

---

## 结语

DataPivot 的价值不在于“功能列表有多长”，而在于它把数据中台的**完整闭环**压缩进一个可以在笔记本上启动的工程：

- 有真实的数据源与数仓分层；
- 有可操作的采集、建模、治理、服务链路；
- 有可验证的权限、审计与质量机制；
- 有可复现的本地环境与测试基线；
- 有清晰的模块边界，便于继续演进。

本讲解书对应提交 `49b3a7f`。后续若架构、端口、模块或验收基线发生变化，请同步更新本文档与相关 ADR。

---

_文档结束_
