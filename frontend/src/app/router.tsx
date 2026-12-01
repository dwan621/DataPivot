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
      { path: "dev/integration", element: <IntegrationPage /> },
      { path: "dev/warehouse", element: <WarehousePage /> },
      { path: "dev/scheduling", element: page("调度中心") },
      { path: "governance/catalog", element: <CatalogPage /> },
      { path: "governance/quality", element: <QualityPage /> },
      { path: "governance/standards", element: page("数据标准") },
      { path: "assets/metrics", element: <MetricsPage /> },
      { path: "assets/services", element: <ServicesPage /> },
      { path: "assets/dashboard", element: <DashboardPage /> },
      { path: "system/users", element: page("用户与角色") },
      { path: "system/policies", element: page("数据权限") },
      { path: "system/audit", element: page("审计日志") },
      { path: "system/settings", element: page("系统设置") },
    ],
  },
  { path: "*", element: <Navigate to="/" replace /> },
]);

export function AppRouter() {
  return <RouterProvider router={router} />;
}
