# Dados do laboratório de saúde de projetos

## Fonte e licenças

O arquivo `src/gpf/insights_data/anchors.csv` congela **463 âncoras públicas**
de 11 setores, com aprovações de 2004 a 2023 (350 registros marcados como
`Closed`, 113 como `Active` na consulta). Fonte: Banco Mundial,
[*World Bank Projects & Operations*](https://datacatalog.worldbank.org/search/dataset/0037800/world-bank-projects-operations),
[API Projects v2](https://search.worldbank.org/api/v2/projects), licença
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), consultada em
5 de dezembro de 2026. Atribuição: Banco Mundial. O GPF selecionou registros,
traduziu os nomes dos setores e normalizou datas e valores; o Banco Mundial
não participou da geração ou avaliação dos casos. A licença MIT do software
não substitui a licença da fonte de dados.

Cada âncora informa o identificador real, a primeira categoria macrosetorial
declarada no campo `mjsector_namecode`, o valor registrado no campo
`totalamt` (compromisso de financiamento em USD, não custo executado), datas
do registro e estado no momento da consulta. A diferença entre aprovação
e encerramento é **uma referência de duração**, que pode refletir extensões
ou data futura. Não é a duração originalmente planejada de um projeto real.
O perfil oficial de cada registro é `https://projects.worldbank.org/en/projects-operations/project-detail/<group_id>`.
Nenhum nome de pessoa, descrição livre ou indicador operacional real foi incorporado.

Foram consultadas páginas de 225 registros, offsets `0, 500, 1100, 1750, 2400,
2700, 3100, 3800, 4500, 5250, 6000, 6800, 7500`, usando `format=json` com
os parâmetros `rows` e `os`. Retivemos IDs únicos com situação ativa ou
encerrada, aprovação entre 2004 e 2024, duração de 180 a 3.653 dias, primeiro
macrosetor conhecido e valor entre US$ 10 mil e US$ 10 bilhões. A amostragem,
ordenada pelo SHA-256 de `GPF-WB-<group_id>`, retém até dois registros por
setor e ano e completa o ano até 24 se houver registros elegíveis. Nenhum
registro de 2024 nas páginas selecionadas passou pelos filtros. O resultado
é uma amostra intencional, **não representativa** do Banco Mundial nem de
projetos privados. A API é mutável; a referência reprodutível é o arquivo
congelado, cujo SHA-256 é `8127954778c436bffc097f9a49bcdbe3d0e6f23e013a977b8f64aa8f5a4fec83`.

## Dicionário de dados

| Campos | Origem e interpretação |
|---|---|
| `project_id` | Identificador fictício `SIM-xxxxx`. As 50 mil linhas são cenários, não 50 mil operações observadas. |
| `group_id`, `sector`, `approval_year` | Vínculo, macrosetor e ano da âncora original; os casos de uma mesma âncora não são independentes para fins de validação. |
| `budget_usd`, `planned_months` | Compromisso de financiamento e intervalo do registro original perturbados com ruído; plano fictício do cenário. |
| `checkpoint_pct` | Progresso planejado no ponto de observação, sorteado entre 20% e 80%. |
| `cost_variance_pct`, `schedule_delay_pct` | Sinais sintéticos naquele ponto, normalizados em porcentagem do plano relevante. Positivo indica maior custo ou atraso; negativo, menor custo ou adiantamento. São aproximações, não índices formais de valor agregado. |
| `defect_rate_pct`, `rework_pct` | Percentuais sintéticos de itens inspecionados não conformes e itens com retrabalho naquele ponto. Não são notas do Banco Mundial. |
| `actual_cost_usd`, `actual_months`, `final_defect_rate_pct` | Desfechos finais **simulados**; não usar como preditores. |
| `cost_breach`, `schedule_breach`, `quality_breach` | Indicadores finais: custo estritamente acima de +10%, duração acima de +15% ou taxa de defeitos acima de 8%, respectivamente. Igual ao limiar não é violação. |
| `unhealthy` | 1 se qualquer dimensão violou o limiar de desfecho; 0 se nenhuma violou. |
| `data_origin` | Constante `semissintetico`, retida no CSV para que a origem continue explícita fora do painel. |

A geração usa dificuldades parcialmente compartilhadas por âncora,
pressões correlacionadas entre dimensões, erros de observação, choques e
recuperações após o ponto observado. Isso faz com que o desfecho seja
associado aos sinais, mas não calculado a partir deles por limiares diretos.
Nos 50.000 casos com semente padrão, 23.107 (46,21%) têm ao menos uma
violação final; por dimensão, são 14.853 de custo, 12.781 de prazo e
10.717 de qualidade. As dimensões se sobrepõem e não devem ser somadas.
Essas frequências são consequências do desenho da simulação, não estatísticas
empíricas dos projetos de origem.

## Reprodução e validação

Com Python 3.12 e o GPF instalado, gere um novo arquivo:

```bash
python -m gpf.project_dataset --count 50000 --seed 20261205 --output projetos-gpf.csv
```

O programa não precisa da rede, não altera o instantâneo e não reutiliza
nomes de arquivo existentes. Para evitar vazamento, mantenha todas as
linhas de cada `group_id` na mesma partição e segure períodos posteriores
para teste. Não use códigos, desfechos finais ou seus indicadores de violação
como preditores operacionais. Use métricas e estimativas do painel apenas
no laboratório: elas medem generalização **dentro desta simulação**.
Antes de uso real, valide com dados observados e definições de qualidade
apropriadas ao tipo de projeto.
