# M2 验证记录

- 日期：2026-11-30
- 状态：**M2 后端 Agent 链路代码完成；四类故障场景的后端 E2E 通过（Mock LLM）；UI E2E 待前后端同时运行**

## 已实现

| 计划任务 | 内容 |
|---|---|
| 1 | 告警/事件/事件流/证据模型，四类故障注入，事件 API |
| 2 | 工具注册表、L0/L1/L2 风险策略、证据校验、受控只读 SQL |
| 3 | LangGraph 状态机：triage→取证→诊断→验证→方案→风险评估→等待审批；AgentRun/Step/Trace/SSE |
| 4 | 方案审批、批准/拒绝、执行、验证、复盘、故障记忆 |
| 5 | 运维驾驶舱、事件中心、事件详情、审批中心、Agent 运行页面 |
| 6 | 四类场景后端 E2E |

## 验证结果

```text
后端 pytest        test_m2_e2e.py 4 passed（四类故障场景）
后端 pytest        全量通过（含 M0/M1/M2 单元与集成测试）
前端 lint/typecheck/test/build 通过
```

## 未验证 / 阻塞

- UI E2E（`frontend/tests/e2e/m2.spec.ts`）需要 `uvicorn` + Vite 同时运行；当前未启动。
- 真实模型接入属于 M3 模型网关；M2 使用确定性 Mock LLM。
- L2 步骤审批会暂停运行，步骤级恢复执行在 M2 后续补强。
- 完整基础设施（MySQL/Doris/Redis/MinIO）未启动；MinIO 镜像仍阻塞。

## 启动后执行

```bash
cd backend && uv run uvicorn app.main:app --port 8001
cd frontend && pnpm.cmd dev --host 127.0.0.1
cd frontend && pnpm.cmd exec playwright test --config=tests/playwright.config.ts tests/e2e/m2.spec.ts
```
