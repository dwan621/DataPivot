import { Menu } from "antd";
import type { MenuProps } from "antd";
import { useLocation, useNavigate } from "react-router-dom";

const items: MenuProps["items"] = [
  {
    key: "ops-group",
    type: "group",
    label: "运维",
    children: [
      { key: "/ops", label: "运维驾驶舱" },
      { key: "/ops/incidents", label: "事件中心" },
      { key: "/ops/approvals", label: "审批中心" },
      { key: "/ops/agent-runs", label: "Agent 运行" },
    ],
  },
  {
    key: "dev-group",
    type: "group",
    label: "数据开发",
    children: [
      { key: "/dev/integration", label: "数据集成" },
      { key: "/dev/warehouse", label: "数仓开发" },
      { key: "/dev/scheduling", label: "调度中心" },
    ],
  },
  {
    key: "governance-group",
    type: "group",
    label: "数据治理",
    children: [
      { key: "/governance/catalog", label: "元数据与血缘" },
      { key: "/governance/quality", label: "数据质量" },
      { key: "/governance/standards", label: "数据标准" },
    ],
  },
  {
    key: "assets-group",
    type: "group",
    label: "数据资产",
    children: [
      { key: "/assets/metrics", label: "指标中心" },
      { key: "/assets/services", label: "数据服务" },
      { key: "/assets/dashboard", label: "经营看板" },
    ],
  },
  {
    key: "ai-group",
    type: "group",
    label: "AI 中台",
    children: [
      { key: "/ai/qa", label: "智能问数" },
      { key: "/ai/models", label: "模型网关" },
      { key: "/ai/knowledge", label: "知识库" },
    ],
  },
  {
    key: "system-group",
    type: "group",
    label: "系统",
    children: [
      { key: "/system/users", label: "用户与角色" },
      { key: "/system/policies", label: "数据权限" },
      { key: "/system/audit", label: "审计日志" },
      { key: "/system/settings", label: "系统设置" },
      { key: "/system/fault-injection", label: "故障注入" },
    ],
  },
];

export function Sidebar() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <Menu
      theme="dark"
      mode="inline"
      items={items}
      selectedKeys={[location.pathname]}
      onClick={({ key }) => navigate(key)}
      style={{ borderInlineEnd: 0 }}
    />
  );
}
