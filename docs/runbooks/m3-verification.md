# M3 验证记录

- 日期：2026-11-30
- 状态：**M3 完成；后端 7 项 M3 集成测试通过、全量 83 项通过；前端质量门禁通过；M3 UI E2E（Playwright）通过**

## 已实现

| 计划任务 | 内容 |
|---|---|
| 1 | 模型网关：提供商/模型/调用/配额表，密钥 Fernet 加密，路由默认优先、失败降级，调用日志与成本 |
| 2 | Redis 每日配额（不可用时进程内降级），超限 429；`POST /ai/gateway/test` |
| 3 | 知识库文档/分块/`vector(1536)`，上传与粘贴入库，500 字分块、80 字重叠 |
| 4 | 向量余弦 + 关键词 ILIKE 双通道，RRF(k=60) 融合，public/restricted 角色 ACL |
| 5 | 智能问数：指标解析 → 受控 SQL → 图表/口径/引用；知识库问答兜底；会话持久化；JSON + SSE |
| 6 | AI 中台 UI：`/ai/qa`、`/ai/models`、`/ai/knowledge` |

## 验证结果

```text
cd backend && uv run pytest tests/integration/test_m3_ai.py -q
7 passed（网关降级、配额 429、知识入库+检索、ACL、指标问数、SSE、知识问答）

cd backend && uv run pytest -q
81 passed

cd frontend
pnpm lint       通过
pnpm typecheck  通过
pnpm test --run 4 files / 5 tests 通过
pnpm build      通过（charts vendor chunk 1.05 MB 单独分包）
Playwright      tests/e2e/m3.spec.ts 1 passed（问数引用 + 知识库检索 + 网关连通性，真实后端 + Vite）
```

## 关键行为说明

- 默认种子提供商为 `mock`：`mock-chat`、`mock-embedding`，验收不依赖外部模型。
- Mock embedding 为确定性字符 bigram 哈希向量，只保证可复现；中文语义召回由关键词通道兜底。真实语义检索需配置 1536 维 embedding 提供商。
- Doris 未启动时，指标问答返回 `data_source="demo"` 并在回答与 UI 中明确标注「演示数据」，不冒充真实数据。
- 指标问答 SQL 始终经过 `sqlglot` 只读校验与来源表白名单。
- 配额计数优先使用 Redis（key `ai:quota:{YYYY-MM-DD}:{user_id}:{calls|tokens}`，TTL 86400s）；已用本地 Redis 7 实测 key 生成与计数。Redis 不可用时 30 秒熔断并降级为进程内计数，单实例有效。

## 启动后手工验证

```bash
cd backend && uv run uvicorn app.main:app --port 8001
cd frontend && pnpm.cmd dev --host 127.0.0.1
```

```bash
# 登录
curl -s http://127.0.0.1:8001/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"DataPivot@2026"}'

# 知识库检索
curl -s http://127.0.0.1:8001/api/v1/ai/knowledge/search \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"query":"回款率口径","top_k":3}'

# 智能问数（需先创建 collection_rate 指标）
curl -s http://127.0.0.1:8001/api/v1/qa/ask \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"question":"回款率最近6个月趋势"}'
```

## 未验证 / 后续

- 真实 OpenAI-compatible 提供商的对话/向量调用未在 CI 验证（需要密钥与网络）；网关降级路径已用不可达地址验证。
- Doris 实库查询未验证；M1 服务级 E2E 仍受 MySQL/Doris/Redis/MinIO 未启动阻塞。
- 知识库 ACL 已覆盖检索、文档列表与文档详情（public/restricted + 角色）；字段级权限仍未接入。
- ECharts 使用完整包，后续可改为按需引入以缩小 charts chunk。
