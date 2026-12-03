import { Menu } from "antd";
import type { MenuProps } from "antd";
import { useEffect, useMemo, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

import { useAuthStore } from "../../features/auth/authStore";
import { visibleNavGroups } from "../navigation";

export function Sidebar({
  collapsed = false,
  mode = "gov",
}: {
  collapsed?: boolean;
  mode?: "gov" | "admin";
}) {
  const navigate = useNavigate();
  const location = useLocation();
  const user = useAuthStore((state) => state.user);

  const groups = useMemo(() => {
    const visible = visibleNavGroups(user);
    return mode === "admin"
      ? visible.filter((group) => group.key === "system")
      : visible.filter((group) => group.key !== "system");
  }, [user, mode]);
  const groupKeys = useMemo(() => groups.map((group) => group.key), [groups]);
  const [openKeys, setOpenKeys] = useState<string[]>(groupKeys);

  useEffect(() => {
    setOpenKeys((current) => {
      const visible = current.filter((key) => groupKeys.includes(key));
      return visible.length > 0 ? visible : groupKeys;
    });
  }, [groupKeys]);

  const items: MenuProps["items"] = groups.map((group) => ({
    key: group.key,
    icon: group.icon,
    label: group.label,
    children: group.items.map((item) => ({
      key: item.path,
      icon: item.icon,
      label: item.label,
    })),
  }));

  return (
    <Menu
      theme="dark"
      mode="inline"
      items={items}
      selectedKeys={[location.pathname]}
      openKeys={collapsed ? undefined : openKeys}
      onOpenChange={(keys) => setOpenKeys(keys as string[])}
      onClick={({ key }) => navigate(key)}
      style={{ borderInlineEnd: 0, background: "transparent" }}
    />
  );
}
