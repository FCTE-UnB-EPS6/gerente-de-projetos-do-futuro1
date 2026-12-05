import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.GPF_TEST_URL ?? "http://127.0.0.1:18081";
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined, headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 950 } });
  page.setDefaultTimeout(9000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(base);
  await page.getByRole("navigation", { name: "Navegação principal" })
    .getByRole("link", { name: "Saúde dos projetos" }).click();
  await page.waitForURL("**/saude");
  await page.getByRole("heading", { name: "Saúde dos projetos", exact: true, level: 1 }).waitFor();
  await page.getByText("Dados e métricas carregados", { exact: false }).waitFor();
  assert.equal((await page.locator("#dataset-rows").innerText()).replace(/\D/g, ""), "50000");
  assert.equal((await page.locator("#dataset-anchors").innerText()).replace(/\D/g, ""), "463");
  assert.equal(await page.locator("#models-body tr").count(), 3);
  assert.match(await page.locator("#model-insight").innerText(), /alertas/i);
  const filter = page.locator("#segment-filter");
  await filter.selectOption({ label: "Educação" });
  assert.equal(await page.locator("#segments-body tr").count(), 1);
  assert.match(await page.locator("#segments-body").innerText(), /Educação/);

  const estimate = async () => {
    const reply = page.waitForResponse((r) => r.url().endsWith("/insights/predict") && r.request().method() === "POST");
    await page.getByRole("button", { name: "Estimar no modelo" }).click();
    const response = await reply;
    assert.ok(response.ok());
    await page.locator("#prediction-probability").waitFor();
    return (await response.json()).probability;
  };
  await page.getByRole("button", { name: "Cenário-base" }).click();
  const normal = await estimate();
  await page.getByRole("button", { name: "Pressão em três frentes" }).click();
  const pressure = await estimate();
  assert.ok(pressure > normal);
  await page.locator("#prediction-comparison").waitFor();
  assert.equal(await page.locator("#prediction-contributions li").count(), 7);
  assert.match(await page.locator("#prediction-warnings").innerText(), /Não validada em projetos reais/);
  assert.equal(await page.getByRole("link", { name: "Baixar base CSV" }).getAttribute("href"), "/insights/dataset.csv");
  await page.setViewportSize({ width: 360, height: 800 });
  await page.reload();
  await page.getByText("Dados e métricas carregados", { exact: false }).waitFor();
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  assert.deepEqual(errors, []);
  console.log("Laboratório: base de 50.000, recorte, três modelos, dois cenários reais da API e layout móvel verificados.");
} finally {
  await browser.close();
}
