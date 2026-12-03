# 白皮书追踪矩阵（Traceability Matrix）

- 文档状态：评审中
- 日期：2026-12-02
- 功能基线：`resources/数通V智操作手册白皮书.docx`
- 任务库：Task Master tag `whitepaper-v1`
- 关联文档：`docs/requirements.md`、`docs/architecture.md`、`docs/data-model.md`、`docs/ui-pages.md`、`docs/acceptance/whitepaper-acceptance.md`

---

## 1. 使用说明

- **需求编号**：对应 `docs/requirements.md` 的 WH-xx / EXT-xx。
- **Task Master**：`whitepaper-v1` tag 下的父任务 ID；子任务见 Task Master。
- **验收编号**：对应 `docs/acceptance/whitepaper-acceptance.md`。
- 白皮书标注“待开发/待补充截图”的条目在“处理”列说明。

---

## 2. 章节级矩阵

| 白皮书章节 | 需求编号 | 模块 | 前端页面 | 核心数据表 | Task Master | 验收编号 | 处理 |
|---|---|---|---|---|---|---|---|
| 2 系统登录 | WH-00 | auth / org | `/login`、`/register`、`/portal` | `users`、`departments`、`user_departments`、`registration_requests` | 1 | ACC-02 | 全量 |
| 3 工作台 | WH-01 | workbench | `/workbench` | `favorites`、`approval_tickets`、`quality_issues`、`workflow_runs` | 4 | ACC-03 | 全量 |
| 4 数据集成 | WH-02 | ingestion / workflow | `/integration/offline`、`/integration/realtime`、`/integration/import` | `business_domains`、`ingestion_tasks`、`file_import_records`、`workflows`、`workflow_runs` | 6 | ACC-04 | 实时用微批模拟 |
| 5 元数据管理 | WH-03 | metamodel / catalog | `/metadata/metamodel`、`/metadata/maintenance` | `metamodel_packages`、`metamodels`、`metamodel_relations`、`table_assets`、`column_assets` | 7 | ACC-05 | 全量 |
| 6 规范设计 | WH-04 | design | `/design/*` | `theme_domain_layers`、`theme_domains`、`table_layers`、`logical_*`、`physical_*`、`table_assets` | 9 | ACC-06 | 审批/对比不做 |
| 7 数据标准 | WH-05 | standards | `/standards/*` | `standard_norms`、`data_elements`、`code_tables`、`word_roots` | 8 | ACC-07 | 全量 |
| 8 数据质量 | WH-06 | quality | `/quality/*` | `quality_rule_*`、`quality_tasks`、`quality_issues`、`special_tasks` | 10 | ACC-08 | 全量 |
| 9 数据开发 | WH-07 | development / workflow | `/development/*` | `workflows`、`resource_folders`、`resource_files`、`udf_functions`、`exploration_runs` | 11 | ACC-09 | UDF 仅注册 |
| 10 数据资产 | WH-08 | asset | `/assets/catalog`、`/assets/permissions` | `asset_directories`、`data_assets`、`asset_permission_requests`、`asset_grants` | 12 | ACC-10 | 全量 |
| 11 数据服务 | WH-09 | service_gateway | `/services/*` | `service_directories`、`data_apis`、`applications`、`api_subscriptions`、`push_*` | 13 | ACC-11 | 推送模拟 |
| 12 管理中心 | WH-10 | management | `/management/*` | `datasources`、`data_lakes`、`quality_archive_configs` | 5 | ACC-12 | 全量 |
| 13 统一大后台 | WH-11 | org / rbac / users | `/admin/*` | `departments`、`function_resources`、`role_function_resources`、`users` | 14 | ACC-13 | 全量 |
| 扩展：指标/看板 | EXT-01/02 | metrics / dashboard | `/assets/metrics`、`/dashboard` | `metrics`、`metric_versions`、`dashboards`、`dashboard_widgets` | 15 | ACC-14 | 扩展 |

---

## 3. 细粒度条款矩阵

### 3.1 第 2 章 系统登录

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 账号、密码、验证码登录 | WH-00-01 | `/login`、`auth/service.py` | 1.1 | ACC-02-01 |
| 注册 | WH-00-03 | `/register`、`auth/router.py` | 1.1 | ACC-02-02 |
| 多部门选择登录 | WH-00-02 | 登录部门弹窗、JWT active_department_id | 1.1 | ACC-02-03 |
| 统一入口选择数据治理实施平台 | WH-00-04 | `/portal` | 1.2 | ACC-02-04 |
| 进入统一大后台 | WH-00-04 | `/portal`、`/admin/*` | 1.2 | ACC-02-05 |

### 3.2 第 3 章 工作台

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 我的待办 | WH-01-01 | 工作台待办卡片 | 4.1 | ACC-03-01 |
| 我的收藏 | WH-01-02 | 收藏区、favorites | 4.2 | ACC-03-02 |
| 全库检索 | WH-01-03 | 全局搜索 | 4.2 | ACC-03-03 |
| 快速跳转入口 | WH-01-04 | 快捷入口 | 4.3 | ACC-03-04 |

### 3.3 第 4 章 数据集成

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 创建业务板块 | WH-02-01 | 数据集成业务板块树 | 6.1 | ACC-04-01 |
| 离线同步任务列表/查询 | WH-02-02 | `/integration/offline` | 6.1 | ACC-04-02 |
| 画布组件/工作流定义/保存 | WH-02-03 | WorkflowCanvas | 6.2 | ACC-04-03 |
| 启用/禁用 | WH-02-04 | 任务状态与调度 | 6.2 | ACC-04-04 |
| 立即执行/周期执行 | WH-02-05 | 执行弹窗、workflow_runs | 6.2 | ACC-04-05 |
| 任务实例/节点日志 | WH-02-06 | 实例抽屉 | 6.2 | ACC-04-06 |
| 实时同步任务/执行/停止 | WH-02-07 | `/integration/realtime`、poller | 6.3 | ACC-04-07 |
| 数据导入/更新文件 | WH-02-08 | `/integration/import` | 6.4 | ACC-04-08 |
| 更新记录/下载/详情/日志 | WH-02-09 | 更新记录抽屉 | 6.4 | ACC-04-09 |

### 3.4 第 5 章 元数据管理

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 元模型包树 | WH-03-01 | `/metadata/metamodel` | 7.1 | ACC-05-01 |
| 元模型 CRUD | WH-03-02 | 元模型列表/编辑 | 7.1 | ACC-05-02 |
| 继承/组合/依赖关系 | WH-03-03 | 关系标签页 | 7.1 | ACC-05-03 |
| 元数据维护三面板 | WH-03-04 | `/metadata/maintenance` | 7.2 | ACC-05-04 |
| 基本信息同步 | WH-03-05 | 同步按钮 | 7.2 | ACC-05-05 |
| 元数据搜索/血缘 | WH-03-06 | 搜索/血缘图 | 7.2 | ACC-05-06 |

### 3.5 第 6 章 规范设计

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 主题域分层配置 | WH-04-01 | `/design/theme-layers` | 9.1 | ACC-06-01 |
| 主题域设计 | WH-04-02 | `/design/themes` | 9.1 | ACC-06-02 |
| 表分层配置 | WH-04-03 | `/design/table-layers` | 9.1 | ACC-06-03 |
| 逻辑模型管理/详情/关系 | WH-04-04/05 | `/design/models` | 9.2 | ACC-06-04 |
| 实例化为物理模型 | WH-04-06 | 实例化弹窗/DDL | 9.3 | ACC-06-05 |
| 物理模型/索引/关系 | WH-04-07/08 | 物理模型详情 | 9.3 | ACC-06-06 |
| 执行生成实体表 | WH-04-09 | 执行按钮、Doris DDL | 9.4 | ACC-06-07 |
| 数据表列表/详情/血缘 | WH-04-10 | `/design/tables` | 9.4 | ACC-06-08 |
| 未引用可删除 | WH-04-11 | 删除校验 | 9.4 | ACC-06-09 |
| 模型审批/对比（待开发） | WH-04-12 | 置灰提示 | 9.5 | ACC-06-10 |

### 3.6 第 7 章 数据标准

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 标准规范/关联 | WH-05-01 | `/standards/norms` | 8.1 | ACC-07-01 |
| 数据元分类 | WH-05-02 | `/standards/element-categories` | 8.2 | ACC-07-02 |
| 基础类数据元 | WH-05-03 | `/standards/elements/basic` | 8.2 | ACC-07-03 |
| 指标类数据元 | WH-05-04 | `/standards/elements/metric` | 8.2 | ACC-07-04 |
| 码表目录/码表/代码项 | WH-05-05 | `/standards/code-tables` | 8.2 | ACC-07-05 |
| 词根目录/词根 | WH-05-06 | `/standards/word-roots` | 8.2 | ACC-07-06 |
| 模型属性引用数据元/词根建议 | WH-05-07 | 模型属性编辑器 | 8.4 | ACC-07-07 |

### 3.7 第 8 章 数据质量

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 规则库分类/系统规则 | WH-06-01 | `/quality/rule-library` | 10.1 | ACC-08-01 |
| 规则模板 | WH-06-02 | `/quality/templates` | 10.1 | ACC-08-02 |
| 字段/表/跨表规则配置 | WH-06-03 | `/quality/table-rules` | 10.1 | ACC-08-03 |
| 质量任务/批量 | WH-06-04 | `/quality/tasks` | 10.2 | ACC-08-04 |
| 执行/周期/补数/重跑 | WH-06-05 | 实例与操作 | 10.2 | ACC-08-05 |
| 结果/错误数据下载 | WH-06-06 | `/quality/task-runs` | 10.2 | ACC-08-06 |
| 错误数据归档 | WH-06-07 | 归档开关/配置 | 10.3 | ACC-08-07 |
| 质检问题/关联/导入/比对 | WH-06-08 | `/quality/issues` | 10.4 | ACC-08-08 |
| 白名单/归档 | WH-06-09 | 问题详情 | 10.4 | ACC-08-09 |
| 专项任务 | WH-06-10 | `/quality/special-tasks` | 10.5 | ACC-08-10 |
| 质量任务作为节点 | WH-06-11 | 画布质量节点 | 10.6 | ACC-08-11 |

### 3.8 第 9 章 数据开发

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 离线开发画布/多节点 | WH-07-01/02 | `/development/offline` | 11.1 | ACC-09-01 |
| 全局变量 | WH-07-03 | 画布全局变量 | 11.1 | ACC-09-02 |
| 脚本资源引用 | WH-07-04 | SQL 节点选择脚本 | 11.1 | ACC-09-03 |
| UDF 选择 | WH-07-05 | SQL 节点 UDF | 11.1 | ACC-09-04 |
| 执行/调度/实例 | WH-07-06 | 任务实例 | 11.1 | ACC-09-05 |
| 实时开发视图 | WH-07-07 | `/development/realtime` | 11.2 | ACC-09-06 |
| 资源库 | WH-07-08/09 | `/development/resources` | 11.3 | ACC-09-07 |
| 数据探索 | WH-07-10 | `/development/explore` | 11.4 | ACC-09-08 |

### 3.9 第 10 章 数据资产

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 资产目录 | WH-08-01 | `/assets/catalog` | 12.1 | ACC-10-01 |
| 发布为资产 | WH-08-02 | 详情发布按钮 | 12.1 | ACC-10-02 |
| 资产列表/详情 | WH-08-03 | 资产列表 | 12.1 | ACC-10-03 |
| 权限申请 | WH-08-04 | `/assets/permissions` | 12.2 | ACC-10-04 |
| 我的申请 | WH-08-05 | 我的申请标签 | 12.2 | ACC-10-05 |
| 资产审核 | WH-08-06 | 资产审核标签 | 12.2 | ACC-10-06 |
| 授权有效期 | WH-08-07 | asset_grants | 12.2 | ACC-10-07 |

### 3.10 第 11 章 数据服务

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 接口目录/列表 | WH-09-01 | `/services/apis`、`/services/directories` | 13.1 | ACC-11-01 |
| 资产模式/脚本模式 | WH-09-02 | 接口编辑器 | 13.2 | ACC-11-02 |
| 返回形式/字段格式/分页/变量 | WH-09-03 | 接口配置 | 13.2 | ACC-11-03 |
| 接口测试 | WH-09-04 | 测试面板 | 13.2 | ACC-11-04 |
| 提交审核/发布/下线/恢复 | WH-09-05/06 | 审批与状态操作 | 13.2 | ACC-11-05 |
| 编辑/移动/详情/日志/删除 | WH-09-07 | 接口列表/详情 | 13.2 | ACC-11-06 |
| 接口集市/我的申请 | WH-09-08 | `/services/market`、`/services/applications` | 13.3 | ACC-11-07 |
| 工单审批 | WH-09-09 | `/services/tickets` | 13.3 | ACC-11-08 |
| 应用管理 | WH-09-10 | `/services/apps` | 13.3 | ACC-11-09 |
| 订阅/API Key/审计/中止 | WH-09-11 | 订阅与调用 | 13.4 | ACC-11-10 |
| 服务日志 | WH-09-12 | `/services/logs` | 13.4 | ACC-11-11 |
| 推送服务 | WH-09-13/14/15 | `/services/push` | 13.5 | ACC-11-12 |

### 3.11 第 12 章 管理中心

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 数据连接管理/新增/编辑/删除 | WH-10-01/03 | `/management/datasources` | 5.1 | ACC-12-01 |
| 连接测试/类型 | WH-10-02 | 数据源表单 | 5.1 | ACC-12-02 |
| 数据湖管理 | WH-10-04 | `/management/lakes` | 5.2 | ACC-12-03 |
| 表分层关联数据湖 | WH-10-05 | 表分层配置 | 5.2 | ACC-12-04 |
| 全局配置/质量归档 | WH-10-06 | `/management/settings` | 5.3 | ACC-12-05 |

### 3.12 第 13 章 统一大后台

| 白皮书条款 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 用户管理 | WH-11-01/06 | `/admin/users` | 14.1 | ACC-13-01 |
| 角色管理 | WH-11-02 | `/admin/roles` | 14.1 | ACC-13-02 |
| 部门管理 | WH-11-03 | `/admin/departments` | 14.1 | ACC-13-03 |
| 权限管理 | WH-11-04 | `/admin/permissions` | 14.1 | ACC-13-04 |
| 功能资源配置 | WH-11-05 | `/admin/function-resources` | 14.1 | ACC-13-05 |
| 审计日志（扩展） | WH-11-07 | `/admin/audit` | 14.3 | ACC-13-06 |
| 数据权限（扩展） | WH-11-08 | `/admin/policies` | 14.3 | ACC-13-07 |

### 3.13 地基与扩展

| 内容 | 需求 | 实现位置 | Task | 验收 |
|---|---|---|---|---|
| 登录/入口 | WH-00 | auth/org/前端 | 1 | ACC-02 |
| F1 组织/审批/搜索 | 跨章节 | org/approval/workbench | 2 | ACC-F1 |
| F2 DAG/画布/数据源/分层 | 跨章节 | workflow/integrations | 3 | ACC-F2 |
| 指标中心 | EXT-01 | `/assets/metrics` | 15 | ACC-14 |
| 经营看板 | EXT-02 | `/dashboard` | 15 | ACC-14 |

---

## 4. 白皮书排除项追踪

| 白皮书条款 | 状态 | 处理位置 |
|---|---|---|
| 6.5 模型审批（待开发） | 不实现 | 模型设计页面置灰 + 提示 |
| 6.5 执行对比（待开发） | 不实现 | 物理模型页面置灰 + 提示 |
| 11.3 数据推送截图 | 按正文 | `/services/push` 核心闭环 |
| 11.5 我的服务截图 | 按正文 | 推送服务“我的服务”标签 |
| 11.7 审核中心截图 | 按正文 | `/services/tickets` |
| 8.4 错误数据归档截图 | 按正文 | 归档开关 + 全局配置 |

---

## 5. 维护规则

1. 新增白皮书功能点或变更实现时，同步更新本矩阵。
2. Task Master 任务 ID 变化时，以 tag `whitepaper-v1` 为准重新导出。
3. 每个验收编号必须在 `docs/acceptance/whitepaper-acceptance.md` 有对应条目。
4. 白皮书排除项必须记录原因与替代处理。
