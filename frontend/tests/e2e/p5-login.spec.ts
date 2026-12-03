import { expect, test } from "@playwright/test";

test("login with captcha, select department, enter portal and admin", async ({
  page,
}) => {
  await page.goto("/login");

  await page.getByLabel("用户名").fill("admin");
  await page.getByLabel("密码").fill("123456");

  const hint = page.getByText(/测试验证码/);
  await expect(hint).toBeVisible();
  const code = ((await hint.textContent()) ?? "").replace("测试验证码：", "").trim();
  await page.getByPlaceholder("请输入验证码").fill(code);
  await page.getByRole("button", { name: /登\s*录/ }).click();

  await expect(page.getByText("选择登录部门")).toBeVisible();
  const dialog = page.getByRole("dialog");
  await dialog.getByRole("combobox").click();
  await page.getByText("华东大区 (east)").click();
  await page.getByRole("button", { name: "确认登录" }).click();

  await expect(page.getByText("DataPivot 统一入口")).toBeVisible();
  await page.getByText("数据治理实施平台").click();
  await expect(page.getByText("待办、收藏与全库检索的统一入口。")).toBeVisible();

  await page.goto("/admin/departments");
  await expect(page.getByText("维护组织架构树")).toBeVisible();
  await expect(page.getByText("华东大区").first()).toBeVisible();
});
