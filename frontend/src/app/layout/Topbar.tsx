import { LogoutOutlined, UserOutlined } from "@ant-design/icons";
import { Breadcrumb, Dropdown, Space, Typography } from "antd";
import type { MenuProps } from "antd";
import { useLocation, useNavigate } from "react-router-dom";

import { useAuthStore } from "../../features/auth/authStore";

const userMenu: MenuProps["items"] = [
  { key: "logout", icon: <LogoutOutlined />, label: "退出登录" },
];

export function Topbar() {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 24px",
        height: 64,
      }}
    >
      <Breadcrumb
        items={[
          { title: "DataPivot" },
          { title: location.pathname === "/" ? "首页" : location.pathname },
        ]}
      />
      <Dropdown
        menu={{
          items: userMenu,
          onClick: ({ key }) => {
            if (key === "logout") {
              logout();
              navigate("/login", { replace: true });
            }
          },
        }}
        trigger={["click"]}
      >
        <Space style={{ cursor: "pointer" }}>
          <UserOutlined />
          <Typography.Text>
            {user?.display_name ?? user?.username ?? "未登录"}
          </Typography.Text>
        </Space>
      </Dropdown>
    </div>
  );
}
