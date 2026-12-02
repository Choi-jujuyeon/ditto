const { before, after, test } = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright-core");

let browser;
const servers = {};
const urls = {};
before(async () => {
  const { createServer } = await import("vite");
  for (const app of ["user", "admin"]) {
    const root = path.resolve(__dirname, "..", app);
    const server = await createServer({ root, configFile: path.join(root, "vite.config.ts"),
      logLevel: "error", server: { host: "127.0.0.1", port: 0, hmr: false } });
    servers[app] = server;
    await server.listen();
    urls[app] = "http://127.0.0.1:" + server.httpServer.address().port;
  }
  browser = await chromium.launch({ channel: "chrome", headless: true });
});
after(async () => {
  await browser?.close();
  await Promise.all(Object.values(servers).map(server => server.close()));
});

const products = ["Lotus", "Meadow", "Ocean", "Mint"].map((name, index) => ({
  id: "product-" + index, brand: "Fixture", name, category: "MOISTURIZER", dataLabel: "REAL",
  fullIngredients: "Water, Glycerin, Ethanol", keyIngredients: [], priceUsd: 10,
}));
const history = products.slice(0, 2).map((product, index) => ({
  id: "history-" + index, kind: "PRODUCT", product,
  result: { suggestion: "HOLD", dimensions: [], regretRisks: [], alternatives: [] },
}));
const share = { name: "panthenol", count: 7, share: 37 };
const overview = { twins: { real: 19, sample: 0 }, criteria: 7, products: 4, ingredients: 1,
  prefer: [share], avoid: [], bySkinType: [{ skinType: "normal", twins: 19, prefer: [share] }], ideas: [] };
async function fixture(t, app = "user") {
  const context = await browser.newContext({ locale: "ko-KR", viewport: { width: 1536, height: 864 } });
  t.after(() => context.close());
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  page.setDefaultNavigationTimeout(45000);
  const writes = [], reads = [];
  let account = "A";
  const me = () => ({ id: account, displayName: account, twinStatus: null, isDemo: false });
  await page.route("**/api/v1/**", async route => {
    const req = route.request();
    const endpoint = new URL(req.url()).pathname.slice("/api/v1".length);
    let result;
    if (req.method() === "POST") {
      writes.push({ endpoint, body: req.postDataJSON() });
      if (endpoint === "/auth/login") {
        account = req.postDataJSON().email.split("@")[0];
        result = { token: "fixture-session-" + account, user: me() };
      } else result = {};
    } else {
      reads.push(endpoint);
      const data = { "/auth/config": {}, "/me": me(), "/admin/me": { id: "team", brand: "Fixture" },
        "/products": { items: products, total: products.length },
        "/products/brands": { items: [{ name: "Fixture", count: products.length }], total: 1 },
        "/twin": { id: "twin", criteria: [], summary: "" },
        "/routine": { items: [] }, "/twin/tests": { items: history }, "/admin/ditto/overview": overview };
      result = data[endpoint] ?? products.find(p => endpoint === "/products/" + p.id)
        ?? history.find(h => endpoint === "/twin/tests/" + h.id);
    }
    await route.fulfill({ status: result === undefined ? 404 : 200, json: result ?? {} });
  });
  const url = urls[app] + (app === "admin" ? "/admin" : "");
  await page.goto(url + "/login");
  if (app === "user") await signIn(page, "A");
  else await page.evaluate(() => sessionStorage.setItem("tt_admin_token", "fixture-admin"));
  return { page, url, writes, reads };
}
async function signIn(page, account) {
  await page.locator("#em").fill(account + "@example.test");
  await page.locator("#pw").fill("fixture-only");
  await page.locator("#pw").press("Enter");
  await page.waitForURL("**/onboarding");
}
async function add(page, productIndex) {
  await page.locator("#ps").click();
  await page.locator('[data-add="' + productIndex + '"]').click();
  await page.locator('[data-card="product-' + productIndex + '"]').waitFor();
}
const language = (page, locale) => page.locator('.ditto-language-switch [lang="' + locale + '"]').click();

test("English onboarding filters send the selected category and brand to product search", async t => {
  const { page, url } = await fixture(t);
  await page.goto(url + "/onboarding/good");
  await language(page, "en");
  await page.locator("#ps").click();
  const category = page.getByRole("combobox", { name: "Category", exact: true });
  const brand = page.getByRole("combobox", { name: "Brand", exact: true });
  await category.selectOption("MOISTURIZER");
  const filtered = page.waitForRequest(req => {
    const target = new URL(req.url());
    return target.pathname.endsWith("/products") && target.searchParams.get("category") === "MOISTURIZER" &&
      target.searchParams.get("brand") === "Fixture";
  });
  await brand.selectOption("Fixture");
  await filtered;
  await page.locator('[data-add="0"]').waitFor();
});

test("logging out discards the private onboarding draft before another user can view or submit it", async t => {
  const { page, url, writes } = await fixture(t);
  await page.goto(url + "/onboarding/good");
  await add(page, 0);
  await page.locator('[aria-haspopup="dialog"]').click();
  await page.getByRole("dialog").getByRole("button", { name: "로그아웃" }).click();
  await page.waitForURL("**/login");
  await signIn(page, "B");
  await page.goto(url + "/onboarding/good");
  await page.locator("#ps").waitFor();
  assert.equal(await page.locator("[data-card]").count(), 0);
  await page.goto(url + "/onboarding/concern");
  await page.locator('a[href="/onboarding/done"]').click();
  assert.equal(writes.filter(w => w.endpoint === "/twin/bootstrap").length, 0);
});

test("reaction buttons and submitted reactions survive language changes and adding/removing products", async t => {
  const { page, url, writes } = await fixture(t);
  await page.goto(url + "/onboarding/good");
  await add(page, 0);
  await page.goto(url + "/onboarding/bad");
  await add(page, 1);
  const selected = page.locator('[data-reaction][aria-pressed="true"]');
  assert.equal(await selected.count(), 0);
  await page.locator('[data-reaction="트러블"]').click();
  await add(page, 2);
  await page.locator('[data-card="product-2"] button[aria-label]').first().click();
  for (const locale of ["en", "ko"]) {
    await language(page, locale);
    assert.deepEqual(await selected.evaluateAll(bs => bs.map(b => b.dataset.reaction)), ["트러블"]);
  }
  await page.goto(url + "/onboarding/concern");
  await page.locator('a[href="/onboarding/done"]').click();
  await page.waitForURL("**/onboarding/done");
  const payload = writes.find(w => w.endpoint === "/twin/bootstrap").body;
  assert.deepEqual(payload.likedProductIds, ["product-0"]);
  assert.match(payload.freeText, /Meadow \(트러블\)/);
  assert.doesNotMatch(payload.freeText, /따가웠어요|붉어졌어요|Ocean/);
});

test("expired sessions and unowned legacy drafts cannot populate a new account", async t => {
  const { page, url } = await fixture(t);
  await page.goto(url + "/onboarding/good");
  await add(page, 1);
  await page.route("**/api/v1/products?**", route => route.fulfill({ status: 401, json: {} }));
  await page.locator("#ps").click();
  await page.waitForURL("**/login");
  assert.equal(await page.evaluate(() => sessionStorage.getItem("ditto.onb")), null);
  await page.evaluate(() => sessionStorage.setItem("ditto.onb", JSON.stringify({
    good: [{ id: "legacy-product", name: "Older account" }], bad: [],
  })));
  await signIn(page, "B");
  await page.goto(url + "/onboarding/good");
  await page.locator("#ps").waitFor();
  assert.equal(await page.locator("[data-card]").count(), 0);
  assert.equal(await page.evaluate(() => sessionStorage.getItem("ditto.onb")), null);
});

test("analyzing renders actual product counts in both languages for zero, one and four entries", async t => {
  const { page, url } = await fixture(t);
  for (const count of [0, 1, 4]) {
    if (count) {
      await page.goto(url + "/onboarding/good");
      if (count === 1) await add(page, 0);
      else {
        await add(page, 1);
        await add(page, 2);
        await page.goto(url + "/onboarding/bad");
        await add(page, 3);
      }
    }
    await page.goto(url + "/onboarding/analyzing");
    const korean = "제품 " + count + "개의 전성분을 불러왔어요";
    await page.getByText(korean, { exact: true }).waitFor();
    await language(page, "en");
    await page.getByText(new RegExp("Loaded ingredient lists for " + count + " products?$")).waitFor();
    await language(page, "ko");
    await page.getByText(korean, { exact: true }).waitFor();
  }
});

test("dry-skin verdicts keep their ingredient order, grades and counts when switching language", async t => {
  const { page, url } = await fixture(t);
  await page.goto(url + "/ingredients");
  await page.getByRole("button", { name: "건성", exact: true }).click();
  for (const locale of ["ko", "en", "ko"]) {
    await language(page, locale);
    const selected = page.getByRole("button", { name: locale === "ko" ? "건성" : "Dry", exact: true, pressed: true });
    await selected.waitFor();
    const grid = page.locator('[data-dyn="table"] > div');
    await page.waitForFunction(() => document.querySelector('[data-dyn="table"] > div')?.children.length >= 16);
    const labels = await grid.locator(":scope > div").allTextContents();
    assert.deepEqual([labels[4], labels[8], labels[12]], locale === "ko" ? ["정제수", "글리세린", "에탄올"] : ["Water", "Glycerin", "Ethanol"]);
    assert.match(labels[14], locale === "ko" ? /주의/ : /caution|watch|drying/i);
    const counts = await page.locator('[data-dyn="summary"] > div > div:nth-child(2)').allTextContents();
    assert.deepEqual(counts.map(s => parseInt(s, 10)), [3, 1, 1, 1]);
  }
});

test("ingredient search changes the named product and the ingredients it analyzes", async t => {
  const { page, url } = await fixture(t);
  const serum = { ...products[2], category: "SERUM", brand: "Ocean Lab",
    name: "Ocean Barrier Repair Serum · 40 mL (2023)", fullIngredients: "Water, Panthenol" };
  const cream = { ...products[3], brand: "Mint Lab",
    name: "Mint Clear Cream · 50 mL", fullIngredients: "Water, Niacinamide" };
  const choices = [serum, cream];
  await page.route(target => target.pathname.endsWith("/api/v1/products"), async route => {
    const params = new URL(route.request().url()).searchParams;
    const term = (params.get("q") ?? "").toLowerCase();
    const category = params.get("category");
    const items = choices.filter(product => (!category || product.category === category) &&
      [product.name, product.brand].some(text => text.toLowerCase().includes(term)));
    await route.fulfill({ json: { items, total: items.length } });
  });
  for (const product of choices) {
    await page.route("**/api/v1/products/" + product.id, route => route.fulfill({ json: product }));
  }
  const saved = { mode: "layer", A: products[0].id, B: products[1].id };
  await page.evaluate(value => localStorage.setItem("ditto.pick", JSON.stringify(value)), saved);
  await page.goto(url + "/ingredients");
  const search = page.getByRole("searchbox", { name: "분석할 제품 검색" });
  const name = page.locator("#ingredient-product-name");
  const table = page.locator('[data-dyn="table"]');
  await page.getByRole("heading", { name: products[1].name, exact: true }).waitFor();

  const request = page.waitForRequest(req => {
    const target = new URL(req.url());
    return target.pathname.endsWith("/products") && target.searchParams.get("category") === "SERUM" &&
      target.searchParams.get("q") === "Ocean";
  });
  await search.fill("Ocean 세럼");
  await request;
  await page.getByRole("button", { name: /Ocean Barrier Repair Serum/ }).click();
  await page.waitForURL("**/ingredients?productId=" + serum.id);
  await table.getByText("판테놀", { exact: true }).waitFor();
  assert.equal(await name.textContent(), serum.name);

  await search.fill("No such brand");
  await page.getByText("찾는 제품이 없어요. 다른 이름으로 검색해 보세요.").waitFor();
  assert.equal(await name.textContent(), serum.name);
  await search.fill("Mint Lab");
  await page.getByRole("button", { name: /Mint Clear Cream/ }).click();
  await table.getByText("나이아신아마이드", { exact: true }).waitFor();
  assert.equal(await name.textContent(), cream.name);
  assert.equal(await table.getByText("판테놀", { exact: true }).count(), 0);
  await page.goBack();
  await table.getByText("판테놀", { exact: true }).waitFor();
  assert.equal(await name.textContent(), serum.name);
  assert.deepEqual(await page.evaluate(() => JSON.parse(localStorage.getItem("ditto.pick"))), saved);
  await language(page, "en");
  await page.getByRole("searchbox", { name: "Search products to analyze" }).waitFor();
  await table.getByText("Panthenol", { exact: true }).waitFor();
  assert.equal(await name.textContent(), serum.name);

  await page.goto(url + "/ingredients?productId=unknown");
  await page.getByRole("alert").getByText("We couldn’t load this product’s ingredients.").waitFor();
  assert.equal(await name.count(), 0);
  await page.getByRole("searchbox", { name: "Search products to analyze" }).fill("Mint");
  await page.getByRole("button", { name: /Mint Clear Cream/ }).click();
  await table.getByText("Niacinamide", { exact: true }).waitFor();
});

test("Twin home removes the product-add button and history and Pick shares the header", async t => {
  const { page, url, reads } = await fixture(t);
  await page.goto(url + "/twin");
  await page.getByText("내 제품", { exact: true }).waitFor();
  assert.equal(await page.getByText("+ 제품 추가", { exact: true }).count(), 0);
  assert.equal(await page.getByText("최근 발라 본 기록", { exact: true }).count(), 0);
  assert.equal(await page.locator("#ask").count(), 0);
  assert.ok(!reads.includes("/twin/tests"));

  const header = page.locator(".ditto-header");
  const brand = header.getByRole("link", { name: "Ditto", exact: true });
  const navigation = header.getByRole("navigation");
  const { x, height } = await brand.boundingBox();
  const headerHeight = (await header.boundingBox()).height;
  await navigation.getByRole("link", { name: "추천", exact: true }).click();
  await page.waitForURL("**/pick");
  await navigation.locator('a[href="/pick"][aria-current="page"]').waitFor();
  await page.waitForFunction(() => document.documentElement.hasAttribute("data-ditto-fit"));
  assert.ok(Math.abs((await brand.boundingBox()).x - x) <= 1);
  assert.ok(Math.abs((await brand.boundingBox()).height - height) <= 1);
  assert.ok(Math.abs((await header.boundingBox()).height - headerHeight) <= 1);
  const account = header.getByRole("button", { name: "A의 Twin", exact: true });
  await account.press("Space");
  await page.getByRole("dialog").waitFor();
  await page.keyboard.press("Escape");
  await page.getByRole("dialog").waitFor({ state: "hidden" });
  await page.setViewportSize({ width: 375, height: 760 });
  await page.waitForFunction(() => !document.documentElement.hasAttribute("data-ditto-fit"));
  await navigation.getByRole("link", { name: "성분 분석", exact: true }).waitFor();
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 375);
  assert.ok(await page.locator("#pick-question").isVisible());
});

test("both historical report links read the selected ID without creating any tests", async t => {
  const { page, url, reads, writes } = await fixture(t);
  for (const [locale, index] of [["ko", 0], ["en", 1]]) {
    await page.goto(url + "/report");
    await language(page, locale);
    const link = page.getByRole("link", { name: locale === "ko" ? "보기" : "View", exact: true }).nth(index);
    await link.locator("..").getByText(products[index].name, { exact: true }).waitFor();
    await link.click();
    await page.waitForURL("**/test/history-" + index);
    await page.getByRole("heading", { name: new RegExp(products[index].name) }).waitFor();
    assert.ok(reads.includes("/twin/tests/history-" + index));
  }
  assert.equal(writes.filter(w => w.endpoint === "/twin/tests").length, 0);
});

test("the trend table uses the same real ingredient, skin and share for text, tooltip and accessible name", async t => {
  const { page, url } = await fixture(t, "admin");
  await page.goto(url + "/");
  for (const locale of ["ko", "en"]) {
    await language(page, locale);
    const cell = page.getByRole("cell", { name: locale === "ko" ? /중성.*판테놀.*37%/ : /normal.*panthenol.*37%/i });
    await cell.waitFor();
    assert.equal(await cell.getAttribute("title"), await cell.getAttribute("aria-label"));
    assert.equal((await cell.textContent()).trim(), "37%");
    assert.equal(await page.getByRole("cell").count(), 1);
  }
});

test("CMO steps omit the Twin response buttons and keep the revision request in Step 4", async t => {
  const { page, url } = await fixture(t, "admin");
  const id = "layout-check";
  const result = { evaluated: 4, bySkinType: [{ skinType: "dry", evaluated: 4, low: 1 }], reasons: [],
    verdicts: [{ level: "HIGH", share: 0.75 }, { level: "LOW", share: 0.25 }] };
  const launch = { id, status: "WAITING_CONFIRM", decisions: [{}, {}], allowedActions: ["APPROVE", "REJECT"],
    plan: { trendItems: [] }, result, revisedResult: result, proposal: { changes: [], explanation: "Fixture revision" },
    survey: { responses: [{}] }, revisedSurvey: { responses: [{}] } };
  await page.route("**/api/v1/admin/launch-tests/" + id, route => route.fulfill({ json: launch }));
  await page.route("**/api/v1/admin/launch-tests/" + id + "/decision", route => route.fulfill({ json: launch }));
  await page.evaluate(id => sessionStorage.setItem("ditto.launch", id), id);

  await page.goto(url + "/test/3");
  await page.getByRole("heading", { name: "대상 Twin 4명을 이렇게 평가했어요." }).waitFor();
  assert.equal(await page.getByRole("button", { name: /Twin별 응답 보기/ }).count(), 0);
  await page.locator('a[href$="/test/4"]').click();
  await page.getByRole("heading", { name: "제안대로 고치니 평가가 이렇게 달라졌어요." }).waitFor();
  assert.equal(await page.getByRole("button", { name: /Twin별 응답 보기/ }).count(), 0);

  await language(page, "en");
  const revision = page.getByRole("button", { name: "Get another revision", exact: true });
  await revision.waitFor();
  assert.equal(await page.getByRole("button", { name: /View responses by Twin/ }).count(), 0);
  assert.equal(await revision.evaluate(button => getComputedStyle(button).position), "static");
  await revision.click();
  const dialog = page.getByRole("dialog", { name: "Get another revision" });
  const submit = dialog.getByRole("button", { name: "Reject and request another revision" });
  assert.ok(await submit.isDisabled());
  await dialog.getByRole("textbox").fill("  Adjust the fragrance  ");
  const decided = page.waitForResponse(response => response.url().endsWith("/" + id + "/decision") && response.ok());
  await submit.click();
  assert.deepEqual((await decided).request().postDataJSON(),
    { expectedVersion: 2, stage: "CONFIRM", action: "REJECT", note: "Adjust the fragrance" });
});

test("both language controls stay visible and touch-sized on narrow screens while scrolling", async t => {
  const { page, url } = await fixture(t);
  await page.goto(url + "/onboarding/good");
  for (const width of [360, 375, 430]) {
    await page.setViewportSize({ width, height: 760 });
    await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    for (const locale of ["en", "ko"]) {
      const button = page.locator('.ditto-language-switch [lang="' + locale + '"]');
      const box = await button.boundingBox();
      assert.ok(box.height >= 44 && box.width >= 44 && box.y >= 0 && box.y + box.height <= 760,
        width + "px viewport, " + JSON.stringify(box));
      await button.click();
      assert.equal(await button.getAttribute("aria-pressed"), "true");
    }
  }
  await page.route("**/api/v1/twin/tests/history-0", route => route.fulfill({ json: {
    ...history[0], result: { ...history[0].result,
      regretRisks: Array.from({ length: 60 }, (_, i) => "Saved note " + (i + 1)) },
  } }));
  await page.goto(url + "/test/history-0");
  await page.getByText("Saved note 60").waitFor({ state: "attached" });
  await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
  assert.ok(await page.evaluate(() => window.scrollY > 100));
  const switchBox = await page.locator(".ditto-language-bar").boundingBox();
  assert.equal(switchBox.y, 0);
  await language(page, "en");
  assert.equal(await page.locator('html').getAttribute("lang"), "en");
});

test("English onboarding photo search returns selectable catalog matches", async t => {
  const { page, url } = await fixture(t);
  await page.goto(url + "/onboarding/good");
  await language(page, "en");
  await page.route("**/api/v1/products/identify", async route => {
    assert.equal(route.request().headers()["accept-language"], "en");
    assert.equal(route.request().postDataJSON().mimeType, "image/jpeg");
    await route.fulfill({ json: { read: { brand: "Fixture", name: "Lotus" }, candidates: [products[0]] } });
  });
  const chooser = page.waitForEvent("filechooser");
  await page.locator("button[data-photo]").click();
  await (await chooser).setFiles({ name: "fixture.png", mimeType: "image/png",
    buffer: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jWZkAAAAASUVORK5CYII=", "base64") });
  await page.getByText(/Name read from the photo: Fixture Lotus/).waitFor();
  assert.equal(await page.locator("[data-card]").count(), 0);
  await page.locator("[data-add]").click();
  await page.locator('[data-card="product-0"]').waitFor();
});
