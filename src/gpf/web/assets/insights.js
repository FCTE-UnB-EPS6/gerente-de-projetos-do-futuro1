const byId = (id) => document.getElementById(id);
const integer = new Intl.NumberFormat("pt-BR");
const percent = new Intl.NumberFormat("pt-BR", { style: "percent", maximumFractionDigits: 1 });
const decimal = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const signed = new Intl.NumberFormat("pt-BR", { signDisplay: "exceptZero", maximumFractionDigits: 2 });
const sectorOrder = new Intl.Collator("pt-BR", { sensitivity: "base" });
const names = [
  "budget_usd", "planned_months", "checkpoint_pct", "cost_variance_pct",
  "schedule_delay_pct", "defect_rate_pct", "rework_pct",
];
const form = byId("scenario-form");
const summaryStatus = byId("summary-status");
const fields = byId("scenario-fields");
const output = byId("prediction-output");
const predictionStatus = byId("prediction-status");
const filter = byId("segment-filter");
const sort = byId("segment-sort");
const reload = byId("reload-summary");
const submit = byId("scenario-submit");
let summary = null;
let request = null;
let lastProbability = null;

function node(tag, value, className) {
  const element = document.createElement(tag);
  if (value !== undefined) element.textContent = String(value);
  if (className) element.className = className;
  return element;
}

function asPercent(value) {
  return Number.isFinite(value) ? percent.format(value) : "—";
}

function asInteger(value) {
  return Number.isFinite(value) ? integer.format(value) : "—";
}

function asDecimal(value) {
  return Number.isFinite(value) ? decimal.format(value) : "—";
}

function text(id, value) {
  byId(id).textContent = value;
}

function makeRow(label) {
  const row = node("tr");
  const title = node("th", label);
  title.scope = "row";
  row.append(title);
  return row;
}

function tableRowMessage(body, message, columnCount) {
  const row = node("tr");
  const cell = node("td", message);
  cell.colSpan = columnCount;
  row.append(cell);
  body.replaceChildren(row);
}

function resetForecast(message) {
  if (request) request.abort();
  request = null;
  submit.disabled = false;
  output.hidden = true;
  delete predictionStatus.dataset.state;
  predictionStatus.textContent = message;
}

function fillForm(values) {
  resetForecast("Cenário carregado. Execute a estimativa para ver o resultado.");
  names.forEach((name) => {
    form.elements.namedItem(name).value = values[name];
  });
}

function rateCell(value, className) {
  const cell = node("td", asPercent(value), "rate-cell " + className);
  if (Number.isFinite(value) && value >= 0 && value <= 1) {
    const meter = node("meter");
    meter.max = 1;
    meter.value = value;
    meter.setAttribute("aria-hidden", "true");
    cell.append(meter);
  }
  return cell;
}

function highlightAxes(segments) {
  const total = segments.reduce((sum, item) => sum + item.count, 0);
  const container = byId("portfolio-overview");
  container.replaceChildren();
  container.hidden = !total;
  if (!total) return;
  [
    ["Estouro de custo", "cost_rate", "cost-col"],
    ["Atraso final", "schedule_rate", ""],
    ["Defeitos acima do limite", "quality_rate", "quality-col"],
  ].forEach(([label, key, category]) => {
    const rate = segments.reduce((sum, item) => sum + item[key] * item.count, 0) / total;
    const card = node("div", undefined, "axis-stat " + category);
    card.append(node("h3", label), node("p", asPercent(rate)));
    container.append(card);
  });
}

function renderSegments() {
  if (!summary) return;
  const body = byId("segments-body");
  const key = sort.value;
  const items = summary.segments
    .filter((item) => !filter.value || item.sector === filter.value)
    .sort((a, b) => (
      key === "sector" ? sectorOrder.compare(a.sector, b.sector)
        : b[key] - a[key] || sectorOrder.compare(a.sector, b.sector)
    ));
  body.replaceChildren();
  text("segment-count", asInteger(items.length) + (items.length === 1 ? " setor exibido" : " setores exibidos"));
  highlightAxes(items);
  if (!items.length) {
    tableRowMessage(body, "Não há setores para exibir neste recorte.", 6);
    return;
  }
  items.forEach((item) => {
    const row = makeRow(item.sector);
    row.append(
      node("td", asInteger(item.count)),
      rateCell(item.cost_rate, "cost-col"),
      rateCell(item.schedule_rate, "schedule-col"),
      rateCell(item.quality_rate, "quality-col"),
      rateCell(item.unhealthy_rate, "strong-col"),
    );
    body.append(row);
  });
}

function renderDataset(data) {
  const { dataset } = data;
  const { split, thresholds } = dataset;
  text("dataset-rows", asInteger(dataset.rows));
  text("dataset-anchors", asInteger(dataset.anchors));
  text("dataset-test", asInteger(split.test));
  const source = byId("dataset-source");
  source.textContent = dataset.source_name;
  try {
    const url = new URL(dataset.source_url);
    if (url.protocol === "https:") {
      const link = node("a", dataset.source_name);
      link.href = url.href;
      source.replaceChildren(link);
    }
  } catch {
    // Keep the name as plain text if a publication URL is unavailable.
  }
  text("dataset-seed", "Semente " + String(dataset.seed));
  const partition = (count, groups, period) => asInteger(count) + " cenários"
    + (Number.isInteger(groups) ? " / " + asInteger(groups) + " projetos de origem" : "") + " · " + period;
  text("dataset-train", partition(split.train, split.train_groups, "até " + split.train_through));
  text("dataset-validation", partition(split.validation, split.validation_groups, "até " + split.validation_through));
  text("dataset-period", partition(split.test, split.test_groups, "desde " + split.test_from));
  text("dataset-target", "O rótulo experimental sinaliza ao menos um desvio ao término: custo mais de "
    + thresholds.cost_overrun_pct + "% acima do plano, duração mais de " + thresholds.schedule_overrun_pct
    + "% acima do plano ou taxa final de defeitos maior que " + thresholds.final_defect_rate_pct + "%.");
}

function renderModels(data) {
  const metrics = byId("models-body");
  const confusions = byId("confusion-body");
  const calibration = byId("calibration-body");
  metrics.replaceChildren();
  confusions.replaceChildren();
  calibration.replaceChildren();
  const callout = byId("model-insight");
  const selected = data.metrics.find((item) => item.id === data.recommended_model);
  const baseline = data.metrics.find((item) => item.id === "rule");
  callout.hidden = !selected || !baseline;
  if (selected && baseline) {
    const opening = Number.isFinite(selected.auc) && Number.isFinite(baseline.auc) && selected.auc > baseline.auc
      ? selected.label + " separou melhor os casos que a regra (ROC AUC "
        + asDecimal(selected.auc) + " contra " + asDecimal(baseline.auc) + "). "
      : selected.label + " e a regra podem ser comparadas no mesmo teste. ";
    const outcome = "Nos limiares publicados, o modelo gerou " + asInteger(selected.confusion.fp)
      + " falsos alertas e deixou passar " + asInteger(selected.confusion.fn)
      + " casos com desvio. Na regra, foram " + asInteger(baseline.confusion.fp)
      + " falsos alertas e " + asInteger(baseline.confusion.fn) + " casos perdidos.";
    callout.replaceChildren(node("strong", "Leitura rápida. "), document.createTextNode(opening + outcome));
  }
  data.metrics.forEach((model) => {
    const row = makeRow(model.label);
    if (model.id === data.recommended_model) {
      row.firstChild.append(node("br"), node("span", "Usado no simulador", "model-badge"));
    }
    row.append(
      node("td", asDecimal(model.auc)),
      node("td", asPercent(model.balanced_accuracy)),
      node("td", asPercent(model.precision)),
      node("td", asPercent(model.recall)),
      node("td", asPercent(model.f1)),
      node("td", asDecimal(model.brier)),
    );
    metrics.append(row);

    const confusion = makeRow(model.label);
    confusion.append(
      node("td", asPercent(model.threshold)), node("td", asInteger(model.confusion.tp)),
      node("td", asInteger(model.confusion.tn)), node("td", asInteger(model.confusion.fp)),
      node("td", asInteger(model.confusion.fn)),
    );
    confusions.append(confusion);
  });
  data.calibration.forEach((bin) => {
    const row = makeRow(asInteger(bin.count));
    row.append(node("td", asPercent(bin.predicted)), node("td", asPercent(bin.observed)));
    calibration.append(row);
  });
  if (!data.metrics.length) {
    tableRowMessage(metrics, "Métricas indisponíveis.", 7);
    tableRowMessage(confusions, "Métricas indisponíveis.", 6);
  }
  if (!data.calibration.length) tableRowMessage(calibration, "Calibração indisponível.", 3);
}

async function loadSummary() {
  reload.hidden = true;
  summaryStatus.textContent = "Carregando dados e métricas…";
  delete summaryStatus.dataset.state;
  try {
    const response = await fetch("/insights/summary", { cache: "no-store", signal: AbortSignal.timeout(10000) });
    if (!response.ok) throw new Error();
    const data = await response.json();
    renderDataset(data);
    renderModels(data);
    summary = data;
    const sectors = data.segments.map((item) => item.sector).sort(sectorOrder.compare);
    filter.replaceChildren(node("option", "Todos os setores"));
    filter.firstChild.value = "";
    sectors.forEach((sector) => {
      const option = node("option", sector);
      option.value = sector;
      filter.append(option);
    });
    renderSegments();
    filter.disabled = false;
    sort.disabled = false;
    fields.disabled = false;
    fillForm(data.example);
    summaryStatus.textContent = "Dados e métricas carregados";
  } catch {
    summary = null;
    filter.disabled = true;
    sort.disabled = true;
    fields.disabled = true;
    summaryStatus.dataset.state = "error";
    summaryStatus.textContent = "O laboratório não conseguiu carregar os dados. Tente novamente.";
    reload.hidden = false;
    tableRowMessage(byId("segments-body"), "Resultados indisponíveis.", 6);
    tableRowMessage(byId("models-body"), "Métricas indisponíveis.", 7);
  }
}

function showPrediction(payload) {
  const value = payload.probability;
  if (!Number.isFinite(value) || value < 0 || value > 1) throw new Error();
  text("prediction-probability", asPercent(value));
  byId("prediction-meter").value = value;
  const card = byId("prediction-meter").closest(".probability-card");
  card.dataset.state = payload.elevated ? "elevated" : "below";
  const classification = payload.elevated ? "Sinal de atenção" : "Abaixo do limiar experimental";
  text("prediction-threshold", classification + " · limiar " + asPercent(payload.threshold));
  const contributions = byId("prediction-contributions");
  contributions.replaceChildren();
  [...payload.contributions].sort((a, b) => Math.abs(b.effect) - Math.abs(a.effect)).forEach((item) => {
    const line = node("li");
    line.append(node("span", item.label), node("strong", signed.format(item.effect), item.effect < 0 ? "effect-down" : "effect-up"));
    contributions.append(line);
  });
  const warnings = byId("prediction-warnings");
  warnings.replaceChildren(...payload.warnings.map((message) => node("li", message)));
  const comparison = byId("prediction-comparison");
  const delta = lastProbability === null ? null : (value - lastProbability) * 100;
  comparison.hidden = delta === null;
  comparison.textContent = delta === null ? "" : "Em relação à última consulta nesta aba: " + signed.format(delta) + " ponto(s) percentual(is).";
  lastProbability = value;
  output.hidden = false;
  predictionStatus.textContent = "Estimativa atualizada: " + asPercent(value) + ".";
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!summary || request) return;
  const data = new FormData(form);
  const payload = Object.fromEntries(names.map((name) => [name, Number(data.get(name))]));
  const active = new AbortController();
  const timer = setTimeout(() => active.abort(), 12000);
  request = active;
  submit.disabled = true;
  output.hidden = true;
  delete predictionStatus.dataset.state;
  predictionStatus.textContent = "Consultando o modelo…";
  try {
    const response = await fetch("/insights/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: active.signal,
    });
    if (response.status === 422) {
      if (request !== active) return;
      predictionStatus.dataset.state = "error";
      predictionStatus.textContent = "O modelo não aceitou estes valores. Confira a faixa de cada campo.";
      return;
    }
    if (!response.ok) throw new Error();
    const result = await response.json();
    if (request !== active) return;
    showPrediction(result);
  } catch {
    if (request !== active) return;
    predictionStatus.dataset.state = "error";
    predictionStatus.textContent = "Não foi possível estimar o cenário. Verifique o serviço e tente novamente.";
  } finally {
    clearTimeout(timer);
    if (request === active) {
      request = null;
      submit.disabled = false;
    }
  }
});
form.addEventListener("input", () => resetForecast("Cenário alterado. Execute outra estimativa."));
byId("preset-base").addEventListener("click", () => fillForm(summary.example));
byId("preset-pressure").addEventListener("click", () => fillForm({
  ...summary.example,
  cost_variance_pct: 22,
  schedule_delay_pct: 28,
  defect_rate_pct: 12,
  rework_pct: 19,
}));
filter.addEventListener("change", renderSegments);
sort.addEventListener("change", renderSegments);
reload.addEventListener("click", loadSummary);
loadSummary();
