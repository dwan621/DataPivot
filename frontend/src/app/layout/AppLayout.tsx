import { Layout } from "antd";
import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";

import { RequireAccess } from "../RequireAccess";
import { Sidebar } from "./Sidebar";
import { Topbar } from "./Topbar";

const { Sider, Header, Content } = Layout;

export function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const location = useLocation();
  const adminMode =
    location.pathname.startsWith("/admin") || location.pathname.startsWith("/system");

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider
        width={236}
        collapsedWidth={72}
        collapsible
        collapsed={collapsed}
        trigger={null}
        style={{ position: "sticky", top: 0, height: "100vh", overflow: "auto" }}
      >
        <div className="app-brand">
          <span className="app-brand-mark">DP</span>
          {!collapsed ? (
            <span className="app-brand-text">
              {adminMode ? "统一大后台" : "DataPivot"}
            </span>
          ) : null}
        </div>
        <Sidebar collapsed={collapsed} mode={adminMode ? "admin" : "gov"} />
      </Sider>
      <Layout>
        <Header
          style={{
            padding: 0,
            height: 64,
            lineHeight: "64px",
            borderBottom: "1px solid #e5e7eb",
            position: "sticky",
            top: 0,
            zIndex: 10,
          }}
        >
          <Topbar
            collapsed={collapsed}
            onToggle={() => setCollapsed((value) => !value)}
            mode={adminMode ? "admin" : "gov"}
          />
        </Header>
        <Content style={{ padding: "20px 24px 32px" }}>
          <RequireAccess>
            <Outlet />
          </RequireAccess>
        </Content>
      </Layout>
    </Layout>
  );
}
