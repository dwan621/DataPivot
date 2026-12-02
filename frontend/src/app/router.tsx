import { createBrowserRouter, Navigate, RouterProvider } from "react-router-dom";

import { LoginPage } from "../features/auth/LoginPage";
import { CatalogPage } from "../features/catalog/CatalogPage";
import { DashboardPage } from "../features/dashboard/DashboardPage";
import { IntegrationPage } from "../features/integration/IntegrationPage";
import { MetricsPage } from "../features/metrics/MetricsPage";
import { QualityPage } from "../features/quality/QualityPage";
import { SchedulingPage } from "../features/scheduling/SchedulingPage";
import { ServicesPage } from "../features/services/ServicesPage";
import { StandardsPage } from "../features/standards/StandardsPage";
import { WarehousePage } from "../features/warehouse/WarehousePage";
import { ProtectedRoute } from "../features/auth/ProtectedRoute";
import { useAuthStore } from "../features/auth/authStore";
import { AppLayout } from "./layout/AppLayout";
import { AuditPage } from "../features/system/AuditPage";
import { PoliciesPage } from "../features/system/PoliciesPage";
import { SettingsPage } from "../features/system/SettingsPage";
import { UsersPage } from "../features/system/UsersPage";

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
      { path: "dev/scheduling", element: <SchedulingPage /> },
      { path: "governance/catalog", element: <CatalogPage /> },
      { path: "governance/quality", element: <QualityPage /> },
      { path: "governance/standards", element: <StandardsPage /> },
      { path: "assets/metrics", element: <MetricsPage /> },
      { path: "assets/services", element: <ServicesPage /> },
      { path: "assets/dashboard", element: <DashboardPage /> },
      { path: "system/users", element: <UsersPage /> },
      { path: "system/policies", element: <PoliciesPage /> },
      { path: "system/audit", element: <AuditPage /> },
      { path: "system/settings", element: <SettingsPage /> },
    ],
  },
  { path: "*", element: <Navigate to="/" replace /> },
]);

export function AppRouter() {
  return <RouterProvider router={router} />;
}
