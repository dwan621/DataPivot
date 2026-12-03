# DataPivot 白皮书对齐 PRD（whitepaper-v1）

## 1. 产品概述

DataPivot 以 `resources/数通V智操作手册白皮书.docx` 为唯一功能基线，交付一个本地可运行、可演示闭环的数据治理实施平台参考实现。

产品面：

1. 数据治理实施平台：工作台、数据集成、元数据管理、规范设计、数据标准、数据质量、数据开发、数据资产、数据服务、管理中心。
2. 统一大后台：用户、角色、部门、权限、功能资源。
3. 扩展能力：指标中心（数据资产下）、经营看板（工作台入口）。

## 2. 技术栈

- 后端：Python 3.12、FastAPI、SQLAlchemy 2、Alembic、Celery、Pydantic 2、sqlglot。
- 前端：React 19、TypeScript、Vite、Ant Design 5、React Flow、CodeMirror 6、ECharts、TanStack Query、Zustand。
- 存储：PostgreSQL（元数据）、Apache Doris（ODS/DWD/DWS/DWM/APP）、MySQL 8（源库）、PostgreSQL 源 schema（异构源演示）、MinIO、Redis。
- 调度：本地调度器为唯一验收路径；DolphinScheduler 适配器保留为可选。

## 3. 核心决策

1. 白皮书 13 章全量、分阶段；排除“待开发”的模型审批与执行对比。
2. 可演示闭环：同步、SQL、质量、API、建表、审批真实执行；实时 CDC 用微批轮询，外部推送用模拟适配器。
3. 单 SPA + 统一入口页；DataPivot 品牌 + 白皮书中文功能名。
4. 部门树 + 用户多部门 + 登录选部门 + 功能资源树 + 角色功能权限；注册默认关闭。
5. 业务对象按部门过滤；元数据/数仓表/标准/数据源全局共享。
6. 通用 React Flow 画布 + DAG 引擎；节点：数据同步、SQL 脚本、质量任务、数据推送。
7. 数仓分层 ODS/DWD/DWS/DWM/APP，ADS 迁移为 APP。
8. 指标中心挂数据资产，经营看板挂工作台；数仓开发/调度中心折叠进新章节。
9. 本地调度唯一验收，DS 可选。
10. 验收：API 集成测试 + 关键 E2E + 手工白皮书操作清单。

完整决策见 `docs/requirements.md` 第 11 节。

## 4. 里程碑与 Task Master 对应

| 里程碑 | Task Master 父任务 | 范围 |
|---|---|---|
| F1 地基 | 2 | 组织、审批、资产注册、搜索、文档与任务库 |
| 登录与入口 | 1 | 验证码、注册、多部门、统一入口、双布局（依赖 F1 组织模型） |
| F2 地基 | 3 | DAG 引擎、通用画布、数据源扩展、分层迁移 |
| 工作台 | 4 | 待办、收藏、全局搜索、看板卡片 |
| 管理中心 | 5 | 数据源、数据湖、全局配置 |
| 数据集成 | 6 | 业务板块、离线/实时同步、数据导入 |
| 元数据管理 | 7 | 元模型、元数据维护、血缘 |
| 数据标准 | 8 | 标准规范、数据元素、码表、词根 |
| 规范设计 | 9 | 主题域、表分层、逻辑/物理模型、建表、数据表 |
| 数据质量 | 10 | 规则库、表规则、质量任务、问题/专项任务 |
| 数据开发 | 11 | 离线/实时开发、资源库、数据探索 |
| 数据资产 | 12 | 资产目录、发布、权限申请与授权 |
| 数据服务 | 13 | 接口生命周期、集市、工单、应用、订阅、推送 |
| 统一大后台 | 14 | 用户、角色、部门、权限、功能资源 |
| 扩展与验收 | 15 | 指标/看板 APP 层、全链路 E2E、验收 |

## 5. 验收标准

- 白皮书对应章节操作路径可在本地走通。
- 新增/修改数据落库；执行类动作产生真实数据变化或模拟记录。
- 后端 API 集成测试、关键 Playwright E2E、手工清单通过。
- OpenAPI 与前端客户端同步；审计覆盖关键操作。
- 详见 `docs/acceptance/whitepaper-acceptance.md`。

## 6. 非目标

- 模型审批、执行对比（白皮书“待开发”）。
- 生产级高可用、多租户、Kubernetes。
- 真实 CDC 栈（Debezium/Kafka/Flink）。
- 外部系统真实推送连接器。
- 企业 SSO、移动端、国际化、拖拽式 BI。
- AI/Agent 能力。
- 像素级复刻白皮书截图。

## 7. 关联文档

- `docs/requirements.md`（v2）
- `docs/architecture.md`（v2）
- `docs/data-model.md`（v2）
- `docs/ui-pages.md`（v2）
- `docs/whitepaper-traceability.md`
- `docs/acceptance/whitepaper-acceptance.md`

## 8. 当前状态

- 基线提交：`45cc4f0`（m0-foundation）。
- 实施分支：`feature/whitepaper-v1`。
- Task Master tag：`whitepaper-v1`（15 个父任务、78 个子任务）。
- 本阶段仅完成规划与文档，尚未开始功能实现。
