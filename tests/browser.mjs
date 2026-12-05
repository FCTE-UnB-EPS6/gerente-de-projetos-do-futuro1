import assert from "node:assert/strict";
import { chromium } from "playwright";

const base = process.env.GPF_TEST_URL ?? "http://127.0.0.1:18081";
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH || undefined,
  headless: true,
});
try {
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  page.setDefaultTimeout(8000);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  const navigate = (name) => page.getByRole("navigation").getByRole("link", { name });
  const result = page.locator("#result");
  const clickSubmit = (name) => page.getByRole("button", { name, exact: true }).click();
  const text = (message) => result.getByText(message, { exact: false }).first().waitFor();
  const recommend = () => clickSubmit("Solicitar recomendação");

  await page.goto(base);
  await page.getByRole("heading", { name: "Decida como tratar um risco." }).waitFor();
  await page.getByText("API operacional").waitFor();
  await navigate("Avaliar risco").click();
  await page.getByRole("heading", { name: "Avaliar risco", exact: true, level: 1 }).waitFor();
  assert.equal(await navigate("Avaliar risco").getAttribute("aria-current"), "page");
  await clickSubmit("Usar exemplo");
  await clickSubmit("Calcular avaliação");
  await text("Nível: Alto");
  await text("16 / 25");

  await navigate("Recomendar resposta").click();
  assert.equal(await page.getByLabel("Código").inputValue(), "R-01");
  await recommend();
  await text("Retida para revisão");
  await page.getByLabel("Referência de evidência").fill("ATA-042#p3");
  await recommend();
  await text("Proposta pendente de revisão");
  await text("ATA-042#p3 (não verificada)");
  await page.getByLabel("Resposta planejada").fill("Mitigar");
  await recommend();
  await text("Sem proposta");
  await clickSubmit("Limpar");
  assert.equal(await page.getByLabel("Código").inputValue(), "");
  await text("Preencha os dados");

  await clickSubmit("Usar exemplo");
  await page.route("**/risks/recommend", (route) => route.fulfill({ status: 503, body: "Indisponível" }));
  await recommend();
  await text("A API não concluiu a solicitação");
  await page.unrouteAll();

  await page.goBack();
  await page.getByRole("heading", { name: "Avaliar risco", exact: true, level: 1 }).waitFor();
  assert.equal(await page.getByLabel("Referência de evidência").isVisible(), false);
  await page.setViewportSize({ width: 360, height: 800 });
  await page.goto(base + "/#recomendar");
  await page.getByRole("heading", { name: "Recomendar resposta", exact: true, level: 1 }).waitFor();
  await page.getByLabel("Referência de evidência").waitFor();
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
  assert.deepEqual(errors, []);
  console.log("Navegação responsiva, API real, três decisões, limpeza e recuperação de erro verificadas.");
} finally {
  await browser.close();
}
