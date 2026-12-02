import type { ReactNode } from "react";
import { useLocation } from "react-router-dom";

import { useAuthStore } from "../features/auth/authStore";
import { canAccess, findNavItem } from "./navigation";
import { ForbiddenPage } from "./ForbiddenPage";

export function RequireAccess({ children }: { children: ReactNode }) {
  const location = useLocation();
  const user = useAuthStore((state) => state.user);
  const item = findNavItem(location.pathname);
  if (item && !canAccess(user, item)) {
    return <ForbiddenPage />;
  }
  return <>{children}</>;
}
