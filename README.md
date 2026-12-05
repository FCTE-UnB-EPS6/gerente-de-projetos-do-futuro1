# Gerente de Projetos do Futuro (GPF)

Aplicação de gerência de projetos **AI-First**, construída com **IA agêntica, Machine Learning e DevSecOps** desde o primeiro commit. Ela segue os referenciais **PMBOK® 8**, **PRINCE2® 7** e **PM4R** (Project Management for Results – BID).

> Disciplina EPS6 · FCTE / Universidade de Brasília

## Objetivo

Reduzir o esforço humano repetitivo da gerência de projetos com agentes de IA que:

- registram e acompanham o ciclo de vida do projeto (iniciação → encerramento);
- mantêm atualizados o registro de riscos, as questões e o *business case*;
- geram relatórios de progresso e alertas de desvio (prazo, custo, escopo);
- verificam a aderência às práticas dos três referenciais.

O humano decide; os agentes preparam, verificam e alertam.

## Stack

| Camada | Tecnologia |
|---|---|
| API | Python 3.12 + FastAPI |
| Domínio | Modelos puros em Python (sem dependência de framework) |
| Qualidade | Ruff (lint + format), Mypy, Pytest + cobertura |
| Segurança | CodeQL, Gitleaks, pip-audit, Dependabot, Trivy (imagem) |
| Entrega | Docker + GitHub Actions |
| Ambiente | Dev Container / GitHub Codespaces |

## Começando

### Opção 1 — Codespaces (recomendado)

No GitHub: **Code → Codespaces → Create codespace on main**. O ambiente sobe pronto, com dependências e hooks instalados.

### Opção 2 — Local

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install
make test        # testes
make run         # interface em http://localhost:8000 (API documentada em /docs)
```

### Opção 3 — Docker

```bash
docker build -t gpf .
docker run -p 8000:8000 gpf
```

## Interface web

Abra `http://localhost:8000/` (ou `http://127.0.0.1:18080/` no Daten) para
navegar entre visão geral, avaliação de riscos e recomendações. A interface
consulta a API real no mesmo endereço. Não registra riscos, verifica fontes
nem aprova propostas; campos preenchidos ficam apenas na aba atual.

Para repetir o teste de navegador da CI com a aplicação rodando na porta 8000:

```bash
npm ci --ignore-scripts
npx --no-install playwright install chromium
GPF_TEST_URL=http://127.0.0.1:8000 npm run test:browser
```

### Laboratório de saúde de projetos

Abra `/saude` para explorar custos, cronograma e qualidade, comparar modelos e
testar cenários. O painel oferece a exportação CSV de **50 mil casos
semissintéticos**, ancorados em metadados públicos de projetos. O
[guia da massa](docs/dados-projetos.md) explica as fontes e a simulação; o
[protocolo do benchmark](docs/adr/0007-laboratorio-de-saude-de-projetos.md)
explica o teste retido e o que os resultados não permitem concluir.
Nenhuma previsão está validada para um projeto real.

## Estrutura

```
src/gpf/
  api/          # camada HTTP (FastAPI)
  web/          # interface estática servida junto da API
  domain/       # entidades e regras de GP (projeto, riscos, estágios)
  agents/       # agentes de IA (contratos e implementações)
tests/          # testes automatizados
docs/           # arquitetura, ADRs e mapeamento PMBOK/PRINCE2/PM4R
.github/        # CI/CD, segurança, templates e CODEOWNERS
.devcontainer/  # ambiente reprodutível (Codespaces)
```

## Fluxo de trabalho

1. Abra uma *issue* (template de funcionalidade ou bug).
2. Crie uma branch curta a partir de `main`: `feat/123-descricao`, `fix/…`, `docs/…`.
3. Faça commits no padrão [Conventional Commits](https://www.conventionalcommits.org/pt-br/).
4. Abra um PR. A CI (lint, tipos, testes e segurança) precisa passar, e o CODEOWNER precisa aprovar.
5. *Squash merge* na `main`.

Mais detalhes em [CONTRIBUTING.md](CONTRIBUTING.md). Para vulnerabilidades, veja [SECURITY.md](SECURITY.md).

## Documentação

- [Arquitetura](docs/arquitetura.md)
- [Mapeamento PMBOK 8 · PRINCE2 7 · PM4R](docs/referenciais.md)
- [Decisões de arquitetura (ADRs)](docs/adr/)

O piloto de recomendação de riscos usa `POST /risks/recommend`. Veja
[o ADR com o exemplo e os limites](docs/adr/0005-entrega-seletiva-de-propostas-de-risco.md).

Veja o [manual de operação doméstica](docs/operacao-gpf-domestico.md) para CI/CD, homologação, promoção e reversão.

## Licença

[MIT](LICENSE)
