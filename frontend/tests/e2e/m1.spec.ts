import { expect, test } from "@playwright/test";

const PAGES: [string, RegExp][] = [
  ["/dev/integration", /^数据集成$/],
  ["/dev/warehouse", /^数仓开发$/],
  ["/dev/scheduling", /^调度中心$/],
  ["/governance/catalog", /^元数据与血缘$/],
  ["/governance/quality", /^数据质量$/],
  ["/governance/standards", /^数据标准$/],
  ["/assets/metrics", /^指标中心$/],
  ["/assets/services", /^数据服务$/],
  ["/assets/dashboard", /通信工程项目经营/],
  ["/system/users", /^用户与角色$/],
  ["/system/policies", /^数据权限$/],
  ["/system/audit", /^审计日志$/],
  ["/system/settings", /^系统设置$/],
];

test("M1 pages load for admin", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("admin");
  await page.getByLabel("密码").fill("123456");
  await page.getByRole("button", { name: /登\s*录/ }).click();
  await expect(page).toHaveURL(/\/assets\/dashboard$/);

  for (const [path, title] of PAGES) {
    await page.goto(path);
    await expect(page.getByRole("main").getByText(title)).toBeVisible({
      timeout: 15_000,
    });
  }
});
