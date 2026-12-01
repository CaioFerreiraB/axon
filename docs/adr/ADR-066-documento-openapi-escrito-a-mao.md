# ADR-066 — A API tem um documento OpenAPI escrito à mão, conferido contra as rotas e publicado no site

- **Status:** Aceita · 2026-12-01. O mantenedor escolheu, entre as opções do plano do site público, "OpenAPI no core +
  teste".
- **Specs afetadas:**
  - [008-core-http-api](../../specs/008-core-http-api/spec.md): o documento, servido em `/openapi.json`, e a suíte que o
    confere (FR-055, research R73).
  - [011-core-bootstrap](../../specs/011-core-bootstrap/spec.md): o comando `axon openapi`
    (`contracts/cli.md`).
- **Refina:** a R44 da 008 ("o OpenAPI sem corpo já é a decisão anterior"). As rotas continuam lendo o corpo cru; o que
  muda é que o documento deixa de ser o que a FastAPI deriva delas.

## Contexto

O site público do Axon (GitHub Pages, `site/`) tem uma referência da API que precisa estar sempre atualizada. A fonte
natural seria o `/openapi.json` da FastAPI, mas ele sai sem corpos nem respostas: as rotas da 008 leem o JSON cru e o
validam com funções puras em `http/domain/` (R44), de propósito — a mensagem de erro nomeia o campo, no envelope da
OpenAI, e a compatibilidade com o SDK oficial é o ponto do módulo. Os formatos estão nos contratos em Markdown da
spec, que nenhuma ferramenta lê.

Três caminhos:

1. **Modelos Pydantic nas rotas**, e o documento derivado. Reescreve a validação de 85 rotas e troca as mensagens de
   erro pelas do Pydantic, que não nomeiam o campo do jeito que os clientes já tratam.
2. **Documento escrito à mão, sem conferência.** Barato, e desatualiza no primeiro PR que esquecer dele.
3. **Documento escrito à mão e conferido contra a app montada.** O texto fica onde o autor escolhe; a suíte garante que
   rotas e documento não divergem.

## Decisão

1. O documento OpenAPI 3.1 da 008 é escrito à mão em `axon_ai/http/adapters/openapi/`: `document.yaml` (informação,
   marcas, componentes comuns) e um fragmento por grupo de rotas (`inference`, `user`, `operation`, `mcp`, `admin`).
   Cada fragmento declara os prefixos em que as rotas dele são montadas; o carregador (`http/adapters/openapi.py`)
   repete cada caminho em cada prefixo, com um `operationId` por superfície, o esquema de autenticação da superfície
   e `x-axon-surface`.
2. A app serve esse documento em `/openapi.json`, montado no primeiro pedido. O `/docs` da FastAPI passa a mostrá-lo.
3. Extensões próprias: `x-axon-scopes` (os escopos de chave que alcançam a operação, ADR-057), `x-axon-surface`, e
   `x-en`, `x-en-summary` e `x-en-description` com o texto em inglês do site bilíngue. O texto principal é pt-BR.
4. `tests/http/contract/test_openapi_document.py` confere, contra a app montada com administração e MCP: o mesmo
   conjunto de método e caminho nos dois lados (fora `/static` e o 404 do prefixo de administração), os escopos iguais
   aos declarados na rota, `operationId` único, todo texto com a versão em inglês e o documento válido pelo
   `openapi-spec-validator` (dependência de desenvolvimento). Rota nova sem documento falha a suíte do core.
5. `axon openapi [--out arquivo]` escreve o documento sem montar a plataforma nem ler configuração. É o que o workflow
   do site roda a cada push na `main` que toca a API.
6. O documento cobre as rotas da 008. O protocolo OIDC da 012 (`/.well-known/openid-configuration`, `/oauth2/*`) é
   padrão e fica descrito no guia de autenticação do site, fora do documento.

## Consequências

- Mudar uma rota da 008 passa a exigir mudar o fragmento correspondente no mesmo PR; a suíte acusa a falta.
- A conferência é de existência e de escopo, não de forma: um campo novo no corpo sem documento não falha a suíte. Os
  contratos em Markdown seguem como a fonte das regras, e o documento como a fonte da referência pública.
- O site não depende de servidor no ar: a referência é gerada na build, do mesmo checkout.
