/* eslint-disable react-refresh/only-export-components */
import type { ReactNode } from "react";

import { useAuthStore } from "../features/auth/authStore";

export function useCan(permission?: string, roles?: string[]): boolean {
  const user = useAuthStore((state) => state.user);
  if (!user) {
    return false;
  }
  if (user.roles.includes("admin")) {
    return true;
  }
  if (roles && !roles.some((role) => user.roles.includes(role))) {
    return false;
  }
  if (permission && !user.permissions.includes(permission)) {
    return false;
  }
  return true;
}

export function PermissionGate({
  permission,
  roles,
  fallback = null,
  children,
}: {
  permission?: string;
  roles?: string[];
  fallback?: ReactNode;
  children: ReactNode;
}) {
  const allowed = useCan(permission, roles);
  return <>{allowed ? children : fallback}</>;
}
