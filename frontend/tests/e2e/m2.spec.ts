import { expect, test } from "@playwright/test";

test("ops cockpit injects a fault and shows it", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("ops");
  await page.getByLabel("密码").fill("DataPivot@2026");
  await page.getByRole("button", { name: /登\s*录/ }).click();
  await expect(page).toHaveURL(/\/ops$/);
  await expect(page.getByText("运维驾驶舱")).toBeVisible();

  await page.getByRole("button", { name: "注入故障" }).click();
  await page.getByText("调度任务失败").click();
  await expect(page.getByText("回款采集任务失败")).toBeVisible();
});
