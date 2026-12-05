const byId = (id) => document.getElementById(id);
const form = byId("risk-form");
const submit = byId("submit");
const result = byId("result");
const labels = { baixo: "Baixo", medio: "Médio", alto: "Alto", critico: "Crítico" };
const views = new Map([
  ["avaliar", {
    title: "Avaliar risco",
    kicker: "01 · CLASSIFICAÇÃO",
    description: "A API calcula a pontuação a partir da probabilidade e do impacto e informa o nível do risco.",
    action: "Calcular avaliação",
    endpoint: "/risks/assess",
  }],
  ["recomendar", {
    title: "Recomendar resposta",
    kicker: "02 · APOIO À DECISÃO",
    description: "Verifique se uma proposta pode ser apresentada para revisão. Uma referência informada não é evidência verificada.",
    action: "Solicitar recomendação",
    endpoint: "/risks/recommend",
  }],
]);
let route = "inicio";
let pending = null;

function add(tag, message, className = "") {
  const item = document.createElement(tag);
  item.textContent = message;
  item.className = className;
  result.append(item);
}

function empty() {
  if (result.dataset.empty === "true") return;
  result.dataset.empty = "true";
  result.replaceChildren();
  add("p", "Preencha os dados do risco e envie para receber o resultado.", "muted");
}

function stopRequest() {
  if (pending) pending.abort();
  pending = null;
  submit.disabled = false;
}

function render(moveFocus) {
  const target = location.hash.slice(1);
  if (target === "conteudo") {
    byId("conteudo").focus();
    return;
  }
  const next = views.has(target) ? target : "inicio";
  if (next !== route) {
    stopRequest();
    empty();
  }
  route = next;
  const view = views.get(route);
  byId("workspace").hidden = !view;
  byId("overview").hidden = Boolean(view);
  document.querySelectorAll("[data-route]").forEach((link) => {
    if (link.dataset.route === route) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  });
  if (view) {
    byId("work-title").textContent = view.title;
    byId("work-kicker").textContent = view.kicker;
    byId("work-description").textContent = view.description;
    submit.textContent = view.action;
    byId("evidence-field").hidden = route !== "recomendar";
    form.elements.namedItem("evidence_ref").disabled = route !== "recomendar";
  }
  if (moveFocus) byId(view ? "work-title" : "overview-title").focus();
}

async function checkHealth() {
  const health = byId("health");
  const label = byId("health-label");
  health.disabled = true;
  delete health.dataset.state;
  label.textContent = "Verificando API…";
  try {
    const response = await fetch("/health", { cache: "no-store", signal: AbortSignal.timeout(5000) });
    if (!response.ok || (await response.json()).status !== "ok") throw new Error();
    health.dataset.state = "online";
    label.textContent = "API operacional";
  } catch {
    health.dataset.state = "offline";
    label.textContent = "API indisponível";
  } finally {
    health.disabled = false;
  }
}

function formatResponse(data, recommendation) {
  if (!recommendation) {
    add("p", "Nível: " + (labels[data.level] ?? "Não informado"), "result-tag");
    add("h3", "Pontuação");
    add("p", String(data.score) + " / 25", "score");
    add("p", "Risco " + data.code + " · " + data.owner, "muted");
    return;
  }
  switch (data.decision) {
    case "retida_para_revisao":
      add("p", "Retida para revisão", "result-tag warning");
      add("p", "O risco requer atenção, mas nenhuma proposta foi entregue porque falta uma referência de evidência.");
      break;
    case "proposta_pendente":
      add("p", "Proposta pendente de revisão", "result-tag warning");
      add("h3", "Proposta do monitor de riscos");
      add("p", data.proposal.summary);
      add("p", data.proposal.rationale);
      add("h3", "Referência declarada");
      add("p", data.evidence_ref + " (não verificada)");
      add("p", "Nada foi aprovado nem gravado. Uma pessoa precisa verificar a fonte antes de decidir.", "muted");
      break;
    case "sem_proposta":
      add("p", "Sem proposta", "result-tag");
      add("p", "O nível calculado ou a resposta já planejada não exige uma nova proposta.");
      break;
    default:
      add("p", "A API devolveu uma decisão não reconhecida.", "result-tag error");
  }
  add("h3", "Classificação");
  add("p", (labels[data.level] ?? "Não informada") + " · " + data.score + " / 25", "muted");
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const view = views.get(route);
  if (!view || pending) return;
  const values = new FormData(form);
  const read = (name) => String(values.get(name) ?? "").trim();
  const payload = {
    code: read("code"), description: read("description"), owner: read("owner"),
    response: read("response"), probability: Number(read("probability")), impact: Number(read("impact")),
  };
  delete result.dataset.empty;
  result.replaceChildren();
  if (!payload.code || !payload.description || !payload.owner) {
    add("p", "Preencha código, descrição e responsável com texto, não apenas espaços.", "result-tag error");
    return;
  }
  const recommendation = route === "recomendar";
  if (recommendation) payload.evidence_ref = read("evidence_ref") || null;
  const request = new AbortController();
  const timer = setTimeout(() => request.abort(), 12000);
  pending = request;
  submit.disabled = true;
  add("p", "Consultando a API…", "muted");
  try {
    const response = await fetch(view.endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: request.signal,
    });
    if (pending !== request) return;
    if (!response.ok) {
      result.replaceChildren();
      add("p", response.status === 422
        ? "A API não aceitou os dados. Revise os campos e tente novamente."
        : "A API não concluiu a solicitação. Tente novamente em instantes.", "result-tag error");
      return;
    }
    const data = await response.json();
    if (pending !== request) return;
    result.replaceChildren();
    formatResponse(data, recommendation);
  } catch {
    if (pending !== request) return;
    result.replaceChildren();
    add("p", "Não foi possível obter uma resposta. Verifique a API e tente novamente.", "result-tag error");
  } finally {
    clearTimeout(timer);
    if (pending === request) {
      pending = null;
      submit.disabled = false;
    }
  }
});

byId("example").addEventListener("click", () => {
  stopRequest();
  const example = {
    code: "R-01", owner: "Equipe do projeto", description: "A entrega de um insumo pode atrasar o cronograma.",
    probability: "4", impact: "4", response: "", evidence_ref: "",
  };
  Object.entries(example).forEach(([name, value]) => { form.elements.namedItem(name).value = value; });
  empty();
  form.elements.namedItem("code").focus();
});
form.addEventListener("reset", () => { stopRequest(); empty(); });
form.addEventListener("input", () => { stopRequest(); empty(); });
document.querySelector(".skip").addEventListener("click", (event) => {
  event.preventDefault();
  byId("conteudo").focus();
  byId("conteudo").scrollIntoView();
});
window.addEventListener("hashchange", () => render(true));
byId("health").addEventListener("click", checkHealth);
empty();
if (location.hash === "#conteudo") history.replaceState(null, "", location.pathname + location.search);
render(false);
checkHealth();
