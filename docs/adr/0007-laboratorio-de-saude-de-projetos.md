# ADR 0007: Laboratório de saúde de projetos reproduzível

## Decisão

Usar dados públicos apenas para ancorar ordens de grandeza e recortes.
O corpus de 50 mil linhas é semissintético; sinais de acompanhamento,
eventos futuros, qualidade, custos/durações de encerramento e desfechos
não são observações de desempenho do Banco Mundial. O [dicionário e
a procedência](../dados-projetos.md) detalham as transformações.

O laboratório compara regressão logística regularizada, árvore de decisão
rasa e uma regra heurística fixa. As entradas do modelo são orçamento e
duração planejados, avanço, desvio de custo, atraso, defeitos e retrabalho
no ponto de controle. Colunas finais, identificador de origem, setor e ano
não entram nos modelos. Um caso final é marcado como atenção se exceder
**qualquer** limite: custo >10% acima do plano, duração >15% acima do plano
ou taxa de defeitos >8%. Os limites são escolhas experimentais, não normas.

O corte é temporal e por grupo: todas as simulações de uma mesma referência
permanecem juntas. A divisão aproxima 60/20/20 sem quebrar anos. Média,
desvio, parâmetros e árvore são estimados só em treino. Cada limiar maximiza
a acurácia balanceada na validação; o teste mais recente não é usado para
ajustar nenhum dos três. ROC-AUC mede ordenação, não confiabilidade de uma
probabilidade; Brier e a tabela de calibração medem outro aspecto. A regra
é apenas um escore, por isso não recebe Brier. A regressão é o modelo do
simulador para expor contribuições na escala log-odds; elas não são causas
nem efeitos de uma intervenção.

A imagem inclui o gerador, a amostra pública e um artefato de treino
JSON sem código serializado. A API nunca treina sob demanda, não consulta
a fonte externa e não grava cenários submetidos. A exportação gera o CSV em
lotes, com a mesma semente e amostra do experimento. Não há dependências
adicionais no navegador nem envio de dados a serviços externos.

## Resultados do teste retido

- 29.592 em treino (até 2015); 10.368 em validação (2016–2019);
  10.040 em teste (a partir de 2020), de 93 âncoras distintas.
- ROC-AUC: logística 0,873; árvore 0,847; regra 0,815. A pontuação melhora
  a separação no universo simulado, não demonstra desempenho em campo.
- Nos limiares selecionados, a logística produziu 971 falsos alertas
  e perdeu 1.184 casos. A regra produziu 1.877 falsos alertas e perdeu
  695 casos. Escolher um ponto de operação exige pesar o custo de cada erro.
- As diferenças por setor medem cenários gerados, não comparam a qualidade
  real dos setores. As taxas das três dimensões podem se sobrepor.

## Repetir e usar com responsabilidade

No ambiente Python do projeto:

```bash
python -m gpf.project_dataset --output gpf-50000-projetos.csv
python -m gpf.project_health --output benchmark-reproduzido.json
```

Os testes reconstroem o benchmark com a massa completa, conferem o isolamento
por grupo e verificam o contrato HTTP. A CI roda o teste Chromium sobre a
imagem Docker. Nenhum resultado deve automatizar decisões de um projeto
real. O próximo passo de pesquisa é validar com dados longitudinais
autorizados, desfechos medidos, análise de erros e grupos independentes
da simulação (inclusive fora do domínio de financiamento multilateral).
