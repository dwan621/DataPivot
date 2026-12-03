/* eslint-disable react-refresh/only-export-components */
import {
  ApiOutlined,
  ApartmentOutlined,
  AppstoreOutlined,
  AuditOutlined,
  CloudServerOutlined,
  CodeOutlined,
  DashboardOutlined,
  DatabaseOutlined,
  DeploymentUnitOutlined,
  HomeOutlined,
  LockOutlined,
  PartitionOutlined,
  SafetyCertificateOutlined,
  ScheduleOutlined,
  SettingOutlined,
  TableOutlined,
  TeamOutlined,
} from "@ant-design/icons";
import type { ReactNode } from "react";

import type { CurrentUser } from "../api/client";

export interface NavItem {
  path: string;
  label: string;
  description: string;
  group: string;
  icon: ReactNode;
  /** 仅这些角色可见/可访问；管理员始终放行。 */
  roles?: string[];
  /** 命中任意一个权限码即可见/可访问；管理员始终放行。 */
  permissions?: string[];
}

export interface NavGroup {
  key: string;
  label: string;
  icon: ReactNode;
  items: NavItem[];
}

export const NAV_GROUPS: NavGroup[] = [
  {
    key: "workbench",
    label: "工作台",
    icon: <HomeOutlined />,
    items: [
      {
        path: "/workbench",
        label: "工作台",
        description: "待办、收藏与全库检索。",
        group: "工作台",
        icon: <HomeOutlined />,
      },
    ],
  },
  {
    key: "dev",
    label: "数据开发",
    icon: <CodeOutlined />,
    items: [
      {
        path: "/dev/integration",
        label: "数据集成",
        description: "接入 MySQL 与 CSV/Excel 文件，管理采集任务与运行记录。",
        group: "数据开发",
        icon: <CloudServerOutlined />,
        roles: ["admin", "ops", "engineer"],
      },
      {
        path: "/dev/warehouse",
        label: "数仓开发",
        description: "分层建模、SQL 试跑与 ETL 任务发布。",
        group: "数据开发",
        icon: <DatabaseOutlined />,
        roles: ["admin", "ops", "engineer"],
      },
      {
        path: "/dev/scheduling",
        label: "调度中心",
        description: "查看工作流状态、触发运行与排查失败。",
        group: "数据开发",
        icon: <ScheduleOutlined />,
        roles: ["admin", "ops", "engineer"],
      },
    ],
  },
  {
    key: "governance",
    label: "数据治理",
    icon: <SafetyCertificateOutlined />,
    items: [
      {
        path: "/governance/catalog",
        label: "元数据与血缘",
        description: "搜索表资产、查看字段、血缘与影响分析。",
        group: "数据治理",
        icon: <PartitionOutlined />,
        permissions: ["catalog:read"],
      },
      {
        path: "/governance/quality",
        label: "数据质量",
        description: "配置质量规则、执行巡检并追踪失败趋势。",
        group: "数据治理",
        icon: <SafetyCertificateOutlined />,
        roles: ["admin", "ops", "engineer", "analyst"],
      },
      {
        path: "/governance/standards",
        label: "数据标准",
        description: "维护标准字典与数仓命名规范。",
        group: "数据治理",
        icon: <TableOutlined />,
        roles: ["admin", "ops", "engineer", "analyst"],
      },
    ],
  },
  {
    key: "assets",
    label: "数据资产",
    icon: <AppstoreOutlined />,
    items: [
      {
        path: "/assets",
        label: "资产目录与权限",
        description: "资产目录、资产发布、权限申请与审核。",
        group: "数据资产",
        icon: <AppstoreOutlined />,
        permissions: ["catalog:read"],
      },
      {
        path: "/assets/metrics",
        label: "指标中心",
        description: "定义指标口径、版本、认证与查询预览。",
        group: "数据资产",
        icon: <DeploymentUnitOutlined />,
        permissions: ["metric:read"],
      },
      {
        path: "/assets/services",
        label: "数据服务",
        description: "发布指标/SQL API，管理 Key、调试与调用日志。",
        group: "数据资产",
        icon: <ApiOutlined />,
        permissions: ["metric:read"],
      },
      {
        path: "/assets/dashboard",
        label: "经营看板",
        description: "通信工程项目经营的合同、产值、收入与回款概览。",
        group: "数据资产",
        icon: <DashboardOutlined />,
        permissions: ["dashboard:read", "ops:read"],
      },
    ],
  },
  {
    key: "development",
    label: "数据开发",
    icon: <CodeOutlined />,
    items: [
      {
        path: "/development",
        label: "开发任务与资源",
        description: "离线/实时开发任务、资源库与数据探索。",
        group: "数据开发",
        icon: <CodeOutlined />,
        permissions: ["dev:write"],
      },
    ],
  },
  {
    key: "design",
    label: "规范设计",
    icon: <DatabaseOutlined />,
    items: [
      {
        path: "/design",
        label: "主题域与模型",
        description: "主题域分层/设计、表分层、逻辑/物理模型与数据表。",
        group: "规范设计",
        icon: <DatabaseOutlined />,
        permissions: ["catalog:read"],
      },
    ],
  },
  {
    key: "metadata",
    label: "元数据管理",
    icon: <PartitionOutlined />,
    items: [
      {
        path: "/metadata",
        label: "元模型与元数据",
        description: "维护元模型包、元模型关系与表/字段元数据。",
        group: "元数据管理",
        icon: <PartitionOutlined />,
        permissions: ["catalog:read"],
      },
    ],
  },
  {
    key: "management",
    label: "管理中心",
    icon: <DatabaseOutlined />,
    items: [
      {
        path: "/management",
        label: "数据源与数据湖",
        description: "管理数据源连接、数据湖与全局配置。",
        group: "管理中心",
        icon: <DatabaseOutlined />,
        permissions: ["system:admin"],
      },
    ],
  },
  {
    key: "system",
    label: "系统",
    icon: <SettingOutlined />,
    items: [
      {
        path: "/admin/departments",
        label: "部门管理",
        description: "维护组织架构树与部门层级。",
        group: "系统",
        icon: <ApartmentOutlined />,
        permissions: ["system:admin"],
      },
      {
        path: "/admin/function-resources",
        label: "功能资源配置",
        description: "维护菜单与按钮资源树。",
        group: "系统",
        icon: <AppstoreOutlined />,
        permissions: ["system:admin"],
      },
      {
        path: "/admin/permissions",
        label: "权限管理",
        description: "按角色授权功能资源，多角色取并集。",
        group: "系统",
        icon: <SafetyCertificateOutlined />,
        permissions: ["system:admin"],
      },
      {
        path: "/system/users",
        label: "用户与角色",
        description: "管理账号、角色与权限分配。",
        group: "系统",
        icon: <TeamOutlined />,
        permissions: ["system:admin"],
      },
      {
        path: "/system/policies",
        label: "数据权限",
        description: "配置表/字段级允许、拒绝与脱敏策略。",
        group: "系统",
        icon: <LockOutlined />,
        permissions: ["system:admin"],
      },
      {
        path: "/system/audit",
        label: "审计日志",
        description: "查询用户与系统操作记录并导出。",
        group: "系统",
        icon: <AuditOutlined />,
        permissions: ["system:admin"],
      },
      {
        path: "/system/settings",
        label: "系统设置",
        description: "查看环境信息、运行时参数与依赖健康状态。",
        group: "系统",
        icon: <SettingOutlined />,
        permissions: ["system:admin"],
      },
    ],
  },
];

export const NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((group) => group.items);

export function findNavItem(pathname: string): NavItem | undefined {
  return NAV_ITEMS.find((item) => item.path === pathname);
}

export function canAccess(user: CurrentUser | null, item: NavItem): boolean {
  if (!user) {
    return false;
  }
  if (user.roles.includes("admin")) {
    return true;
  }
  if (item.roles && !item.roles.some((role) => user.roles.includes(role))) {
    return false;
  }
  if (
    item.permissions &&
    !item.permissions.some((permission) => user.permissions.includes(permission))
  ) {
    return false;
  }
  return true;
}

export function visibleNavGroups(user: CurrentUser | null): NavGroup[] {
  return NAV_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => canAccess(user, item)),
  })).filter((group) => group.items.length > 0);
}
