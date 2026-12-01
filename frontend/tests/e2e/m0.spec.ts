import { expect, test } from "@playwright/test";

test("ops can log in and log out", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("ops");
  await page.getByLabel("密码").fill("123456");
  await page.getByRole("button", { name: /登\s*录/ }).click();

  await expect(page).toHaveURL(/\/assets\/dashboard$/);
  await expect(page.getByRole("main").getByText("通信工程项目经营")).toBeVisible();

  await page.getByText("数据运维工程师").click();
  await page.getByRole("menuitem", { name: "退出登录" }).click();
  await expect(page).toHaveURL(/\/login$/);
});
