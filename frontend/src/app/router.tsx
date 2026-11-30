import { createBrowserRouter, Navigate, RouterProvider } from "react-router-dom";

import { LoginPage } from "../features/auth/LoginPage";
import { CatalogPage } from "../features/catalog/CatalogPage";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { IntegrationPage } from "../features/integration/IntegrationPage";
import { MetricsPage } from "../features/metrics/MetricsPage";
import { QualityPage } from "../features/quality/QualityPage";
import { ServicesPage } from "../features/services/ServicesPage";
import { WarehousePage } from "../features/warehouse/WarehousePage";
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
      { path: "dev/integration", element: <IntegrationPage /> },
      { path: "dev/warehouse", element: <WarehousePage /> },
      { path: "dev/scheduling", element: page("调度中心") },
      { path: "governance/catalog", element: <CatalogPage /> },
      { path: "governance/quality", element: <QualityPage /> },
      { path: "governance/standards", element: page("数据标准") },
      { path: "assets/metrics", element: <MetricsPage /> },
      { path: "assets/services", element: <ServicesPage /> },
      { path: "assets/dashboard", element: <DashboardPage /> },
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
