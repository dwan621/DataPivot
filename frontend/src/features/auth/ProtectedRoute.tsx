import { Spin } from "antd";
import { useEffect, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { useAuthStore } from "./authStore";

export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { user, accessToken, status, loadMe } = useAuthStore();
  const location = useLocation();

  useEffect(() => {
    if (accessToken && !user && status !== "loading") {
      void loadMe();
    }
  }, [accessToken, user, status, loadMe]);

  if (!accessToken) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (!user) {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center" }}>
        <Spin size="large" />
      </div>
    );
  }

  return <>{children}</>;
}
