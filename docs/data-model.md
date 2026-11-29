# DataPivot 数据模型（v1）

- 文档状态：待评审
- 日期：2026-11-30
- 关联文档：`docs/requirements.md`、`docs/architecture.md`

---

## 1. 约定

### 1.1 命名

- 源库、数仓、PostgreSQL 元数据统一使用 `snake_case`。
- 源库表不加前缀；Doris 表按分层加前缀：`ods_`、`dim_`、`fact_`、`dws_`、`ads_`。
- 主键：业务 ID 用字符串（源系统编码），数仓代理键用 `BIGINT` 自增或 `*_key`。
- 金额：`DECIMAL(18,2)`；比率：`DECIMAL(9,4)`，取值 0–1；百分比展示由前端转换。
- 日期：`DATE`，格式 `YYYY-MM-DD`；时间戳：`DATETIME`，格式 `YYYY-MM-DD HH:MM:SS`，统一 UTC 存储、前端本地化展示。
- 分区字段：`stat_month`（`DATE`，取当月 1 日）或 `dt`（`DATE`）。

### 1.2 公共字段

| 字段 | 类型 | 说明 |
|---|---|---|
| `created_at` | DATETIME | 创建时间 |
| `updated_at` | DATETIME | 更新时间 |
| `created_by` | VARCHAR(64) | 创建人 |
| `etl_batch_id` | VARCHAR(64) | ETL 批次 ID |
| `etl_update_time` | DATETIME | ETL 更新时间 |
| `ods_load_time` | DATETIME | ODS 加载时间 |
| `ods_source` | VARCHAR(64) | 来源标识（mysql / file） |

---

## 2. MySQL 源业务库（合成数据）

数据库：`datapivot_source`，用户：`datapivot_src`。

### 2.1 组织与客户

```sql
CREATE TABLE org (
  org_id          VARCHAR(32) PRIMARY KEY,
  org_name        VARCHAR(128) NOT NULL,
  org_type        VARCHAR(32) NOT NULL,      -- region / branch / business_unit
  parent_id       VARCHAR(32) NULL,
  region_code     VARCHAR(16) NOT NULL,
  business_line   VARCHAR(64) NULL,
  status          VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at      DATETIME NOT NULL,
  updated_at      DATETIME NOT NULL
);

CREATE TABLE customer (
  customer_id     VARCHAR(32) PRIMARY KEY,
  customer_name   VARCHAR(128) NOT NULL,
  customer_type   VARCHAR(32) NOT NULL,      -- operator / government / enterprise
  industry        VARCHAR(64) NULL,
  region_code     VARCHAR(16) NOT NULL,
  contact_name    VARCHAR(64) NULL,
  contact_phone   VARCHAR(32) NULL,          -- 敏感字段示例
  status          VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at      DATETIME NOT NULL,
  updated_at      DATETIME NOT NULL
);

CREATE TABLE supplier (
  supplier_id     VARCHAR(32) PRIMARY KEY,
  supplier_name   VARCHAR(128) NOT NULL,
  supplier_type   VARCHAR(32) NOT NULL,      -- subcontractor / material / labor
  region_code     VARCHAR(16) NOT NULL,
  status          VARCHAR(16) NOT NULL DEFAULT 'active',
  created_at      DATETIME NOT NULL,
  updated_at      DATETIME NOT NULL
);
```

### 2.2 项目与合同

```sql
CREATE TABLE project (
  project_id          VARCHAR(32) PRIMARY KEY,
  project_code        VARCHAR(64) NOT NULL UNIQUE,
  project_name        VARCHAR(256) NOT NULL,
  org_id              VARCHAR(32) NOT NULL,
  region_code         VARCHAR(16) NOT NULL,
  business_line       VARCHAR(64) NOT NULL,
  customer_id         VARCHAR(32) NOT NULL,
  project_type        VARCHAR(64) NOT NULL,  -- 通信工程 / 网络维护 / 系统集成 / 其他
  status              VARCHAR(32) NOT NULL,  -- planning / in_progress / accepted / settled / closed / suspended
  planned_start_date  DATE NOT NULL,
  planned_end_date    DATE NOT NULL,
  actual_start_date   DATE NULL,
  actual_end_date     DATE NULL,
  budget_cost         DECIMAL(18,2) NOT NULL DEFAULT 0,
  manager_name        VARCHAR(64) NULL,
  created_at          DATETIME NOT NULL,
  updated_at          DATETIME NOT NULL
);

CREATE TABLE contract (
  contract_id      VARCHAR(32) PRIMARY KEY,
  contract_code    VARCHAR(64) NOT NULL UNIQUE,
  project_id       VARCHAR(32) NOT NULL,
  customer_id      VARCHAR(32) NOT NULL,
  contract_type    VARCHAR(32) NOT NULL,     -- new / renewal / supplement
  sign_date        DATE NOT NULL,
  contract_amount  DECIMAL(18,2) NOT NULL,
  tax_rate         DECIMAL(5,4) NOT NULL DEFAULT 0,
  status           VARCHAR(32) NOT NULL,     -- draft / signed / executing / completed / terminated
  owner_org_id     VARCHAR(32) NOT NULL,
  owner_name       VARCHAR(64) NULL,
  created_at       DATETIME NOT NULL,
  updated_at       DATETIME NOT NULL
);

CREATE TABLE subcontract (
  subcontract_id     VARCHAR(32) PRIMARY KEY,
  project_id         VARCHAR(32) NOT NULL,
  supplier_id        VARCHAR(32) NOT NULL,
  sign_date          DATE NOT NULL,
  subcontract_amount DECIMAL(18,2) NOT NULL,
  status             VARCHAR(32) NOT NULL,   -- signed / executing / completed / terminated
  created_at         DATETIME NOT NULL,
  updated_at         DATETIME NOT NULL
);
```

### 2.3 进度、结算、回款、成本

```sql
CREATE TABLE project_progress (
  progress_id         VARCHAR(32) PRIMARY KEY,
  project_id          VARCHAR(32) NOT NULL,
  report_date         DATE NOT NULL,
  planned_progress    DECIMAL(9,4) NOT NULL, -- 0-1
  actual_progress     DECIMAL(9,4) NOT NULL, -- 0-1
  output_value        DECIMAL(18,2) NOT NULL,
  reported_by         VARCHAR(64) NULL,
  created_at          DATETIME NOT NULL,
  updated_at          DATETIME NOT NULL,
  UNIQUE KEY uk_progress (project_id, report_date)
);

CREATE TABLE settlement (
  settlement_id     VARCHAR(32) PRIMARY KEY,
  project_id        VARCHAR(32) NOT NULL,
  contract_id       VARCHAR(32) NOT NULL,
  settlement_date   DATE NOT NULL,
  settlement_amount DECIMAL(18,2) NOT NULL,
  revenue_amount    DECIMAL(18,2) NOT NULL,
  status            VARCHAR(32) NOT NULL,    -- draft / submitted / approved / rejected
  approved_date     DATE NULL,
  created_at        DATETIME NOT NULL,
  updated_at        DATETIME NOT NULL
);

CREATE TABLE payment (
  payment_id      VARCHAR(32) PRIMARY KEY,
  project_id      VARCHAR(32) NOT NULL,
  contract_id     VARCHAR(32) NOT NULL,
  settlement_id   VARCHAR(32) NULL,
  payment_date    DATE NOT NULL,
  payment_amount  DECIMAL(18,2) NOT NULL,
  payment_type    VARCHAR(32) NOT NULL,      -- advance / progress / final / retention
  payer_name      VARCHAR(128) NULL,
  status          VARCHAR(32) NOT NULL,      -- pending / received / failed
  created_at      DATETIME NOT NULL,
  updated_at      DATETIME NOT NULL
);

CREATE TABLE cost (
  cost_id       VARCHAR(32) PRIMARY KEY,
  project_id    VARCHAR(32) NOT NULL,
  cost_date     DATE NOT NULL,
  cost_type     VARCHAR(32) NOT NULL,        -- subcontract / material / labor / other
  amount        DECIMAL(18,2) NOT NULL,
  supplier_id   VARCHAR(32) NULL,
  description   VARCHAR(256) NULL,
  created_at    DATETIME NOT NULL,
  updated_at    DATETIME NOT NULL
);
```

### 2.4 文件源（CSV/Excel）

| 文件 | 字段 | 说明 |
|---|---|---|
| `project_ledger.csv` | `project_code, project_name, region, business_line, customer_name, project_type, status, planned_start_date, planned_end_date, budget_cost` | 项目台账，用于补全/校验项目主数据 |
| `payment_flow.csv` | `payment_id, project_code, contract_code, payment_date, payment_amount, payment_type, payer_name, status` | 回款流水，用于增量对账与故障注入 |

- 编码：UTF-8；日期 `YYYY-MM-DD`；金额两位小数。
- 上传后由平台推断 Schema，人工确认映射后导入 ODS。

---

## 3. Doris ODS 层

### 3.1 表清单

| ODS 表 | 来源 | 主键/去重键 | 分区 |
|---|---|---|---|
| `ods_org` | MySQL `org` | `org_id` | `dt` |
| `ods_customer` | MySQL `customer` | `customer_id` | `dt` |
| `ods_supplier` | MySQL `supplier` | `supplier_id` | `dt` |
| `ods_project` | MySQL `project` | `project_id` | `dt` |
| `ods_contract` | MySQL `contract` | `contract_id` | `dt` |
| `ods_subcontract` | MySQL `subcontract` | `subcontract_id` | `dt` |
| `ods_project_progress` | MySQL `project_progress` | `progress_id` | `dt` |
| `ods_settlement` | MySQL `settlement` | `settlement_id` | `dt` |
| `ods_payment` | MySQL `payment` | `payment_id` | `dt` |
| `ods_cost` | MySQL `cost` | `cost_id` | `dt` |
| `ods_project_ledger_file` | CSV `project_ledger.csv` | `project_code` + `file_batch` | `dt` |
| `ods_payment_flow_file` | CSV `payment_flow.csv` | `payment_id` + `file_batch` | `dt` |

### 3.2 ODS DDL 示例

```sql
CREATE TABLE IF NOT EXISTS ods_project (
  project_id          VARCHAR(32),
  project_code        VARCHAR(64),
  project_name        VARCHAR(256),
  org_id              VARCHAR(32),
  region_code         VARCHAR(16),
  business_line       VARCHAR(64),
  customer_id         VARCHAR(32),
  project_type        VARCHAR(64),
  status              VARCHAR(32),
  planned_start_date  DATE,
  planned_end_date    DATE,
  actual_start_date   DATE,
  actual_end_date     DATE,
  budget_cost         DECIMAL(18,2),
  manager_name        VARCHAR(64),
  created_at          DATETIME,
  updated_at          DATETIME,
  ods_load_time       DATETIME,
  ods_batch_id        VARCHAR(64),
  ods_source          VARCHAR(64),
  dt                  DATE NOT NULL
)
DUPLICATE KEY(project_id)
PARTITION BY RANGE(dt) ()
DISTRIBUTED BY HASH(project_id) BUCKETS 4
PROPERTIES (
  "dynamic_partition.enable" = "true",
  "dynamic_partition.time_unit" = "MONTH",
  "dynamic_partition.start" = "-24",
  "dynamic_partition.end" = "3",
  "dynamic_partition.prefix" = "p",
  "replication_num" = "1"
);
```

> 实际 DDL 由 `warehouse` 模块统一生成，避免手写差异。

---

## 4. Doris DWD 层

### 4.1 公共维度

| 表 | 主键 | 说明 |
|---|---|---|
| `dim_date` | `date_key` | 日期、年、季、月、周、是否工作日 |
| `dim_org` | `org_key` / `org_id` | 组织、区域、业务线 |
| `dim_customer` | `customer_key` / `customer_id` | 客户、行业、区域 |
| `dim_project` | `project_key` / `project_id` | 项目属性、状态、计划日期、预算 |
| `dim_supplier` | `supplier_key` / `supplier_id` | 供应商/分包商 |

### 4.2 事实表

| 表 | 粒度 | 关键度量 |
|---|---|---|
| `fact_contract` | 合同 | `contract_amount`、`tax_rate` |
| `fact_project_progress` | 项目-日 | `planned_progress`、`actual_progress`、`output_value` |
| `fact_settlement` | 结算单 | `settlement_amount`、`revenue_amount` |
| `fact_payment` | 回款单 | `payment_amount` |
| `fact_cost` | 成本明细 | `amount` |
| `fact_subcontract` | 分包合同 | `subcontract_amount` |

### 4.3 处理规则

- 去重：按业务主键取 `updated_at` 最新一条（`ROW_NUMBER() OVER (PARTITION BY id ORDER BY updated_at DESC)`）。
- 迟到数据：以业务日期分区，按 `etl_batch_id` 幂等覆盖。
- 脏数据：进入 `dwd_reject_*` 或质量结果表，不静默丢弃。
- 维度关联：项目 → 组织/区域/业务线/客户；缺失维度写入 `dim_unknown` 并告警。

---

## 5. Doris DWS 层

### 5.1 `dws_project_monthly`（项目-月）

| 字段 | 类型 | 说明 |
|---|---|---|
| `stat_month` | DATE | 统计月（当月 1 日） |
| `project_id` | VARCHAR(32) | 项目 |
| `project_name` | VARCHAR(256) | 项目名 |
| `org_id` | VARCHAR(32) | 组织 |
| `region_code` | VARCHAR(16) | 区域 |
| `business_line` | VARCHAR(64) | 业务线 |
| `customer_id` | VARCHAR(32) | 客户 |
| `project_type` | VARCHAR(64) | 项目类型 |
| `project_status` | VARCHAR(32) | 项目状态 |
| `contract_amount_new` | DECIMAL(18,2) | 当月新签合同额 |
| `output_value` | DECIMAL(18,2) | 当月产值 |
| `revenue` | DECIMAL(18,2) | 当月营业收入 |
| `cost` | DECIMAL(18,2) | 当月成本 |
| `gross_profit` | DECIMAL(18,2) | 毛利 |
| `gross_margin` | DECIMAL(9,4) | 毛利率 |
| `receivable` | DECIMAL(18,2) | 月末应收 |
| `received` | DECIMAL(18,2) | 当月回款 |
| `collection_rate` | DECIMAL(9,4) | 回款率 |
| `planned_progress` | DECIMAL(9,4) | 计划进度 |
| `actual_progress` | DECIMAL(9,4) | 实际进度 |
| `progress_variance` | DECIMAL(9,4) | 进度偏差 |
| `budget_cost` | DECIMAL(18,2) | 预算成本 |
| `cost_variance_rate` | DECIMAL(9,4) | 成本偏差率 |
| `quality_score` | DECIMAL(9,4) | 质量评分（0–1，来自质量规则通过率） |
| `health_score` | DECIMAL(9,4) | 项目健康度（0–100） |

唯一键：`(stat_month, project_id)`；分区：`stat_month`；分桶：`project_id`。

### 5.2 `dws_region_monthly`（区域-月）

| 字段 | 说明 |
|---|---|
| `stat_month` | 统计月 |
| `region_code` / `region_name` | 区域 |
| `org_id` | 组织 |
| `business_line` | 业务线 |
| `contract_amount_new` | 新签合同额 |
| `output_value` | 产值 |
| `revenue` | 营业收入 |
| `cost` | 成本 |
| `gross_profit` | 毛利 |
| `gross_margin` | 毛利率 |
| `receivable` | 应收 |
| `received` | 回款 |
| `collection_rate` | 回款率 |
| `project_count` | 项目数 |
| `in_progress_count` | 在建项目数 |
| `overdue_count` | 逾期项目数 |
| `avg_health_score` | 平均健康度 |

### 5.3 `dws_customer_monthly`（客户-月）

| 字段 | 说明 |
|---|---|
| `stat_month` | 统计月 |
| `customer_id` / `customer_name` | 客户 |
| `region_code` | 区域 |
| `contract_amount_new` | 新签合同额 |
| `revenue` | 营业收入 |
| `receivable` | 应收 |
| `received` | 回款 |
| `collection_rate` | 回款率 |

---

## 6. Doris ADS 层

### 6.1 `ads_project_ops_monthly`（经营看板宽表）

| 字段 | 说明 |
|---|---|
| `stat_month` | 统计月 |
| `region_code` / `region_name` | 区域 |
| `business_line` | 业务线 |
| `project_type` | 项目类型 |
| `contract_amount` | 合同额 |
| `output_value` | 产值 |
| `revenue` | 营业收入 |
| `gross_profit` | 毛利 |
| `gross_margin` | 毛利率 |
| `receivable` | 应收 |
| `received` | 回款 |
| `collection_rate` | 回款率 |
| `in_progress_count` | 在建项目数 |
| `overdue_count` | 逾期项目数 |
| `avg_health_score` | 平均项目健康度 |
| `etl_batch_id` | 批次 |
| `etl_update_time` | 更新时间 |

### 6.2 `ads_project_health_snapshot`（项目健康度快照）

| 字段 | 说明 |
|---|---|
| `stat_date` | 快照日期 |
| `project_id` / `project_name` | 项目 |
| `region_code` | 区域 |
| `health_score` | 健康度 |
| `progress_score` / `cost_score` / `collection_score` / `quality_score` | 分项 |
| `risk_level` | `healthy` / `watch` / `risk` |

---

## 7. PostgreSQL 元数据模型

### 7.1 用户与权限

| 表 | 关键字段 |
|---|---|
| `users` | `id`, `username`, `password_hash`, `display_name`, `email`, `is_active`, `created_at` |
| `roles` | `id`, `code`, `name`, `description` |
| `permissions` | `id`, `code`, `name`, `type`（menu/api/action） |
| `role_permissions` | `role_id`, `permission_id` |
| `user_roles` | `user_id`, `role_id` |
| `data_policies` | `id`, `subject_type`（role/user）, `subject_id`, `table_name`, `column_name`, `effect`（allow/deny/mask）, `mask_type`, `row_filter` |
| `audit_logs` | `id`, `actor_type`, `actor_id`, `action`, `resource_type`, `resource_id`, `before`, `after`, `ip`, `user_agent`, `trace_id`, `created_at` |

### 7.2 数据源与采集

| 表 | 关键字段 |
|---|---|
| `datasources` | `id`, `name`, `type`（mysql/file）, `host`, `port`, `database`, `username`, `password_enc`, `options`, `status` |
| `ingestion_tasks` | `id`, `name`, `source_type`, `source_id`, `target_table`, `mode`（full/incremental）, `watermark_column`, `watermark_value`, `mapping`, `transform`, `schedule_cron`, `scheduler_workflow_id`, `status` |
| `ingestion_runs` | `id`, `task_id`, `scheduler_run_id`, `status`, `started_at`, `finished_at`, `rows_read`, `rows_written`, `error`, `log_ref` |
| `ingestion_watermarks` | `task_id`, `column`, `value`, `updated_at` |
| `file_assets` | `id`, `bucket`, `object_key`, `filename`, `content_type`, `size`, `schema_inferred`, `uploaded_by`, `created_at` |

### 7.3 资产与血缘

| 表 | 关键字段 |
|---|---|
| `table_assets` | `id`, `database`, `table_name`, `layer`（ods/dwd/dws/ads）, `description`, `owner`, `tags`, `row_count`, `last_loaded_at`, `status` |
| `column_assets` | `id`, `table_id`, `column_name`, `data_type`, `description`, `nullable`, `is_sensitive`, `sensitivity_level` |
| `lineage_edges` | `id`, `source_type`, `source_id`, `target_type`, `target_id`, `edge_type`（table/column）, `transform`, `job_id`, `created_at` |
| `tags` | `id`, `name`, `color` |
| `table_tags` | `table_id`, `tag_id` |
| `standard_dicts` | `id`, `code`, `name`, `description` |
| `standard_items` | `id`, `dict_id`, `code`, `name`, `description`, `sort_order` |

### 7.4 质量

| 表 | 关键字段 |
|---|---|
| `quality_rules` | `id`, `name`, `table_id`, `column_name`, `rule_type`（not_null/unique/range/enum/regex/custom_sql/row_count/freshness）, `config`, `threshold`, `schedule_cron`, `owner`, `enabled` |
| `quality_runs` | `id`, `rule_id`, `scheduler_run_id`, `status`, `started_at`, `finished_at`, `passed`, `failed_rows`, `total_rows`, `sample`, `error` |
| `quality_results` | `id`, `rule_id`, `run_id`, `stat_date`, `passed`, `metric_value`, `threshold`, `sample`, `created_at` |

### 7.5 指标与语义层

| 表 | 关键字段 |
|---|---|
| `metrics` | `id`, `code`, `name`, `type`（atomic/derived/composite）, `description`, `formula`, `sql_template`, `source_tables`, `unit`, `owner`, `certification`（draft/certified/deprecated）, `current_version`, `status` |
| `metric_versions` | `id`, `metric_id`, `version`, `formula`, `sql_template`, `source_tables`, `changelog`, `created_by`, `created_at` |
| `dimensions` | `id`, `code`, `name`, `source_table`, `source_column`, `type`（date/region/org/customer/project_type/status）, `description` |
| `metric_dimensions` | `metric_id`, `dimension_id`, `is_default` |
| `metric_sources` | `metric_id`, `table_id`, `column_name`, `role`（measure/dimension/filter） |
| `semantic_joins` | `id`, `left_table`, `left_column`, `right_table`, `right_column`, `join_type`, `description` |

### 7.6 数据服务

| 表 | 关键字段 |
|---|---|
| `data_apis` | `id`, `name`, `code`, `type`（metric/sql）, `metric_id`, `sql_template`, `params_schema`, `response_schema`, `status`, `version`, `cache_ttl`, `rate_limit_per_min` |
| `api_keys` | `id`, `name`, `key_hash`, `key_prefix`, `owner_id`, `status`, `expires_at`, `created_at` |
| `api_call_logs` | `id`, `api_id`, `api_key_id`, `status`, `latency_ms`, `rows`, `request`, `error`, `created_at` |

### 7.7 看板

| 表 | 关键字段 |
|---|---|
| `dashboards` | `id`, `code`, `name`, `description`, `layout`, `filters`, `status` |
| `dashboard_widgets` | `id`, `dashboard_id`, `title`, `chart_type`, `metric_id`, `dimensions`, `filters`, `position`, `config` |

### 7.8 AI 中台

| 表 | 关键字段 |
|---|---|
| `model_providers` | `id`, `name`, `type`（openai_compatible/mock）, `base_url`, `api_key_enc`, `status`, `created_at` |
| `models` | `id`, `provider_id`, `model_name`, `display_name`, `context_window`, `input_price_per_1k`, `output_price_per_1k`, `capabilities`, `status` |
| `model_routes` | `id`, `purpose`（ops_diagnosis/qa/summary）, `primary_model_id`, `fallback_model_id`, `max_tokens`, `temperature` |
| `model_call_logs` | `id`, `run_id`, `purpose`, `model_id`, `prompt_tokens`, `completion_tokens`, `cost`, `latency_ms`, `status`, `error`, `created_at` |
| `quota_policies` | `id`, `scope_type`（user/app/global）, `scope_id`, `daily_requests`, `daily_tokens`, `daily_cost`, `enabled` |
| `agent_configs` | `id`, `code`, `name`, `type`（ops/qa）, `system_prompt`, `model_route_purpose`, `tool_allowlist`, `max_steps`, `max_tokens`, `max_cost`, `temperature`, `enabled` |
| `knowledge_docs` | `id`, `title`, `source_type`（table/metric/standard/sop/incident/upload）, `source_id`, `content`, `permission_scope`, `status`, `created_at` |
| `knowledge_chunks` | `id`, `doc_id`, `chunk_index`, `content`, `tokens`, `embedding`（vector）, `tsv`（tsvector）, `metadata` |
| `incident_memories` | `id`, `incident_id`, `symptom`, `root_cause`, `actions`, `outcome`, `embedding`, `created_at` |

### 7.9 Agent、事件与审批

| 表 | 关键字段 |
|---|---|
| `incidents` | `id`, `code`, `title`, `severity`（P0/P1/P2/P3）, `status`（open/diagnosing/awaiting_approval/executing/verifying/resolved/failed/cancelled）, `source_type`, `source_id`, `summary`, `owner_id`, `created_at`, `resolved_at` |
| `incident_events` | `id`, `incident_id`, `event_type`（alert/status/comment/action）, `payload`, `created_at` |
| `alerts` | `id`, `source_type`（quality/job/freshness/metric）, `source_id`, `severity`, `title`, `detail`, `status`, `created_at` |
| `agent_runs` | `id`, `incident_id`, `agent_config_id`, `status`（queued/running/awaiting_approval/succeeded/failed/cancelled）, `started_at`, `finished_at`, `model_tokens`, `cost`, `summary`, `error` |
| `agent_steps` | `id`, `run_id`, `step_index`, `node`, `status`, `input`, `output`, `started_at`, `finished_at` |
| `tool_defs` | `id`, `name`, `description`, `input_schema`, `output_schema`, `risk_level`（L0/L1/L2）, `approval_policy`（auto/approval/confirm）, `enabled` |
| `tool_calls` | `id`, `run_id`, `step_id`, `tool_name`, `arguments`, `result_summary`, `result_ref`, `risk_level`, `status`, `approval_id`, `latency_ms`, `error`, `created_at` |
| `approvals` | `id`, `incident_id`, `run_id`, `type`（plan/step）, `status`（pending/approved/rejected/expired）, `requested_by`, `decided_by`, `decision_comment`, `created_at`, `decided_at` |
| `approval_actions` | `id`, `approval_id`, `action`, `comment`, `created_at` |
| `evidence` | `id`, `incident_id`, `run_id`, `type`, `source`, `locator`, `excerpt`, `payload_ref`, `confidence`, `created_at` |
| `remediation_plans` | `id`, `incident_id`, `run_id`, `summary`, `risk_level`, `status`, `created_at` |
| `remediation_steps` | `id`, `plan_id`, `step_index`, `description`, `tool_name`, `arguments`, `risk_level`, `expected_duration`, `rollback`, `status` |
| `verifications` | `id`, `incident_id`, `run_id`, `criterion`, `status`, `detail`, `created_at` |
| `postmortems` | `id`, `incident_id`, `title`, `timeline`, `root_cause`, `impact`, `actions`, `prevention`, `created_by`, `created_at` |

### 7.10 调度

| 表 | 关键字段 |
|---|---|
| `scheduler_workflows` | `id`, `name`, `type`（ingestion/etl/quality）, `adapter`（local/ds）, `external_id`, `definition`, `cron`, `status`, `published_at` |
| `scheduler_runs` | `id`, `workflow_id`, `external_run_id`, `status`, `params`, `started_at`, `finished_at`, `log_ref`, `error` |

### 7.11 系统设置

| 表 | 关键字段 |
|---|---|
| `system_settings` | `key`, `value`, `description`, `updated_by`, `updated_at` |

---

## 8. 指标 SQL 示例

### 8.1 回款率（月-区域）

```sql
SELECT
  p.stat_month,
  p.region_code,
  SUM(p.received) / NULLIF(SUM(p.receivable), 0) AS collection_rate
FROM dws_project_monthly p
WHERE p.stat_month BETWEEN :start_month AND :end_month
GROUP BY p.stat_month, p.region_code;
```

### 8.2 毛利率（月-业务线）

```sql
SELECT
  stat_month,
  business_line,
  SUM(gross_profit) / NULLIF(SUM(revenue), 0) AS gross_margin
FROM dws_project_monthly
WHERE stat_month BETWEEN :start_month AND :end_month
GROUP BY stat_month, business_line;
```

### 8.3 项目健康度（0–100）

```text
health_score =
  100 * (
    0.30 * clamp(1 + progress_variance, 0, 1) +
    0.30 * clamp(1 - max(cost_variance_rate, 0), 0, 1) +
    0.25 * clamp(collection_rate, 0, 1) +
    0.15 * clamp(quality_score, 0, 1)
  )
```

风险分级：`>= 80 healthy`；`60–79 watch`；`< 60 risk`。

### 8.4 逾期项目数

```sql
SELECT COUNT(*) AS overdue_count
FROM dim_project
WHERE planned_end_date < :stat_date
  AND status NOT IN ('accepted', 'settled', 'closed');
```

---

## 9. 数据生成与故障注入

### 9.1 默认规模

| 实体 | 数量 |
|---|---|
| 区域 | 5 |
| 组织 | 20 |
| 客户 | 120 |
| 项目 | 100 |
| 合同 | 500 |
| 分包合同 | 300 |
| 进度记录 | 50,000 |
| 结算单 | 20,000 |
| 回款单 | 80,000 |
| 成本明细 | 150,000 |
| 合计事实行 | 约 500,000 |

- 时间跨度：24 个月。
- 随机种子：`DATAPIVOT_SEED=20261130`，可复现。
- 生成脚本：`scripts/generate_seed.py`，支持 `--scale`、`--months`、`--seed`。

### 9.2 故障注入

| 故障 | 注入方式 | 预期告警 |
|---|---|---|
| 调度任务失败 | 将采集任务的上游连接改为不可达，或注入失败标记 | `job_failed` |
| 质量规则失败 | 向 `ods_payment` 写入空 `payment_amount` 或重复 `payment_id` | `quality_failed` |
| 新鲜度/SLA 超时 | 停止回款采集任务，使 `dws_project_monthly.received` 超过 SLA | `freshness_breach` |
| 指标异常 | 注入某区域回款率骤降（删除当月回款/写入异常值） | `metric_anomaly` |

故障注入面板只能由管理员/运维角色使用，所有注入记录审计。

---

## 10. 数据权限与脱敏

| 字段 | 敏感级别 | 默认策略 |
|---|---|---|
| `customer.contact_phone` | PII | 普通角色脱敏（保留前 3 后 4） |
| `customer.contact_name` | PII | 业务用户脱敏 |
| `contract.contract_amount` | 商业敏感 | 业务用户可见聚合，不可见单合同明细 |
| `payment.payer_name` | 商业敏感 | 业务用户脱敏 |
| `cost.amount` | 财务敏感 | 仅工程师/管理员可见明细 |

实现：查询前根据 `data_policies` 注入行过滤/列掩码；指标 API 与数据服务统一走同一策略引擎。

---

## 11. 保留与分区

- ODS：保留 24 个月，按月动态分区。
- DWD：保留 24 个月。
- DWS/ADS：保留 36 个月。
- 质量结果：保留 12 个月。
- Agent Trace/审计：保留 12 个月（可配置）。
- MinIO 文件：原始文件保留 90 天，导出文件 30 天。

---

## 12. 待评审项

1. 源表字段是否覆盖公司实际项目经营的核心字段。
2. 是否需要增加供应商评价、工单、人员工时等实体。
3. 指标公式与健康度权重是否需按公司口径调整。
4. 默认数据规模与时间跨度是否合适。
5. 敏感字段与脱敏规则是否符合公司合规要求。
