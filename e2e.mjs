import { chromium } from "playwright-core";
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, readFileSync } from "node:fs";
import assert from "node:assert/strict";
const python = process.env.PYTHON || "python";
const env = {
  ...process.env,
  DATABASE_URL: "sqlite:///e2e-" + Date.now() + ".db",
};
const url = "http://127.0.0.1:8793";
mkdirSync("output/playwright", { recursive: true });
execFileSync(python, ["-m", "alembic", "upgrade", "head"], { env });
const server = spawn(
  python,
  ["-m", "uvicorn", "bench.api:app", "--port", "8793"],
  { env, stdio: "inherit" },
);
let browser;
try {
  for (let i = 0; i < 80; i++) {
    if (server.exitCode !== null) throw Error("Server failed");
    try {
      if ((await fetch(url + "/api/datasets")).ok) break;
    } catch {}
    await new Promise((r) => setTimeout(r, 150));
  }
  browser = await chromium.launch({ channel: process.env.CHANNEL || "msedge" });
  const page = await browser.newPage({
    viewport: { width: 1440, height: 960 },
  });
  page.setDefaultTimeout(10000);
  page.on("pageerror", console.error);
  await page.goto(url);
  const click = (text) => page.getByText(text, { exact: true }).first().click();
  const shot = async (name) => {
    await page.waitForTimeout(1900);
    await page.screenshot({ path: "output/playwright/" + name + ".png" });
  };
  await click("Run benchmark");
  await page.getByText(/completed · 60/).waitFor();
  await page.getByText("P99", { exact: true }).waitFor();
  assert.equal(
    await page.locator("tbody tr").first().locator("td").nth(4).innerText(),
    "30",
  );
  await shot("dashboard");
  await page
    .locator("section")
    .filter({ hasText: "Case results" })
    .locator("summary")
    .first()
    .click();
  await page
    .getByText("1 · extract · Fail", { exact: true })
    .first()
    .scrollIntoViewIfNeeded();
  await page.mouse.wheel(0, 400);
  await shot("case");
  for (const format of ["JSON", "CSV"]) {
    const pending = page.waitForEvent("download");
    await click("Export " + format);
    const content = readFileSync(await (await pending).path(), "utf8");
    if (format === "JSON") {
      const data = JSON.parse(content);
      assert.equal(data.results.length, 60);
      assert(
        data.results.every(
          (r) =>
            r.error === null &&
            r.provider_ms > 0 &&
            r.latency_ms >= r.provider_ms,
        ),
      );
      console.log(
        "Pass counts",
        [0, 1].map(
          (m) => data.results.filter((r) => r.model === m && r.passed).length,
        ),
      );
    } else assert(content.includes("revision,model_config"));
  }
  await page.getByLabel("concurrency").fill("1");
  await click("Run benchmark");
  await click("Cancel");
  await page.getByText(/cancelled ·/).waitFor();
  await page.getByText(/Partial results/).waitFor();
  await click("Import JSON / CSV");
  await page
    .getByLabel("Cases")
    .fill("prompt,metric,expected\nตอบ: ไทย,exact,ไทย");
  await click("Save dataset");
  await page
    .locator("option")
    .filter({ hasText: "Custom dataset" })
    .waitFor({ state: "attached" });
  await click("Run benchmark");
  await page.getByText(/completed · 2 /).waitFor();
  await page.reload();
  await page.getByText(/completed · 2 /).waitFor();
  await page.locator("aside section").last().locator("button").last().click();
  await page.getByText(/completed · 60/).waitFor();
  const revision = await page
    .locator("option")
    .filter({ hasText: "Bilingual 100" })
    .getAttribute("value");
  await page.locator("aside select").first().selectOption(revision);
  await page.getByLabel("concurrency").fill("8");
  await click("Run benchmark");
  await page.getByText(/completed · 200/).waitFor();
  await page.getByText("Passes by category").waitFor();
  assert.equal(
    await page.locator("table").nth(1).locator("tbody tr").count(),
    7,
  );
  const hard = await page
    .locator("option")
    .filter({ hasText: "Hard 100" })
    .getAttribute("value");
  await page.locator("aside select").first().selectOption(hard);
  await click("Run benchmark");
  await page.getByText("Paired language results").waitFor();
  assert.equal(
    await page.locator("table").nth(2).locator("tbody tr").count(),
    10,
  );
  console.log("Browser workflow passed");
} finally {
  await browser?.close();
  server.kill();
}
