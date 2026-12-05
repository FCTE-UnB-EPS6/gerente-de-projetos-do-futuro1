# ADR 0006: Interface web estática na mesma origem da API

## Contexto

O GPF disponibiliza saúde, avaliação e recomendação seletiva de riscos.
O usuário precisa navegar sem usar o Swagger, mantendo os limites da entrega
seletiva e sem criar uma segunda infraestrutura.

## Decisão

Servir HTML, CSS e JavaScript nativos no mesmo processo e imagem da API.
A navegação usa fragmentos, preserva os campos apenas na aba e envia dados
às rotas existentes somente na submissão. Não há dependência externa em
execução, CORS, persistência no navegador ou aprovação automática. O HTML
limita origens via CSP; texto da API é apresentado como texto, não como HTML.
Os testes de navegador exercitam a imagem real servida pelo Compose.

## Consequências

O deploy permanece atômico. O painel não substitui o registro de projetos,
a verificação de documentos nem o fluxo de aprovação: não há API para essas
funções na versão atual. Se forem introduzidos dados persistentes ou acesso
pela rede, autenticação e autorização devem ser tratadas em decisão própria.
