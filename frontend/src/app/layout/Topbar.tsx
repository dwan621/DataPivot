import {
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
  SwapOutlined,
  UserOutlined,
} from "@ant-design/icons";
import {
  Avatar,
  Breadcrumb,
  Button,
  Dropdown,
  Select,
  Space,
  Tag,
  Typography,
  message,
} from "antd";
import type { MenuProps } from "antd";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { useRefreshAll } from "../../api/hooks";
import { RoleTag } from "../../components/StatusTag";
import { useAuthStore } from "../../features/auth/authStore";
import { findNavItem } from "../navigation";

const userMenu: MenuProps["items"] = [
  { key: "logout", icon: <LogoutOutlined />, label: "退出登录" },
];

export function Topbar({
  collapsed,
  onToggle,
  mode = "gov",
}: {
  collapsed: boolean;
  onToggle: () => void;
  mode?: "gov" | "admin";
}) {
  const { user, logout, switchDepartment } = useAuthStore();
  const refreshAll = useRefreshAll();
  const navigate = useNavigate();
  const location = useLocation();
  const item = findNavItem(location.pathname);
  const isAdmin = mode === "admin";
  const activeDepartment = user?.departments.find(
    (department) => department.id === user.active_department_id,
  );

  const breadcrumbItems =
    location.pathname === "/portal"
      ? [{ title: "统一入口" }]
      : [
          { title: <Link to="/portal">统一入口</Link> },
          { title: isAdmin ? "统一大后台" : "数据治理实施平台" },
          ...(item
            ? [{ title: item.group }, { title: item.label }]
            : [{ title: location.pathname }]),
        ];

  const changeDepartment = async (departmentId: string) => {
    try {
      await switchDepartment(departmentId);
      await refreshAll();
      message.success("部门已切换");
    } catch (error) {
      message.error(error instanceof Error ? error.message : "切换部门失败");
    }
  };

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
        {user && user.departments.length > 1 ? (
          <Select
            size="small"
            style={{ width: 150 }}
            value={user.active_department_id ?? undefined}
            onChange={(value) => void changeDepartment(value)}
            options={user.departments.map((department) => ({
              value: department.id,
              label: department.name,
            }))}
          />
        ) : activeDepartment ? (
          <Tag>{activeDepartment.name}</Tag>
        ) : null}
        <Button
          type="link"
          size="small"
          icon={<SwapOutlined />}
          onClick={() => navigate("/portal")}
        >
          {isAdmin ? "返回统一入口" : "切换产品"}
        </Button>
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
