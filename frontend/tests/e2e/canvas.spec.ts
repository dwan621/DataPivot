import { expect, test, type Page, type TestInfo } from "@playwright/test";

test.setTimeout(120_000);

async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel("用户名").fill("admin");
  await page.getByLabel("密码").fill("123456");
  const captchaText = page.locator('button[aria-label="刷新验证码"] svg text');
  await expect(captchaText).toBeVisible();
  await page.getByPlaceholder("请输入验证码").fill(((await captchaText.textContent()) ?? "").trim());
  await page.getByRole("button", { name: /登\s*录/ }).click();

  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await dialog.getByRole("combobox").click();
  await page.getByText("华东大区 (east)").click();
  await page.getByRole("button", { name: "确认登录" }).click();
  await expect(page.getByText("DataPivot 统一入口")).toBeVisible();
}

function canvasNode(page: Page, label: string) {
  return page.locator(".react-flow__node").filter({ hasText: label }).first();
}

async function counts(page: Page) {
  return {
    nodes: await page.locator(".react-flow__node").count(),
    edges: await page.locator(".react-flow__edge").count(),
  };
}

async function nodeTransform(page: Page, label: string) {
  return canvasNode(page, label).evaluate((element) => element.style.transform);
}

async function dragNode(page: Page, label: string, dx: number, dy: number) {
  const box = await canvasNode(page, label).boundingBox();
  if (!box) {
    throw new Error(`node not found: ${label}`);
  }
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + dx, box.y + box.height / 2 + dy, {
    steps: 12,
  });
  await page.mouse.up();
  await page.waitForTimeout(300);
}

async function connect(page: Page, fromLabel: string, toLabel: string) {
  const fromBox = await canvasNode(page, fromLabel).boundingBox();
  const toBox = await canvasNode(page, toLabel).boundingBox();
  if (!fromBox || !toBox) {
    throw new Error("node box missing");
  }
  await page.mouse.move(fromBox.x + fromBox.width / 2, fromBox.y + fromBox.height);
  await page.mouse.down();
  await page.mouse.move(toBox.x + toBox.width / 2, toBox.y, { steps: 15 });
  await page.mouse.up();
  await page.waitForTimeout(400);
}

async function snapshot(page: Page, testInfo: TestInfo, name: string) {
  await testInfo.attach(name, {
    body: await page.screenshot({ fullPage: true }),
    contentType: "image/png",
  });
}

async function saveWorkflow(page: Page) {
  await page.getByRole("button", { name: /save 保存/i }).click();
  await expect(page.getByText("工作流已保存")).toBeVisible();
}

async function openWorkflow(page: Page, name: string) {
  await page.locator(".ant-table-row").filter({ hasText: name }).first().click();
  await expect(page.getByText(`画布 · ${name}`)).toBeVisible();
  await page.waitForTimeout(600);
}

test("工作流画布支持新增、拖拽、连线、配置、删除并持久化", async ({
  page,
  request,
}, testInfo) => {
  const stamp = Date.now().toString().slice(-6);
  const name = `画布验证-${stamp}`;
  const code = `wf_canvas_${stamp}`;
  let workflowId: string | null = null;

  try {
    await login(page);
    await page.goto("/development/workflows");

    const createResponse = page.waitForResponse(
      (response) =>
        response.url().includes("/api/v1/workflows") &&
        response.request().method() === "POST",
    );
    await page.getByRole("button", { name: /新建工作流/ }).click();
    await page.getByLabel("名称").fill(name);
    await page.getByLabel("编码").fill(code);
    await page.getByRole("button", { name: /确\s*定/ }).click();
    workflowId = (await (await createResponse).json()).id;
    await expect(page.getByText(`画布 · ${name}`)).toBeVisible();

    // 新增节点后必须仍位于画布可视区域内。
    await page.getByRole("button", { name: /数据同步/ }).click();
    await page.getByRole("button", { name: /SQL 脚本/ }).click();
    await page.waitForTimeout(500);
    expect(await counts(page)).toEqual({ nodes: 3, edges: 0 });
    const canvasBox = await page.locator(".react-flow").first().boundingBox();
    for (const label of ["开始", "数据同步", "SQL 脚本"]) {
      const nodeBox = await canvasNode(page, label).boundingBox();
      expect(nodeBox, `${label} should be rendered`).not.toBeNull();
      expect(nodeBox!.x).toBeGreaterThanOrEqual(canvasBox!.x);
      expect(nodeBox!.y).toBeGreaterThanOrEqual(canvasBox!.y);
      expect(nodeBox!.x + nodeBox!.width).toBeLessThanOrEqual(canvasBox!.x + canvasBox!.width);
      expect(nodeBox!.y + nodeBox!.height).toBeLessThanOrEqual(canvasBox!.y + canvasBox!.height);
    }
    await snapshot(page, testInfo, "01-nodes-added");

    // 拖动节点，位置应变化。
    const beforeDrag = await nodeTransform(page, "数据同步");
    await dragNode(page, "数据同步", 60, 70);
    await page.keyboard.press("Escape");
    const afterDrag = await nodeTransform(page, "数据同步");
    expect(afterDrag).not.toBe(beforeDrag);
    await snapshot(page, testInfo, "02-node-dragged");

    // 连线并校验。
    await connect(page, "数据同步", "SQL 脚本");
    expect(await counts(page)).toEqual({ nodes: 3, edges: 1 });
    await snapshot(page, testInfo, "03-edge-connected");

    // 节点配置。
    await canvasNode(page, "SQL 脚本").click();
    await expect(page.getByText("节点配置")).toBeVisible();
    await page.getByLabel("节点名称").fill("SQL 脚本A");
    await page.locator(".ant-drawer").getByRole("button", { name: /保\s*存/ }).click();
    await expect(canvasNode(page, "SQL 脚本A")).toBeVisible();
    await snapshot(page, testInfo, "04-node-configured");

    // 保存并刷新，节点、位置、连线、名称都应持久化。
    await saveWorkflow(page);
    await page.reload();
    await openWorkflow(page, name);
    expect(await counts(page)).toEqual({ nodes: 3, edges: 1 });
    await expect(canvasNode(page, "SQL 脚本A")).toBeVisible();
    expect(await nodeTransform(page, "数据同步")).toBe(afterDrag);
    await snapshot(page, testInfo, "05-after-reload");

    // 删除连线并持久化。
    await page.locator(".react-flow__edge").first().click({ force: true });
    await page.keyboard.press("Backspace");
    expect(await counts(page)).toEqual({ nodes: 3, edges: 0 });
    await saveWorkflow(page);
    await page.reload();
    await openWorkflow(page, name);
    expect(await counts(page)).toEqual({ nodes: 3, edges: 0 });
    await snapshot(page, testInfo, "06-edge-deleted");

    // 重新连线后删除节点，关联边应自动清理并可保存。
    await connect(page, "数据同步", "SQL 脚本A");
    expect(await counts(page)).toEqual({ nodes: 3, edges: 1 });
    await canvasNode(page, "SQL 脚本A").click();
    await page.keyboard.press("Escape");
    await page.keyboard.press("Backspace");
    expect(await counts(page)).toEqual({ nodes: 2, edges: 0 });
    await saveWorkflow(page);
    await page.reload();
    await openWorkflow(page, name);
    expect(await counts(page)).toEqual({ nodes: 2, edges: 0 });
    await snapshot(page, testInfo, "07-node-deleted");
  } finally {
    if (workflowId) {
      const token = await page.evaluate(() => {
        const raw = localStorage.getItem("datapivot.tokens");
        return raw ? (JSON.parse(raw) as { access_token?: string }).access_token : undefined;
      });
      if (token) {
        await request.delete(`/api/v1/workflows/${workflowId}`, {
          headers: { Authorization: `Bearer ${token}` },
        });
      }
    }
  }
});
