# ADR 0005: Entrega seletiva de propostas de risco

## Contexto

O GPF calcula probabilidade × impacto e o monitor determinístico sugere tratar
riscos altos ou críticos sem plano. Em apoio à decisão, o cálculo do risco não
é evidência suficiente para liberar uma recomendação sem revisão.

A pesquisa de André Luiz Castilhos Magoga separa geração de uma resposta,
decisão de liberá-la e avaliação posterior do resultado. Consultamos
[o código da cabeça de decisão](https://github.com/mrgoog/Artefatos-MGTI/blob/9d4060c28303bf0b9960d3dc8f8a514383667066/src/ensemble_llm/decisao/pontuacao.py)
e o [mapa das análises](https://github.com/mrgoog/Artefatos-MGTI/tree/9d4060c28303bf0b9960d3dc8f8a514383667066).
A implementação do GPF é independente: nenhum código, teste, dado ou
dependência GPL-3.0 foi importado e a licença MIT do GPF permanece inalterada.

## Decisão

- Preservar a regra determinística do monitor como referência. Um risco baixo/médio
  ou com plano informado não gera proposta nova.
- Separar a proposta candidata da decisão de entrega. Risco alto/crítico sem
  resposta e sem referência documental devolve `retida_para_revisao`, com
  motivo explícito e sem expor a proposta.
- Com referência, devolver `proposta_pendente`. A referência é declarada pelo
  chamador, não é aberta nem verificada; não confirma a pertinência da evidência.
  A decisão e a execução de qualquer ação continuam fora desta rota.
- Expor no resultado o código do risco, o motivo da decisão, a referência recebida
  e, quando aplicável, a proposta pendente. Não há persistência, fila de revisão
  ou encaminhamento efetivo. A rota existente de classificação não muda de finalidade.

## Como experimentar

Em `POST /risks/recommend` (também disponível em `/docs`), use dados fictícios:

```json
{"code":"R-12","description":"Atraso de homologação","probability":4,"impact":4,"owner":"Equipe de QA"}
```

A API devolve `score: 16`, `decision: "retida_para_revisao"` e `proposal: null`.
Acrescente `"evidence_ref": "ATA-042#p3"` para obter uma proposta pendente.
Se já houver plano em `response`, a decisão é `sem_proposta`.

## O que não foi transferido

- **Ensemble A0/A5, confiança, pesos e calibração.** O GPF não tem candidatos
  produzidos por múltiplos LLMs neste fluxo. Probabilidade × impacto mede o
  risco do projeto; não mede a confiança ou a correção da proposta.
- **RAG, juiz por LLM, corpus e resultados tributários.** Essas evidências não
  se transferem para atas, cronogramas ou registros de projetos. Buscar
  documentos ou enviar conteúdo a terceiros exigiria um desenho próprio.
- **Limiares e métricas do experimento.** O compromisso risco–cobertura é
  relevante para o futuro, mas precisa de um conjunto de casos de projetos
  rotulados independentemente, além de critérios acordados pela equipe.
- **Aprovação e escalonamento organizacional.** Esta API não autentica revisores,
  não abre tarefas de revisão e não muda nenhum registro do projeto. Para um
  piloto, definir fontes oficiais, persistência, papéis e critérios de revisão.

A alternativa de copiar a cabeça de decisão ou chamar os modelos de Magoga
aumentaria a complexidade, introduziria obrigações de licenciamento e levaria
pressupostos do domínio tributário a um fluxo que hoje é determinístico.
