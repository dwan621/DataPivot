import {
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { Avatar, Breadcrumb, Button, Dropdown, Space, Typography } from "antd";
import type { MenuProps } from "antd";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { RoleTag } from "../../components/StatusTag";
import { useAuthStore } from "../../features/auth/authStore";
import { findNavItem } from "../navigation";

const userMenu: MenuProps["items"] = [
  { key: "logout", icon: <LogoutOutlined />, label: "退出登录" },
];

export function Topbar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const { user, logout } = useAuthStore();
  const navigate = useNavigate();
  const location = useLocation();
  const item = findNavItem(location.pathname);

  const breadcrumbItems =
    location.pathname === "/"
      ? [{ title: "首页" }]
      : [
          { title: <Link to="/">首页</Link> },
          ...(item
            ? [{ title: item.group }, { title: item.label }]
            : [{ title: location.pathname }]),
        ];

  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 24px 0 12px",
        height: 64,
      }}
    >
      <Space size={10} align="center">
        <Button
          type="text"
          aria-label={collapsed ? "展开菜单" : "收起菜单"}
          icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
          onClick={onToggle}
        />
        <Breadcrumb items={breadcrumbItems} />
      </Space>
      <Space size={12} align="center">
        {user?.roles.map((role) => (
          <RoleTag key={role} role={role} />
        ))}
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
          <Space style={{ cursor: "pointer" }} size={8}>
            <Avatar size={28} icon={<UserOutlined />} />
            <Typography.Text>{user?.display_name ?? user?.username ?? "未登录"}</Typography.Text>
          </Space>
        </Dropdown>
      </Space>
    </div>
  );
}
