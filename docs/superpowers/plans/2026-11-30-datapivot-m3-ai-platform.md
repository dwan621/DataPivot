# M3 — AI Platform & Q&A

- 日期：2026-11-30
- 前置：M2 完成（Agent 运维链路 + 审批/验证/复盘）
- 验收对应：需求第 8 步「自然语言问数」；模型网关与 RAG 验收

## 目标

1. 模型网关：提供商注册、密钥加密、模型路由/降级、每日配额、调用日志与成本统计。
2. 知识库：文档入库、分块、pgvector 向量 + 关键词混合检索（RRF）、角色 ACL、引用返回。
3. 智能问数：指标语义解析 → 受控 SQL → 图表 + 口径 + 引用；知识库问答兜底；会话持久化；JSON + SSE。
4. AI 中台 UI：模型网关配置/调用日志、知识库上传/检索测试、问数对话页（ECharts/SQL/引用）。

## 任务拆分

### 1. 模型网关
- 表：`model_providers`、`model_defs`、`model_calls`、`model_quotas`（迁移 0013）。
- `ModelGateway`：Mock 与 OpenAI-compatible 客户端；默认模型优先、失败自动降级；调用记录延迟/token/成本/状态。
- Redis 每日计数配额（Redis 不可用时进程内降级），超限 429。
- 密钥使用既有 Fernet 加密，接口只返回掩码。
- API：提供商/模型 CRUD、`POST /ai/gateway/test`、`GET /ai/calls`、`GET /ai/usage`、配额查询/设置。

### 2. 知识库
- 表：`kb_documents`、`kb_chunks`（`vector(1536)`，迁移 0013）。
- 入库：粘贴文本 / 上传 txt/md；500 字分块、80 字重叠；Mock 确定性向量，真实 provider 走 `/embeddings`。
- 检索：向量余弦 TopN + 关键词 ILIKE TopN，RRF(k=60) 融合；`public`/`restricted` + 角色 ACL。
- API：文档 CRUD、上传、检索测试、分块预览。

### 3. 智能问数
- 表：`qa_sessions`、`qa_messages`（迁移 0013）。
- 问题分类：命中指标名称/编码 → 指标问答；否则知识库问答。
- 指标问答：解析时间范围/维度 → `build_metric_sql` → `validate_readonly` → Doris；Doris 不可用时返回**明确标注**的演示数据。
- 响应包含：回答文本、口径、SQL、列/行、图表配置、引用、数据来源。
- API：`POST /qa/ask`、`POST /qa/ask/stream`（SSE）、会话列表/详情。

### 4. 前端
- `/ai/qa`：对话、ECharts 图表、SQL 查看、口径与引用卡片、会话切换。
- `/ai/models`：提供商/模型表格、新增提供商、连通性测试、调用日志与用量统计。
- `/ai/knowledge`：文档列表、粘贴/上传、检索测试与引用展示、分块抽屉。

### 5. 验收
- 后端集成测试：网关降级、配额 429、知识入库+混合检索、指标问数（SQL/图表/口径）、知识问答引用。
- 前端 lint/typecheck/vitest/build 全绿。
- 运行手册 `docs/runbooks/m3-verification.md`。

## 风险与说明

- Mock embedding 仅保证确定性，不具备语义相似度；中文召回由关键词通道兜底，真实语义检索需配置 embedding 模型。
- Doris 未启动时指标问答使用演示数据并显式标注 `data_source=demo`，不冒充真实数据。
- 真实模型调用需要提供商密钥；默认种子使用 Mock，验收不依赖外部模型。
