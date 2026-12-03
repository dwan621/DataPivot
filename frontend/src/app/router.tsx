import { createBrowserRouter, Navigate, RouterProvider } from "react-router-dom";

import { LoginPage } from "../features/auth/LoginPage";
import { RegisterPage } from "../features/auth/RegisterPage";
import { PortalPage } from "../features/portal/PortalPage";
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
import { AppLayout } from "./layout/AppLayout";
import { AuditPage } from "../features/system/AuditPage";
import { PoliciesPage } from "../features/system/PoliciesPage";
import { SettingsPage } from "../features/system/SettingsPage";
import { UsersPage } from "../features/system/UsersPage";
import { DepartmentsPage } from "../features/system/DepartmentsPage";
import { FunctionResourcesPage } from "../features/system/FunctionResourcesPage";
import { RolePermissionsPage } from "../features/system/RolePermissionsPage";
import { WorkbenchPage } from "../features/workbench/WorkbenchPage";
import { WorkflowsPage } from "../features/development/WorkflowsPage";
import { ManagementPage } from "../features/management/ManagementPage";
import { MetadataPage } from "../features/metadata/MetadataPage";
import { DesignPage } from "../features/design/DesignPage";
import { DevelopmentPage } from "../features/development/DevelopmentPage";
import { AssetsPage } from "../features/assets/AssetsPage";

function RoleHomeRedirect() {
  return <Navigate to="/portal" replace />;
}

const router = createBrowserRouter([
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  {
    path: "/portal",
    element: (
      <ProtectedRoute>
        <PortalPage />
      </ProtectedRoute>
    ),
  },
  {
    path: "/",
    element: (
      <ProtectedRoute>
        <AppLayout />
      </ProtectedRoute>
    ),
    children: [
      { index: true, element: <RoleHomeRedirect /> },
      { path: "workbench", element: <WorkbenchPage /> },
      { path: "admin/departments", element: <DepartmentsPage /> },
      { path: "admin/function-resources", element: <FunctionResourcesPage /> },
      { path: "admin/permissions", element: <RolePermissionsPage /> },
      { path: "admin/users", element: <UsersPage /> },
      { path: "development/workflows", element: <WorkflowsPage /> },
      { path: "management", element: <ManagementPage /> },
      { path: "metadata", element: <MetadataPage /> },
      { path: "design", element: <DesignPage /> },
      { path: "development", element: <DevelopmentPage /> },
      { path: "assets", element: <AssetsPage /> },
      { path: "quality", element: <QualityPage /> },
      { path: "services", element: <ServicesPage /> },
      { path: "standards", element: <StandardsPage /> },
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
