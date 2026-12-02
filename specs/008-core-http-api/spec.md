# Feature Specification: API HTTP, compatibilidade OpenAI e streaming

**Feature Branch**: `008-core-http-api`

**Created**: 2026-09-10

**Status**: Draft

**Input**: Tradução de arch-v1 §25 (API, duas superfícies, compat OpenAI e Open WebUI, streaming, requisição nativa), §28 (histórico de conversa), §31 Fase 7; ADR-002. Fase 9 (2026-10-13): superfície de administração para a console — ADR-029, ADR-031, ADR-032, ADR-033, ADR-034. Fase 9, incremento 9.5 (2026-10-20): identidade Axon — ADR-037, ADR-038. Fase 9 (2026-10-21): rotação de chaves e sobreposição de `auth` na administração — ADR-040. Fase 9, incremento 9.6 (2026-11-03): impacto ambiental na administração — ADR-056. Fase 9, incremento 9.7 (2026-11-05): escopos de chave, contas e grupos por chave sem administração, apagar conta e o apagamento das conversas de um subject — ADR-057, ADR-058, ADR-059.

## Module Boundary *(mandatory)*

- **Módulo**: HTTP API — superfícies pública, privada e de administração, compatibilidade com o formato OpenAI, tradução de eventos do motor para SSE e histórico de conversa.
- **Repositório / distribuição**: `axon-ai` → `axon_ai/http/` (antes `axon_ai/api/`; renomeado para não colidir com a convenção `api.py` do ADR-012).
- **Consome (seams)**: autenticação, Principal, Execution Grant, Assistant Directory, API Key Admin e, na Fase 9, System Assistant Admin — 003, pelo `api.py` dela a partir da Fase 2 (na Fase 1, pelas formas que este módulo publicava como `Protocol`); Execution Engine (eventos) — 005; Pack Registry (introspecção) — 002; MCP Registry (CRUD e saúde) — 007, a partir da Fase 3; Model Router (verificação de saúde de modelo, "testar modelo") — 006, na Fase 9; Trace (identificador de requisição) e, na Fase 9, Usage Report, Price Book e Trace Destinations — 009, e, no incremento 9.6, Impact Report — 009; Account Admin e Login Settings — 012, na Fase 9 (no incremento 9.7, com o apagamento de contas, um grupo de cada vez e `actor_can_admin`).
- **Expõe (seams)**: **API HTTP** — `/v1` (OIDC), `/private/v1` (chave de API) e `/admin/v1` (token da console ou chave de API, grupo de administração — Fase 9) — consumida por clientes externos (Open WebUI, console 013, scripts). É o adapter primário da plataforma. Desde o incremento 9.7, expõe também o seu primeiro seam Python, em `http/api.py`: **apagamento das conversas de um subject** (`ConversationErasure`, US14) — consumido pela 011, que o liga ao apagamento de contas da 012 ([ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md)).
- **Depende de infraestrutura (via portas)**: armazenamento das conversas; relógio (expiração de conversas); saúde agregada da plataforma (porta própria, implementada pela composition root, 011). O framework HTTP é o próprio adapter.
- **Não conhece**: flows e seu estado, packs individuais, providers, políticas de tool.
- **Substituição**: preservar os endpoints e o formato compatível com OpenAI; a camada HTTP pode ser reescrita sem afetar outros módulos.
- **Insumo técnico**: [design.md](design.md); [ADR-002](../../docs/adr/ADR-002-assistant-fronteira-isolamento.md), [ADR-012](../../docs/adr/ADR-012-estilo-arquitetural-hexagonal.md), [ADR-013](../../docs/adr/ADR-013-seams-transversais-trace-e-tempo.md), [ADR-029](../../docs/adr/ADR-029-console-de-administracao-propria.md), [ADR-031](../../docs/adr/ADR-031-superficie-de-administracao.md), [ADR-032](../../docs/adr/ADR-032-assistants-de-sistema-sobrepostos-em-runtime.md), [ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md), [ADR-056](../../docs/adr/ADR-056-impacto-ambiental-estimado-pelo-ecologits.md), [ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md), [ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md), [ADR-059](../../docs/adr/ADR-059-o-que-fica-do-apagamento-e-pseudonimizado.md).

## Clarifications

### Session 2026-09-14

- Q: Como uma execução de avaliação deve fixar a data de referência? → A: Só em processo — o harness (009), montado pela composition root (011), passa a data direto ao motor; a API HTTP não aceita data de referência em nenhuma superfície e rejeita o campo com erro que o nomeia.
- Q: Quando um cliente continua uma conversa, de onde vem o histórico que a execução usa? → A: Do servidor, nas duas superfícies — a API armazena o estado e as mensagens de cada conversa e os recupera do armazenamento; na compat OpenAI, o id de conversa vai num campo extra opcional.
- Q: O que a API deve fazer quando chegam mais execuções simultâneas do que a máquina consegue atender? → A: Limite global de execuções simultâneas com fila curta e limitada (ambos configuráveis); quem espera recebe em até 2 s um evento de progresso "na fila"; com a fila cheia, 503 com indicação de quando tentar de novo.
- Q: O usuário pode apagar as próprias conversas, e por quanto tempo o servidor as guarda? → A: O usuário apaga as próprias conversas pela API, com exclusão definitiva; conversas sem atividade expiram após um prazo configurável pelo operador, com padrão de 180 dias.

### Session 2026-09-21

- Q: A autenticação é da 003, que é Fase 2. Como a API da Fase 1 trata Principal e as duas superfícies? → A: As duas superfícies são montadas como a US1 pede, e o Principal chega por uma porta que este módulo declara. Na Fase 1 a composition root (011) injeta um adapter anônimo de desenvolvimento; na Fase 2 a 003 fornece o verificador real, e nenhuma rota muda — a autenticação entra como troca de adapter, não como reescrita da API.
- Q: O id de modelo `<assistant>/<modelo>` precisa virar um Execution Grant, mas quem resolve Assistant é a 003. Como a API obtém o grant na Fase 1? → A: Este módulo publica a forma do resolvedor que exige (id de modelo + Principal → grant); a 011 injeta um resolvedor montado da configuração na Fase 1 e a 003 passa a fornecê-lo na Fase 2, satisfazendo a forma estruturalmente. Mantém a direção `008 → 003` do grafo e impede que resolução de Assistant — que é a fronteira de isolamento — caia dentro da camada HTTP.
- Q: Os eventos de progresso do motor entram no SSE já na Fase 1, mesmo a US6 sendo Fase 7? → A: Sim, como chunk com um campo extra que clientes padrão ignoram e `delta` vazio. O motor já os emite, o custo é quase zero, e é o que entrega a SC-003 (primeiro sinal em até 2 s) na fase em que o streaming nasce. O restante da US6 — progresso de tool e aviso de fila — continua nas fases deles.
- Q: Quando a execução falha depois que o SSE já abriu, o status 200 já foi enviado. O que o cliente recebe? → A: O stream fecha normalmente: um chunk final com `finish_reason` de erro e os motivos num campo extra, seguido do marcador de fim. O cliente padrão vê a resposta parcial e um encerramento limpo; quem entende o campo extra vê a causa. Nem conexão pendurada, nem evento que clientes padrão não sabem ler.

### Session 2026-09-30

- Alinhamento com a clarificação de 2026-09-30 da 003 (sem pergunta nova): a listagem de modelos contém exatamente os Assistants que o Principal resolve — `visibility` não filtra (003 FR-008) —, e a superfície privada oferece a administração de chaves de API da 003 (emissão, listagem, revogação), restrita ao grupo de administração, com 404 para os demais (003 FR-015).
- Q: Sem o registry de MCP (007, Fase 3), o que a Fase 2 da 008 entrega do CRUD de servidores MCP, do usuário e globais? → A: Nada: os endpoints de MCP entram na Fase 3, junto com a 007. A Fase 2 entrega CRUD de Assistants de usuário, listagem de modelos, requisição nativa, introspecção de packs, administração de chaves, saúde e conversas.
- Q: Que entradas o `/v1/models` devolve para cada Assistant que o Principal resolve? → A: Uma por Assistant, com id curto `<assistant>` (ex.: `geral`, `~meu-rag`), que significa "o modelo de geração declarado"; o modelo de geração e a descrição vão em campos extras que clientes padrão ignoram. O id não muda quando o operador troca o modelo. Os outros modelos da allowlist continuam aceitos no pedido (`<assistant>/<modelo>` ou `<assistant>/<provider>/<modelo>`, 003 research R5), só não são listados.
- Q: Uma conversa pertence ao subject — visível nas duas superfícies para o mesmo subject — ou ao par (subject, esquema)? → A: Ao subject (`user:caio`, `svc:…`), como os Assistants de usuário da 003: o mesmo subject lista, lê, continua e apaga as próprias conversas por qualquer das duas superfícies; qualquer outro subject recebe 404.
- Q: Que status a API devolve quando o Principal pode usar o Assistant, mas ele está indisponível (pack em erro, flow inexistente, MCP ou coleção fora do catálogo, política de usuário não atendida)? → A: 424, no formato de erro da OpenAI, com código `assistant_unavailable` e os motivos. Os SDKs não repetem 424, e ele não se confunde com sobrecarga (503) nem com cota (429). Quem não pode usar o Assistant continua recebendo 404.
- Q: Na superfície privada, quem acessa a introspecção de packs e a saúde? → A: A saúde responde a qualquer chave de API válida — o monitoramento não precisa ser administrador. A introspecção de packs, como a administração de chaves, é só do grupo de administração, com 404 para os demais. *(Status refinado pela clarificação de 2026-09-30 da 011: só item crítico leva a 503; pack, Assistant ou modelo com problema dão 200 com `degraded`.)*

### Session 2026-10-01

- Q: Quando a autenticação não consegue consultar o armazenamento de credenciais (o banco do perfil persistente fora do ar), o que a API responde? → A: 503, no formato de erro da OpenAI, com código `storage_unavailable` e mensagem fixa que nomeia o armazenamento, sem detalhe de infraestrutura. Nunca 401 — culparia a credencial — nem o 500 genérico do framework. Vale para as duas superfícies, e é o que faz a saúde de uma instância persistente com o banco fora responder 503 (011 US5 cen. 3), já que a chave do monitor mora no mesmo banco.

### Session 2026-10-02

- Q: Quando uma execução sem streaming termina com registro `error` (MCP fora do ar, falha do controller) e a resposta foi gerada, que status a API devolve? → A: Continua 502, com a resposta e os motivos no corpo — falha explícita (princípio VII) —, e **toda** resposta de falha de execução leva o cabeçalho `x-should-retry: false`: o SDK oficial da OpenAI repete 5xx automaticamente, e cada repetição rodaria o loop `agentic` de novo, inclusive tools de escrita. Execução só com registros `notice` (limite de iterações, ação inválida, corte de contexto, apontamento de validator) é sucesso: 200 com `finish_reason: "stop"`, pela gravidade do ADR-018 — em streaming e sem streaming.

### Session 2026-10-13

- Q: Como o Open WebUI deve se identificar na plataforma, para que cada usuário veja só os Assistants permitidos a ele? → A: Por SSO OIDC: Open WebUI e plataforma usam o mesmo provedor de identidade; a conexão do Open WebUI aponta para `/v1` com a autenticação `system_oauth`, que repassa o access token OAuth de cada usuário logado, e a 003 o verifica como qualquer token OIDC. O Open WebUI não filtra modelos por conta própria — a ACL da 003 é a fonte da verdade, e a lista de modelos é a do `/v1/models` com o token daquele usuário. Nenhum mecanismo de autenticação novo na API; a instalação de referência traz um provedor OIDC de desenvolvimento para a prova.
- Q: O progresso da execução (fila, recuperação, tool chamada) deve aparecer para quem usa o Open WebUI, ou só para clientes que leem o campo extra da API? → A: Também como raciocínio: cada evento de progresso sai, além do campo extra, como uma linha curta em português em `delta.reasoning_content` — que o Open WebUI mostra num bloco recolhível de "pensamento" e clientes OpenAI padrão ignoram —; o texto da resposta (`delta.content`) não muda. Refina a clarificação de 2026-09-21 (o chunk de progresso deixa de ter `delta` vazio).
- Q: O que fazer com as chamadas auxiliares que o Open WebUI dispara a cada conversa (gerar título, tags, sugestões de continuação, autocompletar)? → A: Desligá-las na instalação de referência, pela configuração do Open WebUI (sem código): a plataforma só recebe as mensagens da conversa, e o título passa a ser o começo da primeira mensagem. Cada tarefa auxiliar seria uma execução completa do Assistant, com recuperação, ocupando vaga da fila no hardware alvo.
- Q: As conversas que a plataforma criaria a cada mensagem do Open WebUI (que nunca envia id de conversa) devem ser gravadas mesmo assim? → A: Não, quando o cliente pede: o cabeçalho opcional `x-axon-store: false`, num pedido sem id de conversa, torna o pedido efêmero — a API executa e responde, mas não cria nem grava conversa e não devolve id. A conexão do Open WebUI na instalação de referência envia o cabeçalho; sem ele, tudo segue como antes (FR-013, FR-014). Evita dado pessoal duplicado e fragmentado que o usuário não vê nem apaga.
- Q: O bloco de raciocínio mostra só o nome de cada etapa. Como o usuário do Open WebUI acompanha o que a execução faz — chamadas, retornos, decisões e tempos? → A: Por uma timeline de status, no componente nativo do Open WebUI v0.12 (eventos `status` na chave `event` do chunk), ligada pelo cabeçalho opcional `x-axon-progress: status` que a conexão da instalação envia. Nesse modo, o progresso sai só como status, sem `reasoning_content`, e continua depois do primeiro texto (conferência da resposta, avisos e a linha final). Cada etapa ganha uma linha de início e uma de desfecho, com o desfecho que o motor publica (ADR-028) e o tempo que a API mede: tools chamadas e argumentos, trechos e documentos, decisões do controller e do portão, modelo e tokens. Nunca vai texto de trecho, conteúdo de resultado de tool nem texto de erro de tool. Sem o cabeçalho, vale a clarificação anterior.

### Session 2026-10-20

- Q: Quais os nomes dos cabeçalhos e da chave de extensão depois do renome da plataforma? → A: `x-axon-store` e `x-axon-progress` (eram `x-ai-core-store` e `x-ai-core-progress`), e a chave de extensão nos chunks e no envelope de erro, `x_axon` (era `x_ai_core`; ADR-037, item 2). Os valores e o comportamento não mudam. As referências a esses cabeçalhos nesta spec passam ao nome novo.
- Q: O que acontece com um pedido que ainda manda um cabeçalho antigo? → A: É recusado com 400 (`invalid_header`), antes de qualquer execução, com `param` igual ao cabeçalho antigo e a mensagem citando o novo (`x-ai-core-store` → `x-axon-store`), também quando o novo vem junto. Ignorá-lo como cabeçalho desconhecido faria um cliente que pede para não gravar ter a conversa gravada sem saber (princípio VII). É a segunda concessão de diagnóstico do renome, ao lado da recusa das variáveis `AI_CORE_*` no boot (decisão do mantenedor de 2026-10-20, dentro do corte seco do ADR-037: o nome antigo não é aceito, só explicado).
- Q: Qual o título da API no documento OpenAPI? → A: "Axon" (era "ai-core"; ADR-037, item 2).
- Q: Como a console sabe se a instalação tem marca própria (ADR-038)? → A: `GET /admin/v1/me` ganha `instance.custom` (aditivo): `true` quando a instalação definiu um nome diferente do padrão "Axon" ou um logotipo; `false` quando o lugar principal é o Axon. O nome padrão da marca da instalação passa de "Agentic" a "Axon". Quem decide se a instalação definiu nome ou logotipo é a composição (011), a partir da configuração que ela já lê; a 008 só publica.
- Q: Quem acompanha a troca nesta passada? → A: A fixture do pedido do Open WebUI v0.12 (os cabeçalhos da conexão), os testes e os documentos vivos da 008 e o `specs/README.md`. A conexão real do Open WebUI na instalação muda na passada dela; a console passa a usar o `custom` na passada da 013 (a validação do `me` na console ignora a chave nova até lá).

### Session 2026-10-21

- Q: A rotação de chave também deve existir na superfície privada, ou só em `/admin/v1`? → A: Só em `/admin/v1` (ADR-031, item 5: a privada não ganha rotas); uma automação com chave de admin já alcança a administração. Na privada, só o campo aditivo `rotated_at` na listagem e a recusa do grupo de administração na emissão, que vem da 003.

### Session 2026-10-22

- Q: Verificação do Open WebUI v0.12 que o [ADR-044](../../docs/adr/ADR-044-imagens-na-conversa.md) pede antes da passada (2026-10-22, contra um stub OpenAI-compatível)? → A: (a) `![alt](data:image/png;base64,…)` renderiza na mensagem do assistente, também com 480 KB de data URI; (b) o histórico do turno seguinte devolve o data URI intacto (PNG de 360 KB com CRC válido) — o Open WebUI só o trocaria por URL própria com `ENABLE_CHAT_RESPONSE_BASE64_IMAGE_URL_CONVERSION=true`, desligada por padrão e ausente da instalação; (c) o anexo do usuário chega como `content: [{type: text}, {type: image_url, image_url: {url: data:…}}]`, com os mesmos bytes do arquivo, e é reenviado igual nos turnos seguintes; (d) 400 e 413 aparecem com o `error.message` num aviso e numa caixa de erro no lugar da resposta. Os itens 7 e 9 do ADR valem como estão.
- Q: Como a API aceita imagem do usuário (item 5)? → A: `content` em partes `text` e `image_url`, só em data URI dos tipos dos contratos. A última mensagem do usuário é validada antes de qualquer custo, com 400 e `param` apontando a parte: URL que não é data URI (`image_url_not_allowed`), tipo fora da lista (`unsupported_image_type`), base64 inválido (`invalid_image`), acima de `AXON_MAX_INPUT_IMAGE_BYTES` (`image_too_large`), mais de `AXON_MAX_INPUT_IMAGES` (`too_many_images`) e, depois do grant, o papel `generation` sem `vision` (`vision_unsupported`, nomeando o Assistant). Só imagem vale como pergunta; parte de outro tipo na pergunta é 400.
- Q: E as mensagens anteriores (item 7)? → A: Nunca travam a conversa: imagem de usuário vira `[imagem <id> enviada pelo usuário]`, de assistente — no markdown `![…](data:…)` ou em partes `image_url` — vira `[imagem <id> mostrada ao usuário]`, sem `alt`; imagem ilegível ou de tipo fora da lista vira a marca sem id. Só a última mensagem do assistente guarda os bytes (os candidatos do motor); parte de tipo desconhecido no histórico é ignorada.
- Q: Qual o teto do corpo (item 6)? → A: `AXON_MAX_REQUEST_BYTES` (32 MiB), em toda rota com corpo JSON: pelo `Content-Length` declarado ou contando enquanto lê, 413 `request_too_large` antes de decodificar.
- Q: Como a resposta entrega as imagens das tools (item 9)? → A: Depois do texto, em markdown com data URI, cada uma em parágrafo próprio (`alt` limpo, ou "imagem"); em streaming, retidas e emitidas num token depois do último; `x_axon.attachments` traz `id`, `mime` e `size_bytes` nos dois modos.
- Q: E a conversa guardada no Axon? → A: As imagens das tools e as do usuário vão para `http.attachments` (migração `002`), presas à mensagem e levadas pela cascata e pela expiração da conversa; o texto guarda a marca, não o data URI. A leitura da conversa traz os metadados em cada mensagem; `GET /v1/conversations/{id}/attachments/{attachment_id}` devolve os bytes com o tipo, `no-store` e `nosniff`, e 404 para outro dono. No turno seguinte, as imagens da última resposta são lidas do banco.
- Q: A administração e o Assistant de usuário passam a declarar `vision`? → A: Sim, na forma do YAML (003): o papel é `provider/modelo` ou `{model, vision: true}`, no corpo e na resposta das sobreposições de `models` e dos Assistants de usuário; a visão de Assistant de sistema mostra o `vision` do YAML e o efetivo nessa forma.

### Session 2026-10-28

- Q: No Open WebUI, o `[n]` das respostas com citação é texto puro e não há lista de referências. Como as citações aparecem lá? → A: Como fontes nativas do Open WebUI v0.12, ligadas pelo cabeçalho opcional `x-axon-citations: sources` que a conexão da instalação envia ([ADR-051](../../docs/adr/ADR-051-link-da-citacao-e-fontes-no-open-webui.md)). Em streaming, depois do último texto e antes do chunk final, cada citação sai como evento `source` na chave `event`, na ordem do `[n]`, com o `chunk_id` como id, a legenda `Documento — seção, p. N` e, quando a citação traz `url` `http(s)`, o link (`url`). O chip do `[n]` abre o detalhe da fonte, com o nome ligado ao original, e a lista "N Fontes" é colapsável. Sem `embed_url`: o painel lateral do Open WebUI é um iframe com `sandbox`, e o Chrome não mostra PDF nele (verificado no dev). Sem o cabeçalho, ou sem streaming, nada muda: as citações seguem em `x_axon.citations`, que passa a levar a `url`.
- Q: Como um gráfico que uma tool devolveu aparece no Open WebUI ([ADR-052](../../docs/adr/ADR-052-graficos-na-conversa.md))? → A: Em três formas, todas escritas pela API a partir do `Chart` do contrato 001 — dados, nunca HTML de fora: (1) uma tabela em `<details>` depois do texto (e antes das imagens), sempre, em streaming e sem, na conversa gravada e no histórico; (2) com `x-axon-charts: embeds` e streaming, **um** evento `embeds` do Open WebUI com uma página por gráfico (ECharts, tema pelo `prefers-color-scheme`, altura por `postMessage`), depois da cauda de texto e antes das fontes e do chunk final; (3) o `Chart` em JSON em `x_axon.charts`.
- Q: De onde a página carrega o ECharts? → A: Da própria plataforma: `GET /static/echarts/6.1.0/<arquivo>` (o `echarts.min.js` e o locale pt-BR vendorizados, com licença) e `GET /static/charts/<impressão>/axon-chart.js` (o desenhista), públicas, imutáveis, com CORS aberto e `integrity` na página. A página não tem script inline: a especificação vai num `<script type="application/json">`. O endereço base é o que a 011 informa; sem ele, o `embeds` não sai e fica a tabela.

### Session 2026-11-03

- Q: Como a console lê o impacto ambiental? → A: Por `GET /admin/v1/impact`, ao lado de `/usage`, com os parâmetros `from`, `to`, `tz`, `grain` (`day`, `week`, `month`, `quarter`, `semester`), `by` (`model` ou `assistant`) e `origin` (os mesmos do uso), sobre o seam Impact Report da 009, sem regra própria ([ADR-056](../../docs/adr/ADR-056-impacto-ambiental-estimado-pelo-ecologits.md)). Os números vão como texto decimal, como no uso, e a resposta traz o método: versão do EcoLogits, fator e anos da árvore.

### Session 2026-11-05

- Q: Que resposta recebe um `DELETE /admin/v1/users/{u}` em que algum módulo falhou (a conta fica em apagamento e repetir retoma)? → A: 503 com o código `deletion_incomplete` no envelope de erro, o relatório parcial em `report` (o mesmo formato do 200, com `complete: false`) e `Retry-After: 5`. A falha é da plataforma e passageira, e repetir é seguro porque cada módulo é idempotente.
- Q: Uma chave `users` sem administração pode ler as contas e o grupo de administração? → A: Sim, lê tudo como um admin — listas, conta e grupos, inclusive os de administração —; só as escritas que tocam o grupo de administração ou uma conta dele são recusadas com 403. Um filtro esconderia contas que existem (o provisionamento tentaria criá-las) e quebraria a contagem e o cursor; nenhuma dessas visões traz segredo.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Cliente compatível com OpenAI conversa em streaming (Priority: P1)

Um cliente que fala o formato de chat completions da OpenAI envia mensagens e recebe a resposta em streaming SSE, no formato de chunk da OpenAI, nas duas superfícies. Sem streaming, recebe a resposta completa.

**Why this priority**: Fase 1. Streaming entra desde o início; retrofit é caro.

**Independent Test**: Usar um cliente OpenAI padrão apontado para a plataforma; o streaming funciona sem adaptação.

**Acceptance Scenarios**:

1. **Given** uma requisição com `stream: true`, **When** processada, **Then** o cliente recebe chunks SSE no formato OpenAI e o marcador de fim.
2. **Given** `stream: false`, **When** processada, **Then** o cliente recebe uma resposta completa no formato OpenAI.
3. **Given** uma geração longa, **When** em andamento, **Then** a conexão permanece viva até o fim.

---

### User Story 2 - Assistants aparecem como modelos (Priority: P1)

A listagem de modelos devolve cada Assistant que o Principal resolve como um "model" com id `<assistant>` — o Assistant com o seu modelo de geração declarado, que vai num campo extra, junto com a descrição. Escolher o id seleciona o Assistant; um cliente que conhece a allowlist pode pedir outro modelo dela com `<assistant>/<modelo>` ou `<assistant>/<provider>/<modelo>`, que é aceito mas não listado.

**Why this priority**: É o encaixe com Open WebUI sem interface custom: o usuário escolhe o ambiente isolado no dropdown de modelo.

**Independent Test**: Listar modelos com dois Principals diferentes; as listas refletem exatamente a ACL.

**Acceptance Scenarios**:

1. **Given** um Principal público, **When** lista modelos, **Then** vê exatamente os Assistants que resolve: os públicos que aceitam seu esquema e os privados cujo `allow` o nomeia, por subject ou grupo (003 FR-008).
2. **Given** um id de modelo de Assistant privado, **When** um Principal não autorizado o usa, **Then** recebe 404 idêntico ao de id inexistente.

---

### User Story 3 - Requisição nativa que só restringe (Priority: P2)

Além da compat OpenAI, a API aceita uma requisição nativa com Assistant, mensagens e streaming. Campos que ampliariam capacidades (packs, servidores MCP, provider, tools do cliente) são rejeitados.

**Why this priority**: Deixa explícito na interface o princípio IV.

**Independent Test**: Enviar requisições nativas com cada campo proibido; todas são rejeitadas com erro que nomeia o campo.

**Acceptance Scenarios**:

1. **Given** uma requisição nativa com `mcp_servers`, **When** recebida, **Then** é rejeitada antes de qualquer execução.

---

### User Story 4 - Usuário gerencia Assistants e MCPs próprios (Priority: P2)

Na superfície pública, o usuário lista e cria Assistants próprios e MCPs próprios. Os Assistants de usuário entram na Fase 2; os MCPs próprios, na Fase 3, com o registry da 007.

**Why this priority**: Níveis 1 e 2 de extensão (ADR-003).

**Independent Test**: Criar um Assistant e um MCP de usuário pela API e usá-los numa conversa.

**Acceptance Scenarios**:

1. **Given** um usuário autenticado, **When** cria um MCP próprio e um Assistant que o usa, **Then** o Assistant aparece na sua listagem de modelos (Fase 3).
2. **Given** um usuário autenticado, **When** cria, lê, atualiza ou remove um Assistant próprio pela API, **Then** a operação segue as regras da 003 (política por grupo, prefixo `~`, 404 para nome alheio) e o Assistant criado aparece na sua listagem de modelos (Fase 2).

---

### User Story 5 - Operação pela superfície privada (Priority: P2)

Na superfície privada, o operador consulta packs (introspecção), administra chaves de API, gerencia MCPs globais e consulta a saúde do sistema. MCPs globais entram na Fase 3, com a 007; o resto, na Fase 2.

**Why this priority**: Diagnóstico e administração sem acesso ao host.

**Independent Test**: Consultar packs com um pack em erro; a resposta mostra o erro.

**Acceptance Scenarios**:

1. **Given** um pack em erro, **When** o operador consulta packs com uma chave do grupo de administração, **Then** vê status e mensagem de erro; **Given** uma chave fora do grupo, **When** consulta packs, **Then** recebe 404.
2. **Given** uma chave do grupo de administração, **When** o operador emite, lista ou revoga chaves pela API, **Then** a operação segue a 003 — a chave em claro aparece só na emissão, e a revogada é recusada na requisição seguinte; uma chave fora do grupo recebe 404.
3. **Given** qualquer chave de API válida, **When** consulta a saúde, **Then** recebe o estado agregado da plataforma (011): 200 quando `ok` ou `degraded`, 503 quando `down` (011 FR-012).
4. **Given** o armazenamento de credenciais inacessível, **When** qualquer requisição chega — inclusive a de saúde —, **Then** recebe 503 com código `storage_unavailable`, e não 401 (FR-021).
5. **Given** uma chave do grupo de administração, **When** o operador cria, lista, altera e remove MCPs globais pela API, **Then** a operação segue a 007 e os servidores do arquivo do operador aparecem como somente leitura (409 ao alterar); **Given** uma chave fora do grupo, **When** usa qualquer rota de MCP global, **Then** recebe 404 (Fase 3).

---

### User Story 6 - Progresso visível durante a execução (Priority: P2)

Eventos intermediários do motor (tool chamada, recuperação em curso) e a espera na fila são emitidos no stream como metadados, que clientes compatíveis podem ignorar, e como uma linha curta de raciocínio (`delta.reasoning_content`), que o Open WebUI mostra num bloco recolhível sem misturar com a resposta.

**Why this priority**: No hardware alvo, gerar pode levar dezenas de segundos; sem feedback, parece travado.

**Independent Test**: Numa execução agêntica, o stream contém eventos de progresso antes dos tokens de resposta; um cliente OpenAI padrão continua funcionando.

**Acceptance Scenarios**:

1. **Given** uma execução que chama uma tool, **When** em streaming, **Then** o stream contém um evento de progresso nomeando a tool.
2. **Given** todas as vagas de execução ocupadas, **When** uma requisição em streaming entra na fila, **Then** recebe em até 2 segundos um evento de progresso "na fila" e, ao ganhar a vaga, segue normalmente.
3. **Given** vagas e fila cheias, **When** chega uma requisição nova, **Then** ela é recusada com 503 e indicação de quando tentar de novo, antes de qualquer chamada de modelo.
4. **Given** uma execução em streaming pelo Open WebUI, **When** o motor emite progresso, **Then** cada evento anterior ao texto da resposta aparece como uma linha de raciocínio em português (`delta.reasoning_content`), nenhuma linha de raciocínio vem depois do primeiro texto, o texto da resposta não contém nenhuma delas, e um cliente OpenAI padrão recebe a mesma resposta que receberia sem o progresso.
5. **Given** uma execução em streaming com o cabeçalho `x-axon-progress: status`, **When** o motor emite progresso e desfechos de etapa, **Then** cada um sai como evento `status` do Open WebUI (`event`), com o início de etapa `done: false` e o desfecho `done: true`. A timeline nomeia tools e argumentos, trechos e documentos, as decisões e o modelo, com tempos, e segue depois do primeiro texto até uma linha final `done: true`. Nenhum `reasoning_content` sai, o texto da resposta não muda, e um valor de cabeçalho fora de `reasoning`/`status` é recusado com 400 antes de qualquer execução.
6. **Given** uma execução em streaming com o cabeçalho `x-axon-citations: sources` cuja resposta tem citações, **When** a execução termina, **Then** cada citação sai, depois do último texto e antes do chunk final, como evento `source` do Open WebUI, na ordem do `[n]`, com `delta: {}`, a legenda da citação e o link `http(s)` dela quando houver. O texto da resposta não muda, e um valor de cabeçalho fora de `none`/`sources` é recusado com 400 antes de qualquer execução.

---

### User Story 7 - Conversa armazenada e retomada no servidor (Priority: P2)

Cada conversa — estado e mensagens — fica armazenada pelo subject do Principal e pelo Assistant, separada do estado de execução; o mesmo subject a alcança pelas duas superfícies. Nas duas superfícies, o cliente continua uma conversa enviando o id dela e a mensagem nova; o servidor carrega o histórico do armazenamento. Cada Principal lista e lê as próprias conversas.

**Why this priority**: Fase 2; histórico é domínio da aplicação, não do motor. Com o histórico no servidor, a conversa sobrevive a reinícios e o cliente não consegue forjar respostas anteriores do assistente.

**Independent Test**: Iniciar uma conversa, reiniciar o serviço, continuá-la enviando só o id e a mensagem nova, e ler a conversa completa pela API.

**Acceptance Scenarios**:

1. **Given** uma requisição sem id de conversa, **When** processada, **Then** uma conversa nova é criada, a troca é armazenada e o id da conversa volta na resposta.
2. **Given** uma conversa existente, **When** o cliente envia o id e uma mensagem nova, em qualquer das duas superfícies, **Then** a execução usa o histórico armazenado mais a mensagem nova, e a nova troca é armazenada.
3. **Given** o serviço reiniciado, **When** o cliente continua a conversa pelo id, **Then** o histórico anterior está preservado.
4. **Given** um id de conversa de outro Principal ou inexistente, **When** usado, **Then** a resposta é 404.
5. **Given** um Principal, **When** lista ou lê conversas, **Then** vê só as próprias, com estado e mensagens.
6. **Given** uma conversa própria, **When** o Principal a apaga, **Then** estado e mensagens são removidos em definitivo, e listagem, leitura e continuação por aquele id passam a responder 404.
7. **Given** uma conversa sem atividade há mais tempo que o prazo de retenção (180 dias por padrão), **When** a expiração roda, **Then** a conversa é apagada como na exclusão pelo usuário.

---

### User Story 8 - Open WebUI conectado (Priority: P3)

Open WebUI se conecta pela compat OpenAI na superfície pública: o usuário entra no Open WebUI pelo mesmo provedor OIDC da plataforma, e a conexão repassa o token dele ao `/v1` (autenticação `system_oauth` do Open WebUI). Os Assistants permitidos àquele usuário aparecem como modelos e conversam em streaming.

**Why this priority**: Fase 7. A API não depende da interface (princípio XI).

**Independent Test**: Instalação com um provedor OIDC de desenvolvimento e o Open WebUI com SSO nele e a conexão `system_oauth` apontando para `/v1`; dois usuários de grupos diferentes entram e conversam com um Assistant público.

**Acceptance Scenarios**:

1. **Given** Open WebUI configurado, **When** o usuário abre o seletor de modelos, **Then** vê apenas os Assistants permitidos.
2. **Given** dois usuários com permissões diferentes logados no Open WebUI, **When** cada um abre o seletor de modelos, **Then** cada um vê exatamente os Assistants que o próprio token resolve no `/v1/models` — nenhum vê os do outro.
3. **Given** um Assistant público, **When** o usuário conversa pelo Open WebUI, **Then** a resposta chega em streaming, sem nenhum código de interface customizado.
4. **Given** a instalação de referência, **When** o usuário envia uma mensagem pelo Open WebUI, **Then** a plataforma recebe uma única execução — nenhuma chamada auxiliar de título, tags, sugestões ou autocompletar.
5. **Given** a conexão do Open WebUI com o cabeçalho `x-axon-store: false`, **When** o usuário conversa, **Then** nenhuma conversa é criada nem gravada na plataforma, e a listagem de conversas daquele subject não muda.

---

### User Story 9 - Administração pela superfície de administração (Priority: P2)

A superfície `/admin/v1` reúne o que a console (013) usa e o que a automação sem console usa com chave de API: quem sou
eu; Assistants de sistema com a configuração efetiva e as sobreposições (gravar, descartar, testar modelo); MCPs globais;
uso e custo; preços; Langfuse e captura de conteúdo; contas, grupos e ajustes de login. Só o grupo de administração
alcança essas rotas; os demais recebem 404, e credencial inválida recebe 401 ([ADR-031](../../docs/adr/ADR-031-superficie-de-administracao.md)).

**Why this priority**: A console não tem lógica própria (ADR-029); sem essas rotas ela não existe, e a instalação sem
console perde a administração por automação.

**Independent Test**: Com um token de admin da console e com uma chave de API de admin, percorrer as rotas de
administração; com um token de não admin, todas respondem 404; com um token do Open WebUI, 401.

**Acceptance Scenarios**:

1. **Given** um token da console de um admin, **When** pede `GET /admin/v1/me`, **Then** recebe o subject e os grupos;
   **Given** um não admin, **Then** recebe 404.
2. **Given** um Assistant com `overrides: [models]`, **When** um admin grava a sobreposição com a versão que leu,
   **Then** recebe a configuração efetiva nova; **Given** uma versão desatualizada, **Then** recebe 409 sem gravar.
3. **Given** uma sobreposição fora da allowlist, **When** gravada, **Then** recebe 422 que nomeia o campo, no envelope de
   erro da plataforma.
4. **Given** uso registrado, **When** um admin consulta o uso por período, fuso e agrupamento, **Then** recebe séries
   diárias, totais e as marcas de "sem preço" calculadas pela 009.
5. **Given** a chave secreta do Langfuse gravada, **When** um admin consulta os ajustes, **Then** a resposta diz que a
   chave existe e de onde vem, e não traz o valor.
6. **Given** um admin, **When** cadastra uma conta com senha temporária, **Then** a resposta traz a senha uma única vez;
   nenhuma outra resposta a repete.
7. **Given** um token emitido para o Open WebUI a um admin, **When** chega a `/admin/v1`, **Then** recebe 401.

---

### User Story 10 - Identidade Axon: a API com o nome da plataforma (Priority: P2)

A plataforma passa a se chamar Axon (ADR-037). Quem integra configura os cabeçalhos `x-axon-store` e `x-axon-progress`, lê a extensão `x_axon` e vê a API documentada como "Axon". Um cliente que ainda manda o cabeçalho antigo recebe um erro que diz o nome novo, em vez de ter o pedido atendido de outro jeito. A console fica sabendo se a instalação tem marca própria, para decidir entre o lockup Axon e a atribuição "com Axon" (ADR-038).

**Why this priority**: Os cabeçalhos são a configuração da conexão do Open WebUI; um nome antigo ignorado faria conversas serem gravadas sem pedido. P2 porque o comportamento da API não muda, só os nomes, mais um campo aditivo.

**Independent Test**: Um pedido com `x-axon-store: false` é efêmero e um com `x-axon-progress: status` recebe a timeline; o mesmo pedido com `x-ai-core-store` ou `x-ai-core-progress` recebe 400 que nomeia o cabeçalho antigo e cita o novo; o `me` traz `instance.custom` falso com o nome padrão e verdadeiro com nome ou logotipo da instalação.

**Acceptance Scenarios**:

1. **Given** um pedido com `x-axon-store: false` e sem id de conversa, **When** chega a qualquer das duas entradas de chat, **Then** é efêmero, como antes.
2. **Given** um pedido em streaming com `x-axon-progress: status`, **When** a execução emite progresso, **Then** ele sai na timeline de status, como antes.
3. **Given** um pedido com `x-ai-core-store` ou `x-ai-core-progress`, com ou sem o cabeçalho novo junto, **When** chega a qualquer das duas entradas de chat, **Then** recebe 400 `invalid_header` antes de qualquer execução, com `param` igual ao cabeçalho antigo e a mensagem citando o novo.
4. **Given** um chunk com extensão ou um erro com detalhe da plataforma, **When** o cliente o lê, **Then** a chave de extensão é `x_axon`.
5. **Given** a documentação da API, **When** o cliente a pede, **Then** o título é "Axon".
6. **Given** uma instalação sem nome nem logotipo próprios, **When** um admin pede `GET /admin/v1/me`, **Then** `instance` traz o nome "Axon" e `custom: false`; **Given** um nome próprio ou um logotipo, **Then** `custom: true`.

---

### User Story 11 - Chaves rotacionáveis e acesso de Assistants pela administração (Priority: P2)

Um admin, pela console ou por automação com chave, rotaciona o segredo de uma chave de API e recebe a chave nova uma
única vez; a listagem mostra quando cada chave foi rotacionada. Na emissão, a administração recusa, nomeando o campo, o
nome de sistema fora do padrão e o grupo de administração. Para um Assistant de sistema que libera `auth`, o admin grava,
descarta e consulta no histórico a sobreposição de quem pode usá-lo, e vê na visão do Assistant o `auth` do YAML e o que
vale. A tela escolhe sistemas e grupos pelo que a administração já lista — chaves e grupos —, sem rota nova
([ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md); 003 US12 e US13).

**Why this priority**: A console (013) não tem lógica própria (ADR-029): sem essas rotas, a tela de chaves e a aba de
acesso não existem, e a automação sem console não rotaciona.

**Independent Test**: Com uma chave de admin, emitir uma chave para `svc:relatorios`, rotacioná-la pela administração e
ver a antiga recusada e a nova aceita na superfície privada; gravar `auth` num Assistant que a libera e ver o efetivo na
visão; com um não admin, as rotas novas respondem o 404 de rota inexistente.

**Acceptance Scenarios**:

1. **Given** uma chave ativa, **When** um admin pede a rotação dela, **Then** recebe a chave com o mesmo identificador, o
   instante da rotação e a chave em claro nova — a única resposta que a traz; a listagem seguinte mostra o instante da
   rotação, sem chave nem hash.
2. **Given** uma chave revogada, **When** um admin pede a rotação, **Then** recebe 409 com código próprio de chave
   revogada, distinto do conflito de versão; **Given** um identificador inexistente, **Then** 404.
3. **Given** a emissão com `svc:Relatorios` ou com o grupo de administração, **When** chega à administração, **Then**
   recebe 422 com `param` igual a `subject` ou `groups` e a mensagem da 003.
4. **Given** um Assistant com `overrides: [auth]`, **When** um admin grava `schemes` e `allow` com a versão que leu,
   **Then** recebe a visão com o `auth` efetivo novo; versão desatualizada → 409 de versão; `*` num privado, `schemes`
   ou `allow` vazios → 422 com `param` `auth.schemes` ou `auth.allow`; seção não liberada → 422 com `param` `auth`.
5. **Given** a sobreposição de `auth` gravada, **When** um admin a descarta com a versão, **Then** a visão volta ao YAML,
   e o histórico traz a gravação e o descarte com o conteúdo de `auth`.
6. **Given** qualquer Assistant de sistema, **When** um admin pede a visão, **Then** ela traz o `auth` do YAML e o
   efetivo, inclusive quando `auth` não está liberado (só leitura).
7. **Given** um Principal fora do grupo de administração, **When** chama qualquer rota nova, **Then** recebe o 404 de
   rota inexistente; toda resposta delas tem `Cache-Control: no-store`.

---

### User Story 12 - Impacto ambiental pela administração (Priority: P2)

Um admin, pela console ou por automação com chave, consulta o impacto ambiental das chamadas de modelo num período, com
o grão, o agrupamento e a origem que escolher, e recebe o que a 009 calcula: baldes, totais com faixa, período anterior,
linhas por modelo ou Assistant, cobertura e árvores para compensar ([ADR-056](../../docs/adr/ADR-056-impacto-ambiental-estimado-pelo-ecologits.md); 009 US9).

**Why this priority**: A página Meio ambiente e a célula Emissões da console (013) não existem sem a rota; a console
não tem lógica própria (ADR-029).

**Independent Test**: Com chamadas estimadas em dois meses, pedir o impacto por mês e por modelo com uma chave de admin
e conferir os números com o seam da 009; com um não admin, 404 de rota inexistente; com `grain=day` e 400 dias, 422 que
nomeia `grain`.

**Acceptance Scenarios**:

1. **Given** chamadas estimadas, **When** um admin pede `GET /admin/v1/impact` com período, fuso, grão, agrupamento e
   origem, **Then** recebe os baldes, os totais e os do período anterior, as linhas, a cobertura, as árvores e o método,
   com os números como texto decimal.
2. **Given** um parâmetro inválido — grão ou agrupamento desconhecido, fuso inexistente, `from` depois de `to`, ou o grão
   `day` acima de 366 dias —, **When** pedido, **Then** recebe 422 que nomeia o parâmetro.
3. **Given** a estimativa desligada pela instalação, **When** um admin pede o impacto, **Then** recebe 200 com
   `enabled: false` e nenhum número, para a console explicar.
4. **Given** um Principal fora do grupo de administração, **When** pede a rota, **Then** recebe o 404 de rota
   inexistente; a resposta de quem administra tem `Cache-Control: no-store`.

---

### Edge Cases

- Execução sem streaming com MCP do Assistant fora do ar: a resposta é gerada sem a tool, o registro `McpUnavailable` é `error`, e a API responde 502 com a resposta, os motivos e `x-should-retry: false` — o SDK oficial não repete.
- Cliente desconecta no meio do stream: a execução é cancelada (spec 005).
- Requisição OpenAI com `tools`/`functions`: rejeitada (ampliação de capacidade).
- Parâmetros de amostragem: aceitos dentro dos limites do Assistant.
- Id de modelo sem a parte `/<modelo>`: usa o modelo de geração default do Assistant.
- Requisição com campo de data de referência, em qualquer superfície: rejeitada com erro que nomeia o campo (FR-012).
- Cliente compatível com OpenAI que não devolve o id de conversa: cada requisição abre uma conversa nova — o comportamento padrão da OpenAI é preservado.
- Requisição com id de conversa que também traz as mensagens anteriores (cliente que sempre envia o histórico completo): só a última mensagem de usuário entra na execução; mensagens de assistente ou de tool enviadas pelo cliente são descartadas, porque o histórico armazenado é a fonte de verdade.
- Id de conversa usado com um Assistant diferente daquele da conversa: rejeitado com erro explícito, antes de qualquer execução.
- Edição de uma mensagem anterior pelo cliente (ramificação da conversa): não suportada na v1; o cliente abre uma conversa nova.
- Histórico armazenado maior que o teto de tokens do grant: o motor corta o contexto enviado ao modelo (005 FR-011); o armazenado não é alterado.
- Cliente desconecta enquanto espera na fila: a requisição sai da fila sem ocupar vaga.
- Requisição sem streaming que excede o tempo máximo de espera na fila: recusada com 503 e indicação de quando tentar de novo.
- Limite por minuto excedido (003), sobrecarga global e Assistant indisponível são respostas distintas: 429 para o par (Principal, Assistant), 503 para a plataforma, 424 para o Assistant autorizado que não pode executar — este último só para quem o resolveria; para os demais, 404.
- Conversa apagada enquanto uma execução dela está em andamento: a exclusão prevalece; a resposta chega ao cliente, mas a troca não é gravada.
- Pedido de exclusão de conversa de outro Principal ou inexistente: 404, sem revelar se ela existe.
- Open WebUI repassa um token expirado ou de outro emissor: a API responde 401 no formato de erro da OpenAI, como para qualquer cliente; a interface mostra o erro, e o usuário entra de novo — a API não renova tokens.
- Pedido com `x-axon-store: false` e id de conversa: recusado com 400 que nomeia o cabeçalho, antes de qualquer execução — continuar uma conversa armazenada sem gravá-la é contraditório. Valor do cabeçalho diferente de `true` ou `false`: 400 que nomeia o cabeçalho.
- Cabeçalho antigo com valor vazio ou inválido: recusado pela mesma regra do cenário 3 da US10; a presença do nome antigo basta.
- Instalação que define `AXON_DISPLAY_NAME=Axon` sem logotipo: `custom: false` — o lugar principal já é o Axon, e a atribuição não aparece (ADR-038).
- Chave de API emitida com o subject de um usuário alcança as conversas e os Assistants dele: emitir chaves é poder do grupo de administração (003 FR-015), e a conversa pertence ao subject, não à superfície.
- Rota de administração pedida por um não admin: 404 idêntico ao de rota inexistente; a existência da administração não vaza.
- Dois admins gravam a mesma sobreposição ou o mesmo ajuste: o segundo recebe 409 com a versão atual; nada é sobrescrito.
- Gravar a chave secreta do Langfuse sem chave mestra na instalação: 409 que explica a falta, sem gravar.
- Campo de ajuste definido pela instalação: escrita recusada com 409 que nomeia o campo e a origem.
- Admin que rotaciona pela administração a chave com que está autenticado: a resposta traz a chave nova; a requisição
  seguinte com a antiga recebe 401 (credencial inválida), como qualquer chave que deixou de valer.
- Rotação pedida com corpo: o corpo é ignorado se vazio; campo desconhecido → 422 nomeando o campo.
- Superfície privada: não ganha rota de rotação nem muda de forma (ADR-031, item 5; clarificação de 2026-10-21) — só o
  campo aditivo `rotated_at` na listagem; a recusa do grupo de administração na emissão vale também nela, porque é regra
  da 003 para toda emissão com ator (003 FR-036).

### User Story 13 - Contas e grupos por uma chave com escopo (Priority: P2)

Um sistema de provisionamento recebe uma chave com o escopo `users`, sem o grupo de administração. Com ela, cria, altera,
desativa e apaga contas, põe e tira uma conta de um grupo, cria grupos e define membros — e não alcança mais nada: nem
preços, nem chaves, nem sobreposições, nem a inferência. Uma chave só de `inference` conversa e não administra nada. Um
admin escolhe os escopos ao emitir uma chave e os vê na listagem ([ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md),
[ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md)).

**Why this priority**: É o pedido que abriu o incremento: provisionar contas pela API sem dar a administração inteira a
quem provisiona. Sem o portão por escopo, o escopo da 003 não restringe nenhuma rota que a 008 serve.

**Independent Test**: Um admin emite uma chave `users` para `svc:provisionamento`. Com ela: criar `ana`, pô-la em
`equipe`, tirá-la e apagá-la funcionam; `GET /admin/v1/keys`, `GET /admin/v1/prices` e `POST /private/v1/chat/completions`
respondem 404 de rota inexistente; pôr `ana` no grupo de administração responde 403 nomeando o grupo. Uma chave
`inference` conversa e recebe 404 em `/admin/v1/users`.

**Acceptance Scenarios**:

1. **Given** uma chave só com `users`, **When** chama qualquer rota de `/admin/v1/users*`, `/admin/v1/groups*` ou
   `GET /admin/v1/me`, **Then** a rota responde como para um admin, desde que não escreva no grupo de administração
   nem numa conta dele — as leituras (listas, conta, grupos) mostram tudo, inclusive o que é de administração;
   **When** chama qualquer outra rota de `/admin/v1` ou qualquer rota da privada que não seja `/health`, **Then** recebe
   o 404 de rota inexistente, sem que nenhum seam seja chamado.
2. **Given** uma chave só com `inference`, **When** conversa por `/private/v1/chat/completions`, `POST /private/v1/chat`,
   lista `/private/v1/models` ou as próprias conversas, **Then** funciona como hoje; **When** chama qualquer rota de
   `/admin/v1`, `/private/v1/packs`, `/private/v1/admin/keys*` ou `/private/v1/mcp*`, **Then** recebe 404.
3. **Given** uma chave `users` sem administração, **When** cria, altera, redefine a senha, desativa, reativa, desfaz o
   Google ou apaga uma conta que está no grupo de administração, ou põe ou tira alguém desse grupo ou define os membros
   dele, **Then** recebe 403 que nomeia o campo (`username`, `groups`, `group`, `name` ou `members`) e nada muda; apagar o grupo de
   administração continua 409 `protected_group` para qualquer ator (012 FR-011), também sem mudança.
4. **Given** um admin, **When** emite uma chave por `POST /admin/v1/keys` com `scopes: ["users"]`, **Then** a chave nasce
   com esse escopo e a resposta o mostra; **When** omite `scopes`, **Then** a chave nasce com `["inference"]`; **When**
   pede `admin` ou um escopo desconhecido, **Then** recebe 422 que nomeia `scopes`. As listagens de chaves, nas duas
   superfícies, mostram os escopos de cada uma.
5. **Given** uma chave qualquer, **When** pede `GET /admin/v1/me` com um escopo que a alcança, **Then** a resposta traz
   os escopos da chave; **Given** o token da console, **Then** `scopes` vem nulo.
6. **Given** um admin ou uma chave `users`, **When** pede `DELETE /admin/v1/users/ana`, **Then** recebe 200 com o
   relatório do apagamento — o que a identidade e cada módulo apagaram, e os avisos —, sem o pseudônimo; **When** pede a
   própria conta, **Then** recebe 422 que nomeia `username`; **When** pede o último administrador ativo, **Then** recebe
   409.
7. **Given** um apagamento em que um módulo falhou, **When** o `DELETE` responde, **Then** recebe 503 com o código
   `deletion_incomplete`, o relatório parcial (`complete: false`, o módulo que falhou marcado) e `Retry-After`; **When** o `DELETE` é repetido e todos os módulos respondem,
   **Then** recebe 200 com o relatório completo.
8. **Given** a conta `ana`, **When** um ator pede `PUT /admin/v1/users/ana/groups/equipe`, **Then** recebe 200 com a
   conta já no grupo; repetir devolve o mesmo; **When** pede `DELETE` no mesmo caminho, **Then** recebe 200 com a conta
   fora do grupo; repetir devolve o mesmo. Grupo inexistente → 404.
9. **Given** uma chave com o grupo de administração e só o escopo `inference` (a que a migração não promoveu), **When**
   chama `/admin/v1`, **Then** recebe 404 — o grupo sem o escopo não administra.

---

### User Story 14 - Apagar as conversas de um subject (Priority: P2)

Quando uma conta é apagada, a plataforma apaga todas as conversas do usuário guardadas no servidor, com as mensagens e
as imagens delas, para que nada do usuário fique e um usuário novo com o mesmo nome não as herde.

**Why this priority**: As conversas são o maior volume de dado de um usuário; sem elas no apagamento, a 012 não cumpre o
ADR-058.

**Independent Test**: A tem duas conversas, uma com imagem, e B tem uma; o apagamento de A devolve 2 conversas e 1
imagem; A não lista nada, a conversa de B continua, e repetir devolve zero.

**Acceptance Scenarios**:

1. **Given** duas conversas de A (uma com imagem) e uma de B, **When** as conversas de A são apagadas, **Then** o
   relatório diz 2 conversas e 1 imagem, A não lista nenhuma conversa, os ids antigos respondem 404 e a conversa de B
   não muda.
2. **Given** o apagamento já feito, **When** é repetido, **Then** o relatório diz zero.
3. **Given** um subject fora de `user:…`/`svc:…`, **When** o apagamento é pedido, **Then** é recusado nomeando
   `subject`, sem tocar conversa nenhuma.

---

### User Story 15 - Um sistema integrado emite e gerencia as chaves das pessoas dele (Priority: P2)

A chave `svc:<s>` com o escopo `keys` usa as rotas de chaves e de uso de `/admin/v1` sem o grupo de administração:
emite chaves de inferência em `user:<s>/<id>`, lista, revoga e rotaciona só essas, e lê só o uso desse namespace. Toda
outra rota de administração continua inexistente para ela
([ADR-068](../../docs/adr/ADR-068-chaves-delegadas-por-sistema.md)).

**Why this priority**: É a superfície do escopo da 003 (US16), pedida pela integração com o Gris.

**Independent Test**: Com a chave `keys` do perfil `test`, emitir `user:integra/p1` com o grupo `integra`, conversar com
ela num Assistant liberado a `group:integra`, ler `/admin/v1/usage?by=subject` (só `user:integra/p1`) e conferir 404 em
preços, Assistants, contas e na chave de outro subject.

**Acceptance Scenarios**:

1. **Given** a chave delegada, **When** pede `GET/POST /admin/v1/keys`, `DELETE /admin/v1/keys/{id}` ou
   `POST /admin/v1/keys/{id}/rotate`, **Then** a 003 decide (emissão e gestão só do namespace; 422 nomeando o campo;
   404 para chave de fora).
2. **Given** a chave delegada, **When** pede `GET /admin/v1/usage`, **Then** o relatório tem só os subjects de
   `user:<s>/`, também com `by=subject` e com `subject=`; um subject de fora dá o relatório vazio.
3. **Given** a chave delegada, **When** pede qualquer outra rota de `/admin/v1` ou `/private/v1/admin/keys`, **Then**
   recebe o 404 de rota inexistente.

---

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: A API DEVE oferecer superfície pública (`/v1`, OIDC), privada (`/private/v1`, chave de API) e de administração (`/admin/v1`, token da console ou chave de API — Fase 9, [ADR-031](../../docs/adr/ADR-031-superficie-de-administracao.md)) num único serviço.
- **FR-002**: A API DEVE implementar chat completions compatível com OpenAI, com e sem streaming SSE.
- **FR-003**: A API DEVE listar como modelos exatamente os Assistants que o Principal resolve (003 FR-008), um por Assistant, com id `<assistant>` e o modelo de geração declarado e a descrição em campos extras. Pedidos com `<assistant>/<modelo>` ou `<assistant>/<provider>/<modelo>` continuam aceitos dentro da allowlist.
- **FR-004**: A API DEVE aceitar requisição nativa (Assistant, mensagens, streaming) e rejeitar campos de ampliação.
- **FR-005**: A API DEVE traduzir os eventos do motor em chunks SSE, emitindo progresso como metadados ignoráveis e, enquanto o texto da resposta não começou, também no mesmo chunk como uma linha curta em português em `delta.reasoning_content` (o raciocínio que o Open WebUI exibe à parte); depois do primeiro texto, só nos metadados. Progresso nunca vai em `delta.content`. Falha depois de o stream ter aberto DEVE encerrar o stream normalmente — chunk final com desfecho de erro, motivos em campo extra e marcador de fim —, nunca com conexão pendurada nem interrompida sem aviso.
- **FR-005a**: Nas duas superfícies, o cabeçalho opcional `x-axon-progress` DEVE escolher como o progresso aparece em streaming: `reasoning` (padrão, o FR-005) ou `status`; outro valor DEVE ser recusado com 400 que o nomeia, antes de qualquer execução. Em `status`, a fila, cada início e cada desfecho de etapa (005 FR-012a) e o fim da execução DEVEM sair como evento `status` na chave `event` do chunk, que o Open WebUI mostra como timeline, sem `reasoning_content` e também depois do primeiro texto. O desfecho DEVE trazer o tempo da etapa, medido pela API. Texto de trecho, conteúdo de resultado de tool e texto de erro de tool NÃO DEVEM aparecer. Sem streaming, o cabeçalho não muda nada.
- **FR-005b**: Nas duas superfícies, o cabeçalho opcional `x-axon-citations` DEVE escolher se as citações também saem como fontes do Open WebUI: `none` (padrão) ou `sources`; outro valor DEVE ser recusado com 400 que o nomeia, antes de qualquer execução. Em `sources`, num pedido com streaming, cada citação do evento final DEVE sair, depois do último texto e antes do chunk final, como evento `source` na chave `event` do chunk, na ordem do `[n]`, com `delta: {}`: o `chunk_id` como id da fonte, a legenda `Documento — seção, p. N` como nome, a proveniência como conteúdo, a página no índice do Open WebUI (página − 1) e, só quando a `url` da citação é `http` ou `https` com host, `url` (nunca `embed_url`) ([ADR-051](../../docs/adr/ADR-051-link-da-citacao-e-fontes-no-open-webui.md)). Sem streaming, o cabeçalho não muda nada.
- **FR-005c**: Nas duas superfícies, os gráficos do `FinalEvent` DEVEM sair como tabela em `<details>` depois do texto (antes das imagens), em streaming e sem, e em `x_axon.charts` (o `Chart` em JSON); o cabeçalho opcional `x-axon-charts` (`none` padrão, `embeds`; outro valor → 400 `invalid_header`) DEVE, em streaming e com o endereço do script configurado, mandar um único evento `embeds` do Open WebUI com uma página por gráfico, depois da cauda de texto e antes das fontes e do chunk final. A página NÃO DEVE ter script inline nem texto do `Chart` fora de JSON escapado; o ECharts e o desenhista DEVEM vir das rotas estáticas públicas da plataforma, com `integrity` ([ADR-052](../../docs/adr/ADR-052-graficos-na-conversa.md)).
- **FR-005d**: O `waterfall` DEVE ser desenhado com cada etapa indo do acumulado anterior ao novo, para qualquer sinal, e uma barra final de total calculada pela API; aumento, redução e total em cores distintas; a dica DEVE mostrar a variação e o acumulado; a tabela DEVE ter etapa, variação, acumulado e a linha de total ([ADR-053](../../docs/adr/ADR-053-listas-do-grafico-crescem-sem-quebrar.md)).
- **FR-006**: A superfície pública DEVE oferecer CRUD de Assistants do próprio usuário (Fase 2) e de MCPs do próprio usuário (Fase 3, com a 007).
- **FR-007**: A superfície privada DEVE oferecer introspecção de packs e administração de chaves de API, ambas restritas ao grupo de administração (003 FR-015) com 404 para os demais; health para qualquer chave válida (Fase 2); e CRUD de MCPs globais (Fase 3, com a 007).
- **FR-008**: A API DEVE armazenar cada conversa — estado e mensagens — pelo subject do Principal e pelo Assistant, separada do estado de execução.
- **FR-009**: Erros de autorização DEVEM seguir a regra 404-não-403 da spec 003.
- **FR-010**: Toda resposta DEVE carregar o identificador da requisição usado no trace.
- **FR-011**: A API NÃO DEVE depender de nenhuma interface gráfica.
- **FR-012**: A API NÃO DEVE aceitar data de referência em nenhuma superfície: um campo de data de referência na requisição DEVE ser rejeitado, antes de qualquer execução, com erro que nomeia o campo. Execuções de avaliação fixam a data chamando o motor em processo, pelo harness (009) montado pela composition root (011) — ADR-013.
- **FR-013**: Nas duas superfícies, uma requisição com id de conversa DEVE continuar a conversa a partir do histórico armazenado, que é a fonte de verdade: da requisição, só a última mensagem de usuário entra na execução. Na compat OpenAI, o id vai num campo extra opcional; sem ele, a requisição segue o comportamento padrão da OpenAI (histórico enviado pelo cliente) e abre uma conversa nova.
- **FR-014**: Toda resposta de chat DEVE devolver o id da conversa, com e sem streaming — exceto a de pedido efêmero (FR-023), que não tem conversa.
- **FR-015**: Cada subject DEVE poder listar e ler as próprias conversas (estado e mensagens) por qualquer das duas superfícies; conversa de outro subject ou inexistente responde 404 (FR-009).
- **FR-016**: A API DEVE limitar o número de execuções simultâneas e manter uma fila limitada para o excedente, com limite, tamanho da fila e tempo máximo de espera configuráveis pelo operador. A vaga é ocupada do início da execução até o evento final.
- **FR-017**: Requisições em streaming que esperam na fila DEVEM receber um evento de progresso "na fila" em até 2 segundos. Com a fila cheia, a requisição DEVE ser recusada com 503 e indicação de quando tentar de novo, antes de qualquer chamada de modelo — com ou sem streaming. Com o tempo de espera esgotado, sem streaming DEVE ser 503 com a mesma indicação; em streaming, como o stream já abriu com o aviso de fila, DEVE terminar com o chunk final de erro (`finish_reason: "error"`, registro `QueueTimeout`) e o marcador de fim (clarificação de 2026-09-21) — em nenhum caso depois de uma chamada de modelo.
- **FR-018**: Cada Principal DEVE poder apagar as próprias conversas; a exclusão é definitiva e remove estado e mensagens.
- **FR-019**: Conversas sem atividade por mais tempo que o prazo de retenção DEVEM ser apagadas automaticamente; o prazo é configurável pelo operador, com padrão de 180 dias.
- **FR-020**: Assistant que o Principal resolve, mas que está indisponível, DEVE responder 424 no formato de erro da OpenAI, com código `assistant_unavailable` e os motivos, antes de qualquer execução; o 424 nunca é devolvido a quem não resolveria o Assistant (FR-009).
- **FR-021**: Falha do armazenamento de credenciais durante a autenticação DEVE responder 503 no formato de erro da OpenAI, com código `storage_unavailable`, antes de qualquer outra verificação; a mensagem nomeia o armazenamento e não expõe detalhe de infraestrutura (endereço, driver, mensagem do banco).
- **FR-022**: O desfecho de uma execução DEVE ser decidido pela gravidade dos registros do evento final (005, ADR-018), nunca pelo tipo: só registros `notice` → sucesso (`finish_reason: "stop"`, 200 sem streaming); algum registro `error` → falha (`finish_reason: "error"` no stream; 502 sem streaming, com a resposta e os motivos no corpo). Toda resposta de falha de execução DEVE levar o cabeçalho `x-should-retry: false`, para que clientes que repetem 5xx automaticamente não reexecutem o loop nem tools de escrita.
- **FR-023**: Nas duas superfícies, um pedido sem id de conversa e com o cabeçalho `x-axon-store: false` DEVE ser efêmero: executa e responde normalmente, mas não cria nem grava conversa e não devolve id de conversa. O cabeçalho com id de conversa, ou com valor diferente de `true`/`false`, DEVE ser recusado com 400 que o nomeia, antes de qualquer execução. Sem o cabeçalho (ou com `true`), vale o FR-013.
- **FR-024**: A superfície de administração DEVE aceitar só o grupo de administração (003), em qualquer esquema que ela aceite; credencial inválida → 401 no envelope de erro; Principal autenticado fora do grupo → 404 em toda rota, igual a rota inexistente — salvo a chave com um escopo delegado nas rotas que o declaram: `users` nas de contas e grupos (FR-047) e `keys` nas de chaves e de uso (FR-058).
- **FR-025**: A superfície de administração DEVE expor, sobre os seams dos módulos donos e sem regra própria: `me`; Assistants de sistema (lista e detalhe com YAML, sobreposições, efetivo, estado e seções permitidas; gravar e descartar sobreposição de `models` e de `mcp`; testar modelo pela verificação de saúde da 006); MCPs globais (o CRUD da superfície privada) com a lista de tools e a saúde de cada servidor; uso (período, fuso, agrupamento) e preços; ajustes do Langfuse e da captura de conteúdo, com teste de conexão; contas, grupos e ajustes de login (012). O formato fica no contrato `admin-api.md`.
- **FR-026**: Toda escrita na superfície de administração sobre um recurso versionado (sobreposição, ajustes) DEVE exigir a versão lida; versão desatualizada → 409 com a versão atual. Recusa de validação → 422 que nomeia o campo; escrita em campo definido pela instalação → 409 que nomeia o campo e a origem.
- **FR-027**: Nenhuma resposta da superfície de administração DEVE trazer valor de segredo (chaves do Langfuse, credenciais de MCP, hashes); a senha temporária de uma conta aparece só na resposta da operação que a definiu.
- **FR-028**: A API NÃO DEVE habilitar requisições entre origens: a console é servida na mesma origem da plataforma (013), e os prefixos da API são repassados sem reescrita.

- **FR-029**: Os cabeçalhos do pedido efêmero e do modo de progresso DEVEM se chamar `x-axon-store` e `x-axon-progress` (FR-023, FR-005a; ADR-037), e a chave de extensão nos chunks e no envelope de erro, `x_axon`.
- **FR-030**: Um pedido às entradas de chat com `x-ai-core-store` ou `x-ai-core-progress` DEVE ser recusado com 400 `invalid_header` antes de qualquer execução, com `param` igual ao cabeçalho antigo e a mensagem citando o novo, mesmo com o novo presente (clarificação de 2026-10-20).
- **FR-031**: O documento OpenAPI da plataforma DEVE ter o título "Axon".
- **FR-032**: `GET /admin/v1/me` DEVE trazer `instance.custom`: `true` quando a instalação definiu um nome diferente do padrão "Axon" ou um logotipo, `false` caso contrário; o nome padrão da marca da instalação DEVE ser "Axon" (ADR-038). Mudança aditiva.
- **FR-033**: Os consumidores no workspace que citam os cabeçalhos ou a chave de extensão — a fixture do Open WebUI, os testes e os documentos vivos — DEVEM usar os nomes novos na mesma passada (ADR-037, item 7).
- **FR-034**: A administração — e só ela; a superfície privada não ganha a rota — DEVE oferecer a rotação do segredo de uma chave de API (`POST /admin/v1/keys/{key_id}/rotate`): a resposta traz a chave como na listagem, mais a chave em claro nova, uma única vez; chave inexistente → 404; chave revogada → 409 com código próprio (`key_revoked`, `param` `key_id`), distinto do conflito de versão ([ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md); 003 FR-028, FR-029).
- **FR-035**: A representação de uma chave DEVE trazer o instante da última rotação (`rotated_at`, `null` se nunca rotacionada), na administração e na superfície privada; nunca a chave nem o hash.
- **FR-036**: As recusas da emissão pela 003 — nome de sistema fora do padrão e grupo de administração — DEVEM sair como 422 `invalid_field` com `param` (`subject`, `groups`) e a mensagem do módulo dono.
- **FR-037**: A administração DEVE gravar (`PUT /admin/v1/assistants/{name}/auth`, corpo `{"schemes", "allow", "version"}`) e descartar (`DELETE …/overrides/auth?version=`) a sobreposição de `auth`, com as recusas da 003 como 422 com `param` e a versão desatualizada como 409 de versão; a visão do Assistant DEVE trazer `auth` em `yaml` e em `effective` (sempre) e o conteúdo de `auth` nas sobreposições e no histórico.
- **FR-038**: A escolha de entradas de `allow` NÃO DEVE ganhar rota própria: os sistemas vêm da listagem de chaves e os grupos, da listagem de grupos já existentes (003 FR-030, FR-032).
- **FR-039**: As rotas novas DEVEM seguir as regras da superfície: 404 de rota inexistente para quem não administra, 401 para credencial inválida, `Cache-Control: no-store` e o identificador da requisição em toda resposta.
- **FR-040**: A API DEVE aceitar `content` em partes `text` e `image_url` (só data URI dos tipos dos contratos) e validar a última mensagem do usuário antes de qualquer custo — URL, tipo, base64, tamanho, quantidade e `vision` do papel `generation` —, com 400 e `param`; as mensagens anteriores NÃO DEVEM ser validadas assim, e as imagens delas DEVEM virar marcas, com os bytes guardados só da última mensagem do assistente ([ADR-044](../../docs/adr/ADR-044-imagens-na-conversa.md), itens 5 e 7).
- **FR-041**: O corpo de toda rota com JSON DEVE ter teto (`AXON_MAX_REQUEST_BYTES`), com 413 `request_too_large` antes de decodificar (item 6).
- **FR-042**: A resposta DEVE levar as imagens das tools depois do texto, em markdown com data URI e em parágrafo próprio — em streaming, depois do último token —, e `x_axon.attachments` com `id`, `mime` e `size_bytes` (item 9).
- **FR-043**: Na conversa guardada, as imagens DEVEM ficar em `http.attachments`, presas à mensagem (cascata e expiração da conversa), com a marca no texto; a leitura DEVE trazer os metadados por mensagem, e `GET /v1/conversations/{id}/attachments/{attachment_id}` os bytes, só ao dono (404 aos outros) (item 9).
- **FR-044**: A sobreposição de `models` e o Assistant de usuário DEVEM aceitar e devolver `vision` por papel, na forma do YAML (item 10).
- **FR-045**: A administração DEVE expor `GET /admin/v1/impact` sobre o seam Impact Report da 009, sem regra própria: parâmetros `from`, `to`, `tz`, `grain`, `by` e `origin`; números como texto decimal; o método (versão do EcoLogits, fator da árvore em kg CO₂e e anos) e `enabled`. Parâmetro inválido → 422 com `param`. As regras da superfície (FR-024, FR-039) valem ([ADR-056](../../docs/adr/ADR-056-impacto-ambiental-estimado-pelo-ecologits.md)).
- **FR-046**: Toda rota de `/private/v1` e de `/admin/v1` DEVE declarar os escopos de chave que a alcançam, num mapa
  puro: `inference` — chat completions, `POST /chat`, `/models`, conversas e anexos; `admin` — `/private/v1/packs`,
  `/private/v1/admin/keys*`, `/private/v1/mcp*` (os servidores globais) e toda `/admin/v1` fora de contas e grupos;
  `users` **ou** `admin` — `/admin/v1/users*`, `/admin/v1/groups*` e `GET /admin/v1/me`; qualquer chave —
  `/private/v1/health`. Rota sem declaração DEVE falhar na suíte, não em produção ([ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md), itens 1 e 8).
- **FR-047**: Chave sem nenhum dos escopos da rota DEVE receber o 404 de rota inexistente da superfície (o mesmo do
  FR-024), antes de qualquer seam ser chamado. O Principal OIDC (sem escopos) continua regido só pelo grupo: `/v1` não
  muda, e em `/admin/v1` só o grupo de administração entra. Nas rotas de contas e grupos, a chave com `users` entra sem o
  grupo de administração e lê tudo, inclusive as contas e o grupo de administração (só as escritas neles são recusadas,
  FR-048); nas demais de `/admin/v1`, administrar continua sendo a regra da 003 (grupo **e** escopo
  `admin`, ADR-057 item 3).
- **FR-048**: Nas escritas de contas e grupos, a 008 DEVE dizer à 012 se o ator administra (`actor_can_admin`, pela regra
  de administração da 003), e a recusa da 012 por não escalar DEVE virar 403 no envelope de erro, com o código
  `actor_not_allowed` e `param` igual ao campo que ela nomeia (ADR-057 itens 4 e 5).
- **FR-049**: A administração DEVE expor `DELETE /admin/v1/users/{username}`, que apaga a conta pelo seam Account Admin
  da 012 e devolve 200 com o relatório: o nome de usuário, se ficou completo, o que a identidade apagou e, por módulo,
  nome, contagens, avisos e se falhou — nunca o pseudônimo (ADR-059). A própria conta → 422 com `param: "username"`; o
  último administrador ativo → 409; conta inexistente → 404. Um apagamento incompleto DEVE responder 503 com o código
  `deletion_incomplete`, o relatório parcial em `report` (`complete: false`) e `Retry-After: 5`; repetir o `DELETE`
  retoma (ADR-058 item 4).
- **FR-050**: A administração DEVE expor `PUT` e `DELETE` em `/admin/v1/users/{username}/groups/{group}`, sem corpo e
  sem versão, que põem e tiram a conta do grupo e devolvem 200 com a conta; repetir devolve o mesmo (012 FR-033). Conta
  ou grupo inexistente → 404.
- **FR-051**: A emissão de chave, em `POST /admin/v1/keys` e `POST /private/v1/admin/keys`, DEVE aceitar `scopes` (lista;
  ausente → `["inference"]`) e devolver a recusa da 003 (`admin`, escopo desconhecido, lista vazia) como 422 com
  `param: "scopes"`. A visão da chave, nas duas superfícies, DEVE trazer `scopes` em ordem alfabética; a rotação os
  preserva (ADR-057 item 6).
- **FR-052**: `GET /admin/v1/me` DEVE trazer `scopes` — os da chave, em ordem alfabética, ou nulo para o token da
  console.
- **FR-053**: A 008 DEVE publicar em `http/api.py` o apagamento das conversas de um subject: todas as conversas do dono,
  com as mensagens e as imagens, numa operação idempotente que devolve quantas conversas e quantas imagens apagou.
  Subject fora de `user:…`/`svc:…` → recusa nomeando `subject`, sem tocar dados. Não confere quem pede: a autorização é
  de quem chama (a 012, pela composição da 011). Sem pseudônimo: nada da conversa fica (ADR-058 item 2).
- **FR-054**: A visão da conta na administração DEVE trazer `deleting` (`true` enquanto a conta está em apagamento, depois
  de um apagamento incompleto), para a console mostrar o estado e oferecer concluir (013, clarificação de 2026-11-05).
- **FR-055**: A API DEVE servir em `/openapi.json` o documento OpenAPI 3.1 escrito à mão em `http/adapters/openapi/`, com
  cada rota montada em `/v1`, `/private/v1` e `/admin/v1`, os escopos de chave de cada operação (`x-axon-scopes`) e o
  texto em pt-BR e em inglês; uma suíte DEVE recusar rota sem documento, documento sem rota e escopo divergente
  ([ADR-066](../../docs/adr/ADR-066-documento-openapi-escrito-a-mao.md); research R73).
- **FR-056**: A resposta de chat DEVE trazer o uso da execução em `x_axon.usage` — `input_tokens`, `output_tokens`,
  `calls`, `cost` (texto decimal ou nulo), `currency` (`USD`) e `priced` —, na resposta sem streaming, no último chunk
  do streaming e no 502, e, só sem streaming, o `usage` da OpenAI (`prompt_tokens`, `completion_tokens`,
  `total_tokens`). O uso vem do seam *Request Usage* da 009; se ele falhar, a resposta sai sem `usage`
  ([ADR-067](../../docs/adr/ADR-067-uso-por-usuario-e-por-resposta.md); research R74).
- **FR-057**: `GET /admin/v1/usage` DEVE aceitar `by=subject` e o filtro `subject=` (`user:<id>`/`svc:<id>`; fora disso,
  422 com `param: "subject"`) e ecoar `subject` em `query` (ADR-067; research R74).
- **FR-058**: As rotas de chaves de `/admin/v1` e `GET /admin/v1/usage` DEVEM declarar os escopos `{keys, admin}`; a
  chave `keys` entra nelas sem o grupo de administração, e no relatório de uso a API DEVE passar ao `UsageQuery` o
  `subject_prefix` da chave delegada (`delegated_prefix` da 003), nunca vindo da query string (ADR-068; research R75).


### Key Entities

- **Conversation**: id, subject do dono, Assistant, modelo de geração, datas de criação e de última atividade, número de mensagens.
- **Message**: conversa, papel (usuário ou assistente), conteúdo, momento, identificador da requisição (trace) e, nas respostas, as citações e marcações do evento final.
- **Model Listing Entry**: id `<assistant>` (estável quando o operador troca o modelo); campos extras com o modelo de geração declarado, a descrição e a origem (sistema ou usuário). Com sobreposição ativa (003), o modelo de geração listado é o efetivo.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Open WebUI funciona com zero código de interface customizado.
- **SC-002**: A suíte ponta a ponta completa roda apenas via HTTP, sem interface gráfica.
- **SC-003**: O usuário vê o primeiro sinal de progresso em até 2 segundos após enviar a mensagem, no hardware alvo — inclusive quando a requisição espera na fila.
- **SC-004**: Clientes OpenAI padrão funcionam sem adaptação nas duas superfícies.
- **SC-005**: 100% das conversas continuadas depois de um reinício do serviço recuperam o histórico completo, e 0 mensagens de assistente enviadas pelo cliente entram numa execução com id de conversa (testes com o perfil persistente).
- **SC-006**: Em teste de carga acima do limite, 0 execuções além do limite configurado rodam ao mesmo tempo, e 100% das recusas por sobrecarga acontecem antes de qualquer chamada de modelo.
- **SC-007**: 100% das conversas apagadas pelo usuário deixam de ser recuperáveis pela API imediatamente, e nenhuma conversa permanece armazenada além do prazo de retenção mais um ciclo de expiração (teste com relógio fixo).
- **SC-008**: 100% das ações da console (013) têm rota na superfície de administração, e cada rota funciona também com chave de API de admin, sem console.
- **SC-009**: Em teste, nenhum Principal fora do grupo de administração distingue uma rota de administração de uma inexistente — salvo a chave com escopo delegado nas rotas que o declaram (FR-047, FR-058) —, e nenhuma resposta de administração traz valor de segredo.
- **SC-010**: Depois da passada da US10, zero ocorrências de `x-ai-core-store`, `x-ai-core-progress` e `x_ai_core` no código, nos testes e nos documentos vivos do workspace e das specs do core (fora do histórico do ADR-037, item 6, do contrato da instalação e dos testes e textos da recusa do FR-030), e 100% dos pedidos com um cabeçalho antigo são recusados antes de executar.
- **SC-011**: Em teste, a chave em claro aparece só na resposta da emissão e na da rotação — nenhuma listagem, visão, erro ou registro a repete —, e o segredo anterior a uma rotação recebe 401 já na requisição seguinte; toda rota nova responde 404 a quem não administra.
- **SC-012**: 100% das rotas de `/private/v1` e `/admin/v1` têm escopo declarado no mapa (a suíte enumera as rotas
  montadas e falha numa sem declaração).
- **SC-013**: Numa varredura adversarial com uma chave `users`, 100% das rotas de contas e grupos que tocam o grupo de
  administração ou uma conta dele respondem 403 e nada muda; 100% das demais rotas de `/admin/v1` e das rotas da privada
  (fora `/health`) respondem 404. Com uma chave `inference`, 100% das rotas de `/admin/v1` respondem 404.
- **SC-014**: Depois do apagamento das conversas de um subject, 0 linhas do schema `http` citam o subject.
- **SC-015**: Com uma chave cujo único escopo é `keys`, 100% das rotas de `/admin/v1` fora das de chaves e de uso, e as
  da privada fora de `/health`, respondem 404; o relatório de uso nunca traz subject fora do namespace dela; e ela nunca
  lista, revoga nem rotaciona uma chave acima do teto da emissão delegada, mesmo no namespace dela.

## Assumptions

- O histórico de conversa usa armazenamento persistente a partir da Fase 2 (adapter Postgres; em memória na Fase 1).
- O Open WebUI não envia o id de conversa; o histórico da interface é o dela. Na instalação de referência a conexão envia `x-axon-store: false`, e esses pedidos são efêmeros (FR-023); sem o cabeçalho, cada requisição abriria uma conversa nova.
- A mesma conexão envia `x-axon-progress: status` (FR-005a): o progresso aparece na timeline de status do Open WebUI v0.12, que repassa a chave `event` de cada chunk ao emissor de eventos dele e grava os status na mensagem. Outro cliente que não conheça a chave a ignora como campo extra.
- A mesma conexão envia `x-axon-citations: sources` (FR-005b): as citações aparecem como fontes do Open WebUI v0.12, que grava cada evento `source` em `sources` da mensagem, troca o `[n]` por um chip que abre o detalhe da fonte, com o link do original, e lista as fontes num bloco colapsável.
- A fila atende por ordem de chegada; justiça entre Principals fica fora da v1, porque o limite por minuto da 003 já contém o abuso individual. Processo único na v1: limite e fila valem por processo.
- Os valores iniciais de limite, fila e espera são medidos no hardware alvo na implementação (o plano fixa valores provisórios e o método), não aqui.
- O harness de avaliação (009) roda em processo próprio e não passa por esta fila; avaliação não roda no mesmo host da produção.
- Os traces (009) seguem a própria retenção, limitada e configurável; apagar uma conversa não apaga, na v1, os traces das requisições dela.
- A aplicação HTTP é montada pela composition root (011), que injeta os seams consumidos.
- US10 (ADR-037): até a passada da instalação, a conexão do Open WebUI da instalação de referência manda os cabeçalhos antigos, mas usa a imagem de uma tag antiga do core, que os aceita; as duas mudam juntas lá.
- Incremento 9.7: o ADR-057 (item 1) põe no escopo `inference` o "`/private/v1/mcp` dos servidores do próprio
  subject", mas essa rota não existe: na privada, `/mcp` serve só os servidores globais, que o mesmo ADR põe em `admin`
  ("MCP global"). Os servidores do próprio usuário estão em `/v1/mcp`, que é OIDC e não tem escopo. A spec segue a
  rota que existe; não há mudança de seam.
- Incremento 9.7: um access token OIDC já emitido para a conta apagada vale até expirar (012, US6), e uma execução em
  curso pode gravar uma conversa depois do apagamento das conversas; repetir o `DELETE` (idempotente) a apaga.
- As interfaces são o Open WebUI (chat) e, opcional, a console de administração (013, Fase 9); nenhuma lógica de agente nem regra de negócio vive nelas (princípio XI, ADR-029).
- O Open WebUI faz login no mesmo provedor OIDC que a 003 verifica e repassa o access token de cada usuário (`system_oauth`); o token precisa ter o emissor, a audiência e as claims de subject e grupos que a configuração da 003 lê. Desde a Fase 9, a instalação de referência (002) usa o provedor da própria plataforma (012, ADR-030) no lugar do Keycloak de desenvolvimento; um provedor externo continua possível.
- Na instalação de referência, as tarefas auxiliares do Open WebUI (título, tags, sugestões de continuação, autocompletar) ficam desligadas; o operador que as religar sabe que cada uma é uma execução completa do Assistant e ocupa vaga da fila (FR-016).


## Incremento: delegação MCP por execução (2026-10-29)

Regido por [ADR-055](../../docs/adr/ADR-055-autenticacao-mcp-delegada.md). Protocolo 1: um MCP delegado por grant, identidade confidencial por execução, sem cache compartilhado e sem alteração da ACL. Contrato: [delegação](../007-core-mcp-integration/contracts/delegation.md). Casos D01 isolamento concorrente; D02 falha fechada; D03 metadados e superfície privada; D04 segredo ausente de persistência/trace; D05 regressão estática.
