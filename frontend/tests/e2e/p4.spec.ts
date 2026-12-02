import { expect, test } from "@playwright/test";

test("P4 demo dashboard and asset surfaces", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("admin");
  await page.getByLabel("密码").fill("123456");
  await page.getByRole("button", { name: /登\s*录/ }).click();
  await expect(page).toHaveURL(/\/assets\/dashboard$/);

  await expect(page.getByRole("main").getByText("最新月合同额", { exact: true })).toBeVisible();
  await expect(page.getByRole("main").getByText("合同额趋势")).toBeVisible();
  await expect(page.getByRole("main").getByText("产值趋势")).toBeVisible();
  await expect(page.locator("main canvas")).toHaveCount(4);

  await page.goto("/assets/metrics");
  await expect(page.getByRole("main").getByText("contract_amount")).toBeVisible();
  await expect(page.getByRole("main").getByText("回款率", { exact: true })).toBeVisible();

  await page.goto("/assets/services");
  await expect(page.getByRole("main").getByText("project_contract_api")).toBeVisible();
  await expect(page.getByRole("main").getByText("project_region_sql_api")).toBeVisible();
  await expect(page.getByRole("main").getByText("API Key")).toBeVisible();
});
