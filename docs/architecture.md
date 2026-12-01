# DataPivot 架构设计（v1）

- 文档状态：待评审
- 日期：2026-11-30
- 关联文档：`docs/requirements.md`、`docs/data-model.md`、`docs/ui-pages.md`

---

## 1. 架构原则

1. **模块化单体**：按领域拆分模块，模块通过服务接口协作；外部依赖（Doris/调度器/对象存储）均以适配器隔离。
2. **模块化单体**：一个 FastAPI 应用按领域分模块，Celery Worker 承担异步任务；边界清晰，后续可按模块拆分。
3. **本地优先**：所有依赖可 Docker Compose 一键启动；lite 快速开发，full 验证真实调度。
4. **契约先行**：FastAPI OpenAPI 是前后端唯一契约；工具 Schema 用 Pydantic 定义。
5. **证据优先**：诊断结论必须绑定证据；无证据只能标记为假设。
6. **默认安全**：SQL 只读、表白名单、工具分级、审批、脱敏、预算与急停。
7. **可测试**：外部 LLM、调度器、Doris 均有可替换适配器；测试不依赖网络。
8. **Profile 对等**：lite 与 full 使用同一套领域接口，差别仅在调度适配器与基础设施。

---

## 2. 总体架构

```mermaid
flowchart TB
    subgraph Client["浏览器"]
        UI["React + AntD + ECharts + React Flow"]
    end

    subgraph App["DataPivot 应用（模块化单体）"]
        API["FastAPI API 层"]
        DOMAIN["领域模块<br/>auth / catalog / ingestion / warehouse<br/>governance / metrics / service_gateway<br/>dashboard / audit"]
        SCHED["Scheduler Adapter<br/>Local / DolphinScheduler"]
    end

    subgraph Worker["异步执行"]
        CELERY["Celery Worker"]
    end

    subgraph Data["数据与基础设施"]
        PG[("PostgreSQL<br/>元数据/权限/审计")]
        DORIS[("Apache Doris<br/>ODS/DWD/DWS/ADS")]
        MYSQL[("MySQL 8<br/>源业务库")]
        MINIO[("MinIO<br/>文件/产物")]
        REDIS[("Redis<br/>缓存/队列")]
        DS["DolphinScheduler（full）"]
    end

    UI --> API
    API --> DOMAIN
    DOMAIN --> SCHED
    SCHED --> DS
    API --> PG
    API --> REDIS
    DOMAIN --> DORIS
    DOMAIN --> MYSQL
    DOMAIN --> MINIO
    CELERY --> PG
    CELERY --> REDIS
    CELERY --> DORIS
    CELERY --> SCHED
```

### 2.1 请求路径

- **同步读**：浏览器 → FastAPI → 领域服务 → PostgreSQL/Doris → JSON。
- **异步写**：浏览器 → FastAPI → 创建任务 → Celery → 调度适配器/Doris → 状态回写 DB。
- **文件接入**：浏览器 → FastAPI → MinIO → 预览/导入 → Doris ODS。

---

## 3. 模块划分

### 3.1 后端目录结构

```text
backend/
  alembic/                 # 数据库迁移
  app/
    audit/                 # 审计与 trace
    integrations/          # Doris、MySQL、对象存储、SQL 护栏、调度适配器
    models/                # 用户/角色/权限/审计
    modules/
      admin/               # 健康检查
      auth/                # 登录、刷新、当前用户
      users/               # 用户与角色
      catalog/             # 数据源、资产、血缘
      ingestion/           # MySQL/文件采集
      warehouse/           # 模型、ETL、调度运行
      governance/          # 质量、标准
      metrics/             # 指标与语义层
      service_gateway/     # 数据服务 API/Key/日志
      dashboard/           # 经营看板
    security/              # 密码、JWT、RBAC、密钥加密
    workers/               # Celery：采集、ETL、质量、调度同步
    config.py  db.py  main.py  seed.py
  tests/
    unit/
```

### 3.2 模块职责与边界

| 模块 | 职责 | 不负责 |
|---|---|---|
| catalog | 数据源、表/字段资产、血缘、标签、负责人 | 实际执行采集/ETL |
| ingestion | 采集任务定义、运行、水位、日志 | 数仓建模、指标计算 |
| warehouse | 分层、模型、ETL SQL、调度发布、血缘生成 | 指标口径、质量规则 |
| governance | 质量规则、巡检、结果、标准、分类分级 | 采集执行、指标发布 |
| metrics | 指标定义、维度、语义层、指标查询 | 看板布局、API Key |
| service_gateway | 数据 API 发布、Key、限流、缓存、日志 | 指标定义 |
| dashboard | 看板配置、指标快照、筛选 | 指标计算 |
| audit | 审计记录、查询、导出 | 业务状态 |

**依赖方向**：`认证/权限 → 领域模块 → 集成适配器`；领域模块之间通过服务接口协作，不共享内部实现。

---

## 4. 数据存储

| 存储 | 内容 | 选型理由 |
|---|---|---|
| Apache Doris | ODS/DWD/DWS/ADS、指标查询、数据服务查询 | 列存 MPP、本地可跑、贴近生产 |
| MySQL 8 | 源业务库（合成数据） | 与 PG 异构，演示跨库抽取 |
| Redis | 缓存、Celery broker/result、限流计数、SSE 事件 | 低延迟、成熟 |
| MinIO | 上传文件、导入文件、导出产物 | S3 兼容，平台化 |
| DolphinScheduler 元数据库 | DS 自身元数据（full） | 使用同一 PG 实例的独立 database/user，减少容器 |
| ZooKeeper | DS 协调（full） | DS 3.x 依赖 |

### 4.1 数据分层

```text
MySQL 源库 / CSV、Excel
        │ 采集（全量/增量、映射、清洗）
        ▼
Doris ODS   ods_*        原始贴源，保留源字段与抽取时间
        │ 清洗、规范化、维度关联
        ▼
Doris DWD   dim_* / fact_*  明细事实与公共维度
        │ 聚合
        ▼
Doris DWS   dws_*        主题汇总（项目-月、区域-月）
        │ 应用加工
        ▼
Doris ADS   ads_*        指标结果、看板宽表
        │
        ├── 指标查询（指标平台）
        ├── 数据服务 API
        └── 经营看板
```

### 4.2 Doris 表设计约定

- ODS：Duplicate Key，按抽取日期分区，保留 `ods_load_time`、`ods_batch_id`。
- DWD：Unique Key（业务主键）或 Duplicate Key（流水事实），按业务日期分区。
- DWS：Aggregate/Unique Key，按统计月份分区，按项目/区域分桶。
- ADS：Unique Key，按统计月份分区，面向查询。
- 所有表必须包含：`etl_batch_id`、`etl_update_time`；事实表包含业务日期。
- 分区粒度：月；默认保留 24 个月；演示数据覆盖 12–24 个月。
- 分桶：默认 4–8 buckets，按数据量调整。

---

## 5. 调度抽象

### 5.1 统一接口

```python
class SchedulerAdapter(Protocol):
    def publish(self, workflow: WorkflowDefinition) -> str: ...
    def trigger(self, workflow_id: str, params: dict) -> str: ...
    def get_run(self, run_id: str) -> SchedulerRun: ...
    def get_logs(self, run_id: str) -> str: ...
    def cancel(self, run_id: str) -> None: ...
    def backfill(self, workflow_id: str, start: date, end: date) -> list[str]: ...
    def pause(self, workflow_id: str) -> None: ...
    def resume(self, workflow_id: str) -> None: ...
```

### 5.2 适配器

| 适配器 | 使用场景 | 实现 |
|---|---|---|
| `LocalSchedulerAdapter` | lite profile | 任务定义存 PG；Celery beat/worker 按 cron 触发；运行记录与日志存 PG |
| `DolphinSchedulerAdapter` | full profile | 通过 DS REST API 创建/更新工作流、触发、查询状态、拉取日志、补数、暂停/恢复 |

### 5.3 任务模型

- 平台是控制面：任务定义、依赖、cron、重跑/补数策略都在平台。
- 调度器是执行面：DS 中的 workflow 由平台发布同步，不鼓励用户在 DS UI 直接改。
- 每次运行生成 `scheduler_run` 记录，关联 `ingestion_run` / `etl_run` / `quality_run`。
- 平台轮询/回调同步状态；失败产生事件。

### 5.4 lite 与 full 的行为一致性

- 同一套 `WorkflowDefinition` 与 `SchedulerRun` 模型。
- lite 的本地适配器只实现 cron 触发与顺序依赖；full 使用 DS 的 DAG、补数、告警能力。
- ETL/调度统一经 `SchedulerAdapter`，不直接调用 DS，保证 lite/full 两套 profile 行为一致。

---

## 7. 安全设计

| 层面 | 措施 |
|---|---|
| 登录 | 本地账号 + bcrypt/argon2 哈希 + JWT（短期 access + 刷新） |
| RBAC | 角色-权限表；路由依赖声明所需权限 |
| 数据权限 | 表/字段策略；查询前注入过滤/脱敏；指标/API 继承 |
| 密钥 | API Key、模型 Key、数据源密码使用 Fernet/AES 加密；密钥来自环境变量 |
| SQL 安全 | sqlglot 解析只读、单语句、表白名单、强制 LIMIT、超时、结果行数上限 |
| 审计 | 用户、任务执行、数据服务调用全量记录 |
| 提示注入 | 工具/文档输出视为不可信；不拼接为系统指令；输出结构化校验 |
| 文件 | 类型/大小限制；病毒扫描后置；MinIO 私有桶 |
| 网络 | Compose 内部网络；仅必要端口暴露；生产后置反向代理/TLS |

---

## 8. 部署与运行

### 8.1 Compose Profile

#### lite

| 服务 | 端口 | 说明 |
|---|---|---|
| `mysql` | 3306 | 源业务库 |
| `doris-fe` | 8030/9030 | Doris FE（HTTP/MySQL 协议） |
| `doris-be` | 8040 | Doris BE |
| `minio` | 9000/9001 | 对象存储 |
| `redis` | 6379 | 缓存/队列 |
| `backend` | 8000 | FastAPI |
| `worker` | — | Celery Worker |
| `frontend` | 5173 | Vite dev server（或 8080 Nginx 静态） |

> 说明：需求文档中的“约 7 个容器”为早期估算；实际以本表为准（约 9 个）。实现时同步修订 requirements。

#### full（在 lite 之上）

| 服务 | 端口 | 说明 |
|---|---|---|
| `dolphinscheduler-api` | 12345 | DS API |
| `dolphinscheduler-master` | — | DS Master |
| `dolphinscheduler-worker` | — | DS Worker |
| `dolphinscheduler-alert` | — | DS Alert |
| `zookeeper` | 2181 | DS 协调 |

DS 元数据库使用 `postgres` 实例中的独立 database/user。

### 8.2 启动顺序

1. postgres、mysql、doris-fe、doris-be、minio、redis 健康检查通过。
2. backend 执行 Alembic 迁移 + 初始化管理员/角色。
3. worker 启动。
4. frontend 启动。
5. full：DS 组件启动后，backend 注册 DS 项目/工作流。

### 8.3 资源建议

- Docker Desktop 内存：lite ≥ 8 GB；full ≥ 14 GB。
- Doris BE 内存限制：lite 2–3 GB；full 4 GB。
- DS 组件 JVM：各 512 MB–1 GB。
- 磁盘：D 盘 ≥ 30 GB 可用。

### 8.4 配置

- `.env`：数据库连接、密钥、模型配置、调度适配器、Doris/DS 地址、演示开关。
- `.env.example` 提供全部键与安全默认值。
- 配置优先级：环境变量 > `.env` > 代码默认值。

---

## 9. API 约定

- 基础路径：`/api/v1`。
- 认证：`Authorization: Bearer <JWT>`；数据服务 API 使用 `X-API-Key`。
- 错误：RFC 7807 `application/problem+json`，包含 `code`、`message`、`details`、`trace_id`。
- 分页：`page`、`page_size`（上限 200），返回 `items`、`total`。
- 时间：ISO 8601（UTC 存储，前端按本地时区展示）。
- ID：UUID v7/ULID（字符串）。
- 幂等：写操作支持 `Idempotency-Key`。
- OpenAPI：`/api/v1/openapi.json`，前端用 `openapi-typescript` 生成客户端。

---

## 10. 可观测性

- 审计：独立表，记录 before/after 摘要、审批人、IP/UA。
- 指标：可选 Prometheus `/metrics`（后置）。
- 健康：`/healthz`（进程）、`/readyz`（DB/Redis/Doris/MinIO/模型可达性）。

---

## 11. 测试策略

| 层级 | 内容 | 工具 |
|---|---|---|
| 单元 | SQL guard、指标公式、质量规则、工具策略、血缘解析 | pytest |
| 集成 | API + PostgreSQL + Redis；Doris 用 Compose/测试库；调度适配器 mock | pytest + httpx |
| 前端 | 组件与 hooks | Vitest + Testing Library |
| E2E | 10 步验收脚本；Playwright 驱动 UI；curl 驱动 API | Playwright + pytest |
| 契约 | OpenAPI 生成 TS 客户端并做类型检查 | openapi-typescript + tsc |

- 测试数据：固定种子生成；每个测试用例使用独立 schema/数据库或事务回滚。
- 外部依赖：LLM 用 Mock；DS 用 fake adapter；Doris 集成测试标记 `@pytest.mark.doris`，CI 可选。
- 10 步验收中，第 1–9 步在 lite 跑；第 10 步在 full 跑。

---

## 12. 关键技术决策（ADR 摘要）

| 编号 | 决策 | 理由 |
|---|---|---|
| ADR-001 | Python 后端 + React 前端 | 数据生态成熟；用户选择 |
| ADR-002 | 模块化单体 + Celery Worker | 本地可运维、边界清晰、可演进 |
| ADR-003 | PostgreSQL + Apache Doris | 事务元数据 + 列存分析；贴近生产 |
| ADR-004 | DolphinScheduler 作为 full 调度执行面，平台为控制面 | 满足真实调度要求，同时保持行为一致 |
| ADR-007 | lite/full 双 Profile | 开发效率与真实验收兼顾 |
| ADR-008 | DataPivot 独立仓库 | 与 pa 完全隔离 |
| ADR-009 | 自建 Trace | 与审计一体，少一个可观测组件 |

---

## 13. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| Doris + DS 在 Windows/Docker 资源占用高 | 启动失败/卡顿 | 双 Profile；内存限制；文档明确资源要求；full 仅验收时启动 |
| DS REST API 版本差异/复杂度 | 集成不稳定 | 先做 fake adapter + 契约测试；固定 DS 版本；full E2E 覆盖 |
| 范围过大导致首版拖延 | 交付风险 | 垂直切片；M0/M1 先打通主链路；后续按计划扩展 |
| 动态 SQL 安全 | 数据泄露/破坏 | sqlglot 只读 + 白名单 + 限行/超时 + 数据权限注入 |
| 数据源密码泄露 | 安全事件 | Fernet 加密存储；日志脱敏；最小权限 |
| 前端模块过多 | 开发周期长 | 统一布局/表格/表单组件；按里程碑逐步补全 |
| 合成数据不真实 | 演示说服力弱 | 按真实业务流程建模；固定种子；指标可解释 |

---

## 14. 待评审项

1. Doris 与 DolphinScheduler 的具体版本与镜像（实现前用官方最新稳定版验证）。
2. lite/full 容器数量与资源限制的最终值。
3. DS 元数据库复用 PostgreSQL 实例是否可接受（对比独立实例）。
4. 是否需要在 lite 中启用 Celery 独立容器，或将 worker 与 backend 合并。
6. 前端构建/部署方式（Vite dev vs Nginx 静态）。