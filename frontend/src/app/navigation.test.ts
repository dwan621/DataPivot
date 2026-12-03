import { describe, expect, it } from "vitest";

import type { CurrentUser } from "../api/client";
import { canAccess, NAV_ITEMS } from "./navigation";

const viewer: CurrentUser = {
  id: "viewer-id",
  username: "viewer",
  display_name: "业务用户",
  roles: ["viewer"],
  permissions: ["catalog:read", "metric:read", "dashboard:read"],
  departments: [],
  active_department_id: null,
};

const admin: CurrentUser = {
  id: "admin-id",
  username: "admin",
  display_name: "管理员",
  roles: ["admin"],
  permissions: [],
  departments: [],
  active_department_id: null,
};

function item(path: string) {
  const found = NAV_ITEMS.find((entry) => entry.path === path);
  if (!found) {
    throw new Error(`missing nav item: ${path}`);
  }
  return found;
}

describe("navigation access", () => {
  it("lets admin access system pages", () => {
    expect(canAccess(admin, item("/system/users"))).toBe(true);
  });

  it("hides system pages from business users", () => {
    expect(canAccess(viewer, item("/system/users"))).toBe(false);
  });

  it("lets business users read dashboard and catalog", () => {
    expect(canAccess(viewer, item("/assets/dashboard"))).toBe(true);
    expect(canAccess(viewer, item("/governance/catalog"))).toBe(true);
  });

  it("hides data development pages from business users", () => {
    expect(canAccess(viewer, item("/dev/integration"))).toBe(false);
  });

  it("lets data ops read development pages", () => {
    const ops: CurrentUser = {
      ...viewer,
      roles: ["ops"],
      permissions: ["ops:read"],
    };
    expect(canAccess(ops, item("/dev/integration"))).toBe(true);
  });
});
