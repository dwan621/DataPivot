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

test("whitepaper module pages render for admin", async ({ page }) => {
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

  const pages = [
    ["/metadata", "元模型包、元模型、关系与元数据维护。"],
    ["/design", "主题域、表分层、逻辑/物理模型与数据表。"],
    ["/quality", "规则库、质量任务、质检问题与专项任务。"],
    ["/development", "离线开发、实时开发、资源库与数据探索。"],
    ["/assets", "资产目录、资产发布、权限申请与审核。"],
    ["/services", "接口管理、接口集市、订阅申请、工单审批、应用管理与推送服务。"],
    ["/management", "管理数据源、数据湖与全局配置。"],
  ] as const;

  for (const [path, description] of pages) {
    await page.goto(path);
    await expect(page.getByText(description)).toBeVisible();
  }
});
