# DataPivot 产品需求文档（PRD）

## 1. 产品概述

DataPivot 是面向中国通信服务行业「通信工程项目经营」场景的 Agent 原生数据中台参考实现。产品由三条主线组成：

1. 数据中台：数据采集 → 数据仓库（ODS/DWD/DWS/ADS）→ 数据治理 → 指标体系 → 数据服务 → 经营看板。
2. AI 中台：模型网关 + Agent 运行时 + 工具注册 + RAG 知识库 + Trace + 审批。
3. Agent 应用：数据运维自治（主场景）、轻量智能问数（次场景）。

交付形态：本地 Docker Compose 可运行的完整参考实现，lite/full 双 Profile，不承诺生产级高可用、多租户、实时 CDC。

## 2. 技术栈

- 后端：Python 3.12、FastAPI、SQLAlchemy 2、Alembic、Celery、Pydantic 2、LangGraph、sqlglot。
- 前端：React 19、TypeScript、Vite、Ant Design 5、ECharts、React Flow、CodeMirror 6、TanStack Query、Zustand。
- 存储：PostgreSQL 16 + pgvector（元数据/应用/向量）、Apache Doris 3.1.4（数仓）、MySQL 8.4（源库）、MinIO（对象存储）、Redis 7（缓存/队列）。
- 调度：lite 本地适配器；full Apache DolphinScheduler 3.4.3 组件镜像。
- 模型：OpenAI-compatible（DeepSeek/Qwen/OpenAI/Claude/Ollama）+ 确定性 Mock。

## 3. 里程碑与工作分解

### M0 Foundation（基础骨架）

1. 仓库工具链与质量门禁：uv/Ruff/mypy/pytest、pnpm/ESLint/Prettier/Vitest/Playwright、Makefile、OpenAPI 客户端生成。
2. 基础设施镜像版本锁定：PostgreSQL/pgvector、MySQL、Redis、MinIO、Doris FE/BE、DolphinScheduler 组件镜像；版本 ADR 与检查脚本。
3. Compose lite 六服务：PostgreSQL、MySQL、Redis、MinIO、Doris FE/BE；preflight、健康检查、初始化 SQL、smoke 脚本。
4. 后端骨架与健康端点：配置、DB/Redis、structlog、problem+json 错误、`/healthz`、`/readyz`。
5. 基础数据模型与 Alembic 迁移：users/roles/permissions/user_roles/role_permissions/audit_logs/system_settings。
6. JWT 认证：Argon2id、access/refresh token、登录/刷新/`me`、过期与 token 类型校验。
7. RBAC 与种子：9 个权限码、5 个角色、require_permission、用户/角色接口、幂等 seed。
8. 审计与 Trace：审计服务、敏感字段脱敏、`X-Request-ID` 中间件。
9. 前端壳与登录：AntD 主题、路由、登录页、auth store、受保护路由、侧边栏/顶栏。
10. OpenAPI 契约与 CI：导出 OpenAPI、生成 TypeScript 客户端、契约测试、GitHub Actions。
11. M0 Smoke/E2E：五角色登录 smoke、Playwright 登录/退出 E2E。
12. M0 冷启动验收与 tag：`make up-infra-lite`、seed、smoke、E2E、打 `m0-foundation` tag。

### M1 数据平台垂直切片

13. 源数据与种子：MySQL 通信工程项目经营 schema（组织/客户/项目/合同/进度/结算/回款/成本），参数化合成数据生成器，默认约 50 万事实行。
14. 数据采集：MySQL 全量/增量抽取、CSV/Excel 文件接入、字段映射、清洗、水位、MinIO、ODS 入仓、运行日志与重跑。
15. 数仓建模与 ETL：ODS/DWD/DWS/ADS 分层、可视化建表、SQL 编辑器、ETL 任务、Doris 执行、表级/字段级血缘、调度适配器（lite 本地）。
16. 治理、指标与数据服务：元数据目录、质量规则与巡检、轻量标准、指标平台 + 轻量语义层、指标 API、数据服务网关（API Key/限流/缓存/日志/OpenAPI）、预置经营看板。
17. M1 前端与验收：数据集成/数仓/元数据/质量/指标/数据服务/看板页面；验收步骤 1–4 端到端通过。

### M2 运维自治 Agent

18. 事件与工具：告警/事件模型、四类故障注入（调度失败/质量失败/新鲜度超时/指标异常）、L0/L1/L2 工具注册表与执行器、SQL 护栏、数据权限。
19. LangGraph 运维 Agent：状态机（triage→取证→假设→验证→方案→风险评估→审批中断→执行→验证→复盘→记忆）、强制证据链、检查点、预算/急停、SSE Trace。
20. 运维 UI 与验收：运维驾驶舱、事件详情、证据抽屉、审批中心、Agent 运行/Trace、执行/验证/复盘页面；验收步骤 5–9 通过。

### M3 AI 中台与智能问数

21. 模型网关与 RAG：多供应商/模型注册/路由/回退/配额/成本/调用日志、Mock、平台知识库（元数据/指标/标准/SOP/故障复盘）、pgvector + 关键词混合检索、引用与权限过滤。
22. 智能问数与 AI 中台 UI：指标/语义层驱动的问数 Agent、SQL/图表/口径引用、模型网关/知识库页面；验收步骤 8 通过。

### M4 Full Profile 与硬化

23. DolphinScheduler full profile：组件镜像 Compose、DS 项目/工作流发布/触发/日志/补数/暂停恢复适配器、full E2E、性能与文档、最终 10 步验收与 tag。

## 4. 验收标准

1. `make up-lite` + `make seed` 冷启动。
2. MySQL + CSV 双源采集到 ODS。
3. DWD/DWS 建模、ETL、调度、血缘。
4. 质量规则、核心指标、指标 API、经营看板。
5. 故障注入：新鲜度延迟 + 质量失败。
6. Agent 自动诊断并生成带证据的根因。
7. 审批 → 执行 → 自动验证 → 复盘。
8. 智能问数：回款率问题返回 SQL/图表/口径。
9. Trace 与审计完整可查。
10. `make up-full` 验证 DolphinScheduler 真实调度。

## 5. 非目标

生产级高可用、多租户、实时 CDC、拖拽式 BI、企业 SSO、模型训练/评测平台、Agent 变更类工具（建表/改 ETL/改指标/发布 API）。

## 6. 当前状态

M0 的 1–11 已完成并通过测试；M0-3（Compose lite）与 M0-12（冷启动/tag）被 MinIO 镜像阻塞，等待用户提供 `MINIO_IMAGE`。
