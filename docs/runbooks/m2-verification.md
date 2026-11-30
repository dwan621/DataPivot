# M2 验证记录

- 日期：2026-11-30
- 状态：**M2 Agent 链路代码完成；6 项后端集成测试通过（四类故障场景 + L2 步骤审批恢复 + 记忆证据）；全量后端 83 项通过；UI E2E 待前后端同时运行**

## 已实现

| 计划任务 | 内容 |
|---|---|
| 1 | 告警/事件/事件流/证据模型，四类故障注入，事件 API |
| 2 | 工具注册表、L0/L1/L2 风险策略、证据校验、受控只读 SQL |
| 3 | LangGraph 状态机：triage→取证→诊断→验证→方案→风险评估→等待审批；AgentRun/Step/Trace/SSE |
| 4 | 方案审批、批准/拒绝、执行、验证、复盘、故障记忆；L2 步骤审批批准后从该步骤恢复执行 |
| 5 | 运维驾驶舱、事件中心、事件详情、审批中心、Agent 运行页面 |
| 6 | 四类场景后端 E2E、L2 恢复与记忆检索测试 |

## 验证结果

```text
后端 pytest        test_m2_e2e.py 6 passed（四类故障 + L2 步骤恢复 + 记忆证据）
后端 pytest        test_m2_e2e.py 覆盖：注入 → 诊断 → 方案审批 → L1/L2 执行 → 验证 → 复盘
后端 pytest        全量 83 passed（含 M0/M1/M2/M3）
前端 lint/typecheck/test/build 通过
```

## 未验证 / 阻塞

- UI E2E（`frontend/tests/e2e/m2.spec.ts`）需要 `uvicorn` + Vite 同时运行；当前未启动。
- L1/L2 工具处理器仍为队列桩，真实调度器/Doris 执行属于 M4。
- Agent 预算限制、紧急停止与 Postgres checkpoint 尚未实现。
- 完整基础设施（MySQL/Doris/Redis/MinIO）未启动；MinIO 镜像仍阻塞。

## 启动后执行

```bash
cd backend && uv run uvicorn app.main:app --port 8001
cd frontend && pnpm.cmd dev --host 127.0.0.1
cd frontend && pnpm.cmd exec playwright test --config=tests/playwright.config.ts tests/e2e/m2.spec.ts
```
