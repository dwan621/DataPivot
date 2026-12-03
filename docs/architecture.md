# DataPivot 架构设计（v2 · 白皮书对齐）

- 文档状态：评审中
- 版本：v2
- 日期：2026-12-02
- 关联文档：`docs/requirements.md`、`docs/data-model.md`、`docs/ui-pages.md`、`docs/whitepaper-traceability.md`

---

## 1. 架构原则

1. **模块化单体**：一个 FastAPI 应用按领域分模块，Celery Worker 承担异步执行；模块通过服务接口协作。
2. **本地优先**：所有依赖可 Docker Compose 一键启动；不新增 Kafka/Flink/Debezium。
3. **契约先行**：FastAPI OpenAPI 是前后端唯一契约；新增接口同步生成 TypeScript 客户端。
4. **执行可追溯**：所有任务、审批、授权、调用都有运行记录和审计。
5. **默认安全**：SQL 只读、表白名单、审批、脱敏、密钥加密。
6. **可测试**：外部系统（CDC、推送）均有可替换适配器；测试不依赖网络。
7. **渐进演进**：保留现有模块与接口，新增能力以 additive migration 和独立模块接入；不做大爆炸重写。
8. **单一入口**：一个前端 SPA，通过统一入口页区分“数据治理实施平台”和“统一大后台”。

---

## 2. 总体架构

```mermaid
flowchart TB
    subgraph Client["浏览器"]
        PORTAL["统一入口页"]
        GOV["数据治理实施平台<br/>React + AntD + ECharts + React Flow + CodeMirror"]
        ADMIN["统一大后台<br/>React + AntD"]
    end

    subgraph App["DataPivot 应用（模块化单体）"]
        API["FastAPI /api/v1"]
        CORE["核心服务<br/>auth / org / rbac / approval / audit"]
        DOMAIN["领域模块<br/>catalog / metamodel / design / standards<br/>ingestion / quality / development / workflow<br/>asset / service_gateway / management<br/>metrics / dashboard"]
        WF["Workflow Engine<br/>DAG 定义 / 执行 / 日志"]
        RT["Realtime Poller<br/>微批增量轮询"]
    end

    subgraph Worker["异步执行"]
        CELERY["Celery Worker / Beat"]
    end

    subgraph Data["数据与基础设施"]
        PG[("PostgreSQL<br/>元数据/组织/审批/审计")]
        DORIS[("Apache Doris<br/>ODS/DWD/DWS/DWM/APP")]
        MYSQL[("MySQL 8<br/>源业务库")]
        PGSRC[("PostgreSQL 源 schema<br/>异构源演示")]
        MINIO[("MinIO<br/>文件/脚本/导出")]
        REDIS[("Redis<br/>缓存/队列/限流")]
        DS["DolphinScheduler（可选）"]
    end

    PORTAL --> GOV
    PORTAL --> ADMIN
    GOV --> API
    ADMIN --> API
    API --> CORE
    API --> DOMAIN
    DOMAIN --> WF
    WF --> CELERY
    RT --> DORIS
    RT --> MYSQL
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

### 2.1 请求路径

- **同步读**：浏览器 → FastAPI → 领域服务 → PostgreSQL/Doris → JSON。
- **同步写**：浏览器 → FastAPI → 领域服务 → PostgreSQL；关键操作写审计。
- **异步执行**：浏览器 → FastAPI → 创建 `workflow_run` → Celery/DAG 执行器 → 节点执行 → 状态与日志回写。
- **实时同步**：后台 poller 按周期读取启用中的实时任务 → 增量拉取 → 写 Doris → 更新计数与实例。
- **文件接入**：浏览器 → FastAPI → MinIO → 预览/映射 → Doris ODS。

---

## 3. 模块划分

### 3.1 后端目录结构（目标态）

```text
backend/
  alembic/
  app/
    audit/                  # 审计与 trace
    integrations/
      doris.py              # Doris 客户端（执行/Stream Load）
      mysql_source.py       # MySQL 源采集
      postgres_source.py    # PostgreSQL 源采集
      minio.py              # 对象存储
      sql_guard.py          # sqlglot 只读护栏
      scheduler/            # Local / DolphinScheduler 适配器
      realtime_poller.py    # 微批轮询模拟 CDC
      push_simulator.py     # 外部推送模拟适配器
    models/                 # 用户/角色/权限/部门/审计
    modules/
      auth/                 # 登录、刷新、当前用户、验证码、注册
      users/                # 用户管理
      org/                  # 部门树、用户-部门、功能资源
      rbac/                 # 角色、功能权限
      approval/             # 通用审批/工单
      workbench/            # 待办、收藏、全局搜索
      catalog/              # 表/字段资产、血缘、数据源
      metamodel/            # 元模型包、元模型、关系
      design/               # 主题域、表分层、逻辑/物理模型、数据表
      standards/            # 标准规范、数据元、码表、词根
      ingestion/            # 离线/实时同步、文件导入
      quality/              # 规则库、规则模板、表规则、质量任务、问题/专项任务
      development/          # 离线开发、实时开发、资源库、数据探索
      workflow/             # 工作流定义、DAG 执行、运行实例
      asset/                # 资产目录、资产发布、权限申请/授权
      service_gateway/      # 接口目录、API、应用、订阅、推送、日志
      management/           # 数据源管理、数据湖、全局配置
      metrics/              # 指标与语义层（扩展）
      dashboard/            # 经营看板（扩展）
      policy/               # 数据权限策略（扩展）
      admin/                # 健康检查
    security/               # 密码、JWT、RBAC、密钥加密
    workers/                # Celery：工作流执行、质量、推送、轮询
    config.py  db.py  main.py  seed.py
  tests/
    unit/
    integration/
```

### 3.2 模块职责与边界

| 模块 | 职责 | 不负责 |
|---|---|---|
| auth | 登录、刷新、验证码、注册开关 | 用户 CRUD |
| org | 部门树、用户-部门、功能资源 | 角色权限判定 |
| rbac | 角色、功能权限并集 | 业务数据隔离 |
| approval | 通用审批票据、状态机、审批记录 | 各业务对象本身的 CRUD |
| workbench | 待办聚合、收藏、全局搜索 | 领域数据维护 |
| catalog | 表/字段资产、血缘、数据源元数据 | 执行采集/ETL |
| metamodel | 元模型包、模型定义、关系 | 表/字段资产维护 |
| design | 主题域、表分层、逻辑/物理模型、数据表 | 任务调度 |
| standards | 标准规范、数据元、码表、词根 | 模型落库 |
| ingestion | 同步任务、文件导入、水位、运行记录 | 数仓建模、质量 |
| quality | 规则库、规则模板、表规则、质量任务、问题/专项任务 | 采集执行 |
| development | 离线/实时开发任务、资源库、数据探索 | 指标口径 |
| workflow | 工作流定义、DAG 校验与执行、节点运行、日志 | 具体节点业务逻辑 |
| asset | 资产目录、资产发布、权限申请与授权 | 数据服务订阅 |
| service_gateway | API 生命周期、应用、订阅、推送、调用日志 | 指标定义 |
| management | 数据源、数据湖、全局配置 | 业务任务执行 |
| metrics | 指标、维度、语义层、指标查询（扩展） | 看板布局 |
| dashboard | 看板配置、指标快照、筛选（扩展） | 指标计算 |
| audit | 审计记录、查询、导出 | 业务状态 |

**依赖方向**：`auth/org/rbac → 领域模块 → 集成适配器`；领域模块之间通过服务接口协作，不共享内部实现。`workflow` 通过节点执行器注册表调用各领域能力，不反向依赖具体模块。

---

## 4. 共享服务设计

### 4.1 组织与权限

```text
User ──< UserDepartment >── Department (parent_id 自关联树)
Role ──< RoleFunctionResource >── FunctionResource (parent_id 自关联树)
Role ──< RolePermission >── Permission（保留现有权限码）
```

- 登录时校验账号密码 + 验证码；查询用户部门；多部门返回选择列表。
- JWT 载荷包含 `user_id`、`active_department_id`、`roles`、`permissions`。
- 顶栏切换部门时刷新 token 或写入服务端会话；所有业务查询使用当前部门过滤。
- 功能资源树驱动前端菜单和按钮权限；`super_admin` 拥有全部资源。
- 多角色权限取并集；数据权限策略优先级：显式拒绝 > 显式允许 > 资产授权 > 默认。

### 4.2 通用审批

```text
approval_tickets
  id, ticket_type, business_id, title, status, applicant_id, department_id, payload, created_at, updated_at
approval_actions
  id, ticket_id, action, actor_id, note, created_at
```

- `ticket_type`：`api_review`、`asset_permission`、`push_work_order`、`quality_whitelist`。
- 状态机：`pending → approved | rejected | cancelled`。
- 业务模块负责创建票据和处理审批结果；审批服务只维护状态、权限与历史。
- 工作台待办通过 `ticket_type + department_id + status` 聚合。
- 模型审批不接入（白皮书“待开发”）。

### 4.3 工作台聚合

- **待办**：按当前用户部门查询待审批票据、待处理质检问题、失败工作流、待配置推送工单。
- **收藏**：`favorites(user_id, resource_type, resource_id)`；资源类型：`table`、`metric`、`api`、`asset`。
- **全局搜索**：统一搜索服务，按类型并行查询：
  - 表/字段：`table_assets`、`column_assets`（ILIKE + 热度排序）
  - 指标：`metrics`
  - API：`data_apis`
  - 资产：`data_assets`
  - 质量规则：`quality_rules`
  - 返回统一 `SearchResult {type, id, title, subtitle, route}`。

### 4.4 审计

- 复用现有 `audit_logs`；新增操作通过 `audit.record()` 写入。
- 关键审计事件：登录、用户/角色/部门变更、审批、授权、同步/开发/质量/推送执行、API 发布/下线/调用、资产发布/下载。
- 日志脱敏：密码、密钥、Token 不入库。

---

## 5. 工作流与执行引擎

### 5.1 数据模型

| 表 | 说明 |
|---|---|
| `workflows` | 工作流定义：名称、编码、类型、业务板块、全局变量、调度、状态、部门、负责人 |
| `workflow_nodes` | 节点：`node_key`、`node_type`、名称、配置 JSONB、画布位置 |
| `workflow_edges` | 边：`source_node_key → target_node_key` |
| `workflow_runs` | 运行实例：触发方式、参数、状态、开始/结束、触发人 |
| `workflow_node_runs` | 节点实例：状态、读写行数、开始/结束、日志、错误 |
| `workflow_schedules` | 周期配置：cron、启用、生效区间 |

### 5.2 节点类型

| 节点 | 执行器 | 说明 |
|---|---|---|
| `data_sync` | `SyncNodeExecutor` | 源表 → 目标表；全量/增量；字段映射；清洗 |
| `sql_script` | `SqlNodeExecutor` | Doris SQL；支持全局变量、脚本引用、UDF 选择 |
| `quality_task` | `QualityNodeExecutor` | 调用质量任务执行器，作为子节点 |
| `data_push` | `PushNodeExecutor` | 调用模拟推送适配器，写入投递记录 |

### 5.3 执行语义

1. 保存时校验：至少一个节点、无环、边引用存在、节点配置必填项完整。
2. 运行时创建 `workflow_run`，按拓扑排序执行；无依赖节点可并行，有依赖节点等待上游成功。
3. 每个节点创建 `workflow_node_run`；日志分段写入；失败记录错误并停止下游。
4. 支持重试（节点级次数/间隔）、停止（运行中标记取消）、重跑（新建 run）。
5. 立即执行支持参数；周期执行由 Celery beat 按 cron 触发；补数按日期范围生成多次 run。
6. 启用/禁用状态：`enabled`、`disabling`、`disabled`、`enabling`；禁用后调度不再触发。
7. 全局变量在节点配置中以 `${var}` 解析；运行时覆盖同名变量。
8. 质量任务节点复用质量任务执行器，产出质量结果并回写。

### 5.4 实时同步

- 实时同步任务是一种特殊工作流：单个 `data_sync` 节点，`mode=realtime`。
- `realtime_poller` 周期性扫描启用中的实时任务：
  1. 读取水位（时间戳/自增 ID）。
  2. 批量拉取增量数据。
  3. 写入 Doris。
  4. 更新水位、读取/写入计数、最近运行时间。
  5. 检查任务状态；收到停止指令后退出循环。
- 计数与状态写入 `workflow_runs` / `workflow_node_runs`，前端轮询展示。
- 不保证 exactly-once；演示场景按主键幂等写入。

### 5.5 调度适配器

- `LocalSchedulerAdapter`：默认；Celery beat + 数据库状态。
- `DolphinSchedulerAdapter`：保留；通过 DS REST API 发布/触发/查询/补数；不作为验收路径。
- 所有任务统一经 `workflow` 模块，不直接调用 DS。

---

## 6. 关键业务流

### 6.1 离线同步

```text
数据集成 → 新建离线同步任务
  → 画布：选择数据源/源表 → 数据同步节点 → 目标 ODS 表
  → 配置字段映射、清洗、增量水位
  → 保存工作流
  → 立即执行 / 周期执行
  → workflow_run → SyncNodeExecutor → MySQL 读取 → Doris Stream Load
  → workflow_node_run 记录读写行数与日志
```

### 6.2 模型设计到建表

```text
规范设计 → 逻辑模型
  → 属性（自定义或引用数据元）→ 关系 → 保存版本
  → 实例化为物理模型（DDL 预览/编辑）
  → 物理模型（表单/DDL/模型建模）→ 索引 → 关系
  → 执行生成实体表
  → Doris DDL → 注册 table_assets（type=table）
  → 数据表列表/详情/血缘
```

### 6.3 质量任务与问题整改

```text
数据质量 → 规则库/模板 → 数据表规则配置（字段/表/跨表）
  → 质量任务（一表一任务）→ 立即/周期/补数
  → QualityNodeExecutor 执行规则 SQL
  → quality_task_runs / quality_task_rule_results
  → 失败错误数据（可归档为错误明细表）
  → 质检问题：关联质量任务 + 主键 + 导入上报数据
  → 比对 → 已整改/未整改 → 白名单申请/审批 → 归档
```

### 6.4 数据服务生命周期

```text
接口管理 → 新建（资产模式 / 脚本模式）
  → 配置请求 path、返回形式、字段、分页、变量
  → 测试 → 保存
  → 提交审核 → approval_ticket(api_review) → 通过/不通过
  → 发布到接口集市 / 下线 / 恢复
  → 应用申请订阅 → approval_ticket
  → 审批通过 → subscription + API Key
  → 调用（X-API-Key）→ 鉴权/限流/缓存/日志
  → 调用审计按应用聚合；中止调用 = 撤销订阅
```

### 6.5 推送服务

```text
推送服务 → 我的申请：选择数据链接 + 表 + 目标应用 + 期限
  → 工单审核（通过/不通过）
  → 工单配置：创建推送任务（来源/去向/字段解析/引擎配置）
  → 推送任务：启用 / 立即执行 / 周期执行
  → PushNodeExecutor → push_simulator 写入投递记录
  → 完结工单 / 重启工单
  → 我的服务查看执行情况
```

### 6.6 数据资产授权

```text
表/指标/API 详情 → 发布为资产 → 选择目录
  → 资产列表 → 申请权限（查询/下载 + 有效期）
  → approval_ticket(asset_permission)
  → 审核通过 → asset_grants（active，带有效期）
  → 查询/下载时校验授权与数据策略
  → 到期自动 expired；可撤销
```

---

## 7. 数据存储

| 存储 | 内容 | 说明 |
|---|---|---|
| PostgreSQL | 组织/用户/角色/权限/审批/元数据/模型/标准/质量/资产/服务/审计 | 主元数据库 |
| Apache Doris | ODS/DWD/DWS/DWM/APP、质量错误明细、归档表 | 分析仓库 |
| MySQL 8 | 通信工程源业务库 | 主演示源 |
| PostgreSQL 源 schema | 小型异构源表 | 演示 PostgreSQL 数据源 |
| Redis | 缓存、Celery broker、限流计数 | 不存业务主数据 |
| MinIO | 上传文件、脚本资源、导出文件 | 私有桶 |
| DolphinScheduler | 可选执行面 | 不纳入验收 |

### 7.1 分层命名

```text
MySQL / PostgreSQL 源 / 文件
        │ 采集
        ▼
Doris ODS   ods_*        贴源
        ▼
Doris DWD   dim_* / fact_*  明细与公共维度
        ▼
Doris DWS   dws_*        汇总
        ▼
Doris DWM   dwm_*        标签/宽表
        ▼
Doris APP   app_*        应用结果、指标、看板
```

- 现有 `ads_*` 迁移为 `app_*`；种子、指标 SQL、看板查询同步更新。
- 表分层配置支持自定义，但默认五层固定。

---

## 8. 前端架构

### 8.1 技术栈

- React 19 + TypeScript + Vite
- Ant Design 5 + `@ant-design/icons`
- React Router 7
- TanStack Query + Zustand
- ECharts + `echarts-for-react`
- React Flow (`@xyflow/react`) 做工作流画布与血缘
- CodeMirror 6 (`@codemirror/lang-sql`) 做 SQL 编辑器
- `openapi-typescript` + `openapi-fetch` 生成/调用 API 客户端
- Vitest + Testing Library + Playwright

### 8.2 应用结构

```text
frontend/src/
  app/
    router.tsx            # 登录、入口、双布局、业务路由
    navigation.tsx        # 治理平台菜单（由功能资源过滤）
    adminNavigation.tsx   # 统一大后台菜单
    layout/
      PortalPage.tsx      # 统一入口页
      GovLayout.tsx       # 数据治理实施平台布局
      AdminLayout.tsx     # 统一大后台布局
      AppLayout.tsx       # 兼容现有布局
  features/
    auth/
    workbench/
    integration/
    metadata/
      metamodel/
      maintenance/
    design/
      theme-layers/
      themes/
      table-layers/
      models/
      tables/
    standards/
    quality/
      rule-library/
      templates/
      table-rules/
      tasks/
      issues/
      special-tasks/
    development/
      offline/
      realtime/
      resources/
      explore/
    asset/
    services/
    management/
    admin/
    metrics/              # 扩展
    dashboard/            # 扩展
  components/
    WorkflowCanvas.tsx    # 通用画布
    WorkflowNodeConfig.tsx
    SqlEditor.tsx
    DataTable.tsx
    StatusTag.tsx
    PageHeader.tsx
    PermissionGate.tsx
    LineageGraph.tsx
    AssetPicker.tsx
    ApprovalTimeline.tsx
  api/
  stores/
  styles/
```

### 8.3 路由与权限

- 未登录 → `/login`。
- 登录后 → `/portal` 选择产品。
- 治理平台路由前缀：`/workbench`、`/integration/*`、`/metadata/*`、`/design/*`、`/standards/*`、`/quality/*`、`/development/*`、`/assets/*`、`/services/*`、`/management/*`。
- 统一大后台路由前缀：`/admin/*`。
- 菜单由功能资源树 + 当前用户权限动态生成；按钮使用 `PermissionGate`。
- 无权限访问 → 403 页面；路由级和按钮级双层控制。

---

## 9. API 约定

- 基础路径：`/api/v1`。
- 认证：`Authorization: Bearer <JWT>`；数据服务调用使用 `X-API-Key`。
- 错误：RFC 7807 `application/problem+json`，包含 `code`、`message`、`details`、`trace_id`。
- 分页：`page`、`page_size`（上限 200），返回 `items`、`total`。
- 时间：ISO 8601（UTC 存储，前端本地化展示）。
- ID：UUID。
- 幂等：写操作支持 `Idempotency-Key`（关键接口）。
- OpenAPI：`/api/v1/openapi.json`，前端生成客户端。

---

## 10. 迁移与兼容策略

1. **增量迁移**：所有新表通过 Alembic 新增；不删除现有表。
2. **分层迁移**：`layer` 值 `ads` → `app`；种子与指标 SQL 同步更新；保留 `ads` 读取兼容一个版本。
3. **工作流迁移**：新增 `workflows/workflow_runs/workflow_node_runs`；现有 `scheduler_*` 保留为兼容层，后续逐步切换。
4. **页面迁移**：新路由上线后，旧 `/dev/warehouse`、`/dev/scheduling` 重定向到新模块；旧 API 保留。
5. **数据重置**：演示环境允许 `make demo-reset` 重建种子；不要求保留旧演示数据。
6. **API 兼容**：现有接口不保证长期兼容，但迁移期保留；新增接口统一放在新模块前缀下。

---

## 11. 测试策略

| 层级 | 内容 | 工具 |
|---|---|---|
| 单元 | SQL 护栏、规则模板、DAG 校验、审批状态机、字段映射、词根翻译 | pytest |
| API 集成 | 组织/审批/同步/模型/标准/质量/资产/服务核心接口 | pytest + httpx |
| 前端 | 工作台、画布、规则配置、资产申请、API 测试 | Vitest + Testing Library |
| E2E | 登录→入口→同步→建表→质量→资产→服务调用 | Playwright |
| 契约 | OpenAPI 生成 TS 客户端并类型检查 | openapi-typescript + tsc |

- 外部依赖：推送模拟器、实时轮询、DS 适配器均可 mock。
- Doris 集成测试标记 `@pytest.mark.doris`，本地按需执行。
- 每个章节至少一个 API 集成测试文件和一个手工验收清单。

---

## 12. 关键技术决策（ADR 摘要）

| 编号 | 决策 | 理由 |
|---|---|---|
| ADR-001 | Python FastAPI + React 前端 | 现有技术栈，数据生态成熟 |
| ADR-002 | 模块化单体 + Celery Worker | 本地可运维、边界清晰、可演进 |
| ADR-003 | PostgreSQL + Apache Doris | 事务元数据 + 列存分析 |
| ADR-004 | 通用工作流引擎 + 节点执行器 | 同步/开发/质量/推送复用，避免四套执行器 |
| ADR-005 | 通用审批服务 | API、资产、推送、白名单复用状态机 |
| ADR-006 | 实时微批轮询 | 不引入 Kafka/Flink，仍能演示真实数据变化 |
| ADR-007 | 单 SPA + 统一入口页 | 贴合白皮书双产品结构，成本低于双前端 |
| ADR-008 | 保留指标/看板为扩展 | 不丢失已有能力，不干扰白皮书验收 |
| ADR-009 | 本地调度唯一验收，DS 可选 | 降低环境复杂度 |
| ADR-010 | 显式资产发布 | 白皮书语义，避免全量自动登记造成噪音 |

---

## 13. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| 白皮书范围大、页面多 | 交付周期长 | 分阶段 F1/F2/M3–M13；每阶段可演示 |
| 工作流引擎复杂度 | 执行不稳定 | 先支持 4 类节点；拓扑执行 + 节点日志；单元测试覆盖 DAG 校验 |
| 实时轮询演示效果 | 计数/延迟不真实 | 秒级轮询 + 明确“模拟 CDC”标识；计数真实递增 |
| 数据模型重复（表资产/数据表） | 概念混乱 | 统一复用 `table_assets`，扩展 `table_type/physical_model_id` |
| 部门隔离遗漏 | 数据越权 | 统一查询基类注入部门过滤；集成测试覆盖 |
| 旧接口与新模块冲突 | 回归风险 | 增量迁移；旧路由重定向；保留兼容层 |
| 白皮书截图缺失 | UI 细节不一致 | 以正文和操作路径为准；截图仅作参考 |
| 演示数据与标准/质量脱节 | 演示不连贯 | 种子中预置标准、元模型、质量规则、资产与服务样例 |

---

## 14. 待评审项

1. 工作流节点是否需要在首版支持“分支/条件”节点；当前只做线性 DAG。
2. 实时轮询的默认间隔与批量大小（建议 5–10 秒、500–1000 行）。
3. `table_assets` 是否扩展到承载视图，还是单独建 `data_tables` 表。
4. 统一大后台是否复用现有 `/system/*` 路由，还是新开 `/admin/*` 并重定向。
