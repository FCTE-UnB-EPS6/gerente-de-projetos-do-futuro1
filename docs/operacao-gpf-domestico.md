# Operação do GPF em ambiente doméstico

O GitHub executa as esteiras e publica a imagem. O **Mac mini** prepara e valida
mudanças; o **Daten** recebe a imagem validada após promoção explícita. São
papéis propostos: confirme máquina, arquitetura e Docker antes de instalar.
Nenhuma máquina doméstica deve ser cadastrada como runner do repositório público.

## Esteiras

1. **PR:** CI roda lint, tipagem, testes, cobertura mínima de 80%, build e
   smoke test do Compose doméstico; Segurança roda Gitleaks, pip-audit e CodeQL.
2. **Main:** após CI verde de um push da própria main, Entrega (CD) constrói e
   verifica com Trivy a imagem exata que publica no GHCR, com tag do commit.
   O resumo da execução registra a referência imutável com digest para promoção.
   A tag `latest` é mantida para compatibilidade; não é aceita pelo deploy.
3. **Homologação:** a versão candidata entra no Mac mini apenas se compatível
   com a arquitetura do artefato. A imagem da esteira atual é Linux amd64.
   Se o Mac for ARM, valide nativamente com build local e homologue também
   o digest de entrega no slot separado do Daten antes de promovê-lo.
4. **Produção:** confirme CI e Segurança do mesmo commit e homologue o
   **mesmo digest**. Um operador autorizado promove manualmente no Daten.
   Não há chamadas do GitHub para a rede de casa, credenciais de SSH no GitHub,
   nem deploy automático em toda atualização da main.

## Pré-voo, sem mudar a rede

Em cada host, verifique identidade e versão local: `hostname`, `uname -m`,
`docker context show`, `docker info` e `docker compose version`. Confirme
Python 3.12+ e Compose v2 com suporte a `up --wait`. O contexto Docker deve
apontar para o host local, não outro servidor. Confira se as portas **18081**
(homologação) e **18080** (produção) estão desocupadas, se há memória/disco e se
o host consegue baixar o pacote. Se o pacote exigir autenticação, use somente
credencial de leitura armazenada localmente em gerenciador adequado. Não
publique endereço de rede, tokens ou logs com dados reais no repositório.

Use um checkout dedicado e confiável por host para a operação. Os dois slots
têm projetos Compose separados, com portas vinculadas exclusivamente a
`127.0.0.1`, sem volumes do host, sem root no contêiner e com limites e
rotação de logs. Não altere DNS, roteador, firewall, rede privada, n8n,
PostgreSQL ou outros serviços para fazer este piloto.

## Homologar, promover e verificar

Copie da execução **Entrega (CD)** a referência inteira
`ghcr.io/fcte-unb-eps6/gerente-de-projetos-do-futuro1@sha256:...`.
Defina-a na variável local `IMAGE`, sem usar o exemplo abreviado como valor.

```bash
python3 deploy/home/deploy.py homologacao "$IMAGE"
curl --fail --max-time 5 http://127.0.0.1:18081/health
# Somente no Daten e após homologar o digest:
python3 deploy/home/deploy.py producao "$IMAGE"
curl --fail --max-time 5 http://127.0.0.1:18080/health
```

Além de `/health`, valide na homologação com entradas fictícias:
`POST /risks/recommend` deve reter risco alto sem plano nem referência e
retornar proposta pendente quando houver referência declarada. Confirme
que nenhum registro é alterado e anote operador, hora, commit, digest,
resultado, ambiente e versão anterior no registro interno da mudança.

## Incidente e reversão

O script baixa antes de substituir, aguarda a saúde do serviço e tenta
restaurar a imagem saudável anterior se a nova falhar. Na primeira implantação
com falha, para apenas a API do slot. A reversão manual usa o mesmo comando
com o digest anterior e exige nova checagem de saúde. Guarde a última imagem
saudável em cache durante a janela de validação; não rode prune global.
Se o rollback falhar ou o slot ficar parado/não saudável, não repita
cegamente: inspecione o projeto `gpf-home-homologacao` ou `gpf-home-producao` e
seus logs antes de recriar **apenas** o contêiner desse slot. Este fluxo não
faz migração de banco, backup de outros serviços nem disponibiliza a API
na rede. Qualquer acesso remoto privado ou persistência requer mudança
separada e validação no host.
