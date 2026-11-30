import { expect, test } from "@playwright/test";

test("qa answers with citations and AI platform pages load", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("admin");
  await page.getByLabel("密码").fill("DataPivot@2026");
  await page.getByRole("button", { name: /登\s*录/ }).click();
  await expect(page).toHaveURL(/\/ops$/);

  await page.goto("/ai/qa");
  await expect(page.getByRole("main").getByText("智能问数")).toBeVisible();
  await page.getByPlaceholder(/输入业务问题/).fill("数据分级与共享规范是什么？");
  await page.getByRole("button", { name: /提\s*问/ }).click();
  await expect(page.getByText(/根据平台知识库/)).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("知识库引用")).toBeVisible();

  await page.goto("/ai/knowledge");
  await expect(page.getByRole("main").getByText("知识库")).toBeVisible();
  await page.getByPlaceholder(/输入问题测试混合检索/).fill("回款率口径");
  await page.getByRole("button", { name: /检\s*索/ }).click();
  await expect(page.getByText("检索结果")).toBeVisible();

  await page.goto("/ai/models");
  await expect(page.getByRole("main").getByText("模型网关")).toBeVisible();
  await page.getByRole("button", { name: "连通性测试" }).click();
  await expect(page.locator(".ant-message").getByText(/mock-chat/)).toBeVisible();
});
