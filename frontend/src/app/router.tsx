import { createBrowserRouter, Navigate, RouterProvider } from "react-router-dom";

import { LoginPage } from "../features/auth/LoginPage";
import { ProtectedRoute } from "../features/auth/ProtectedRoute";
import { useAuthStore } from "../features/auth/authStore";
import { AppLayout } from "./layout/AppLayout";
import { PlaceholderPage } from "./PlaceholderPage";

function page(title: string, description?: string) {
  return <PlaceholderPage title={title} description={description} />;
}

function RoleHomeRedirect() {
  const user = useAuthStore((state) => state.user);
  if (!user) {
    return null;
  }
  if (user.roles.includes("admin") || user.roles.includes("ops")) {
    return <Navigate to="/ops" replace />;
  }
  if (user.roles.includes("engineer")) {
    return <Navigate to="/dev/integration" replace />;
  }
  return <Navigate to="/assets/dashboard" replace />;
}

const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  {
    path: "/",
    element: (
      <ProtectedRoute>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      { index: true, element: <RoleHomeRedirect /> },
      { path: "ops", element: page("运维驾驶舱", "告警、Agent 运行、待审批与 SLA 概览。") },
      { path: "ops/incidents", element: page("事件中心") },
      { path: "ops/approvals", element: page("审批中心") },
      { path: "ops/agent-runs", element: page("Agent 运行") },
      { path: "dev/integration", element: page("数据集成") },
      { path: "dev/warehouse", element: page("数仓开发") },
      { path: "dev/scheduling", element: page("调度中心") },
      { path: "governance/catalog", element: page("元数据与血缘") },
      { path: "governance/quality", element: page("数据质量") },
      { path: "governance/standards", element: page("数据标准") },
      { path: "assets/metrics", element: page("指标中心") },
      { path: "assets/services", element: page("数据服务") },
      { path: "assets/dashboard", element: page("经营看板") },
      { path: "ai/qa", element: page("智能问数") },
      { path: "ai/models", element: page("模型网关") },
      { path: "ai/knowledge", element: page("知识库") },
      { path: "system/users", element: page("用户与角色") },
      { path: "system/policies", element: page("数据权限") },
      { path: "system/audit", element: page("审计日志") },
      { path: "system/settings", element: page("系统设置") },
      { path: "system/fault-injection", element: page("故障注入") },
    ],
  },
  { path: "*", element: <Navigate to="/" replace /> },
]);

export function AppRouter() {
  return <RouterProvider router={router} />;
}
