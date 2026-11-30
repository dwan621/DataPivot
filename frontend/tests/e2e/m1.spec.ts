import { expect, test } from "@playwright/test";

test("M1 pages are reachable for ops", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("ops");
  await page.getByLabel("密码").fill("DataPivot@2026");
  await page.getByRole("button", { name: /登\s*录/ }).click();
  await expect(page).toHaveURL(/\/ops$/);

  await page.goto("/dev/integration");
  await expect(page.getByText("数据集成")).toBeVisible();

  await page.goto("/assets/metrics");
  await expect(page.getByText("指标中心")).toBeVisible();

  await page.goto("/governance/catalog");
  await expect(page.getByText("元数据与血缘")).toBeVisible();

  await page.goto("/assets/dashboard");
  await expect(page.getByText("通信工程项目经营")).toBeVisible();
});
