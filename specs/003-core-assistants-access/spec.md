# Feature Specification: Assistants, identidade e autorização

**Feature Branch**: `003-core-assistants-access`

**Created**: 2026-09-10

**Status**: Draft

**Input**: Tradução de arch-v1 §12 (Assistants), §15 (autenticação e autorização), §16 (cadeia de enforcement — elos 1, 2 e 7), §25 (requisição só restringe), §28 (assistants de usuário persistidos), Parte IX (multi-tenancy); ADR-002, ADR-008. Fase 9 (2026-10-13): superfície de administração e sobreposição de Assistants de sistema — ADR-030, ADR-031, ADR-032. Fase 9, incremento 9.5 (2026-10-20): identidade Axon — ADR-037. Fase 9 (2026-10-21): rotação do segredo de chaves de API e sobreposição da seção `auth` de Assistants de sistema — ADR-040. Fase 9, incremento 9.7 (2026-11-04): escopos da chave de API e apagamento dos dados de um subject — ADR-057, ADR-058; o que fica, pseudonimizado — ADR-059.

## Module Boundary *(mandatory)*

- **Módulo**: Assistants & Access — autentica o Principal, mantém o registro de Assistants e resolve, para cada requisição, o que a execução pode usar.
- **Repositório / distribuição**: `axon-ai` → `axon_ai/assistants/` (inclui a autenticação; subcomandos `assistants validate` e `keys` em `adapters/cli.py`, registrados pela spec 011).
- **Consome (seams)**: Pack Registry — 002 (validar packs referenciados); MCP Registry — 007 (validar aliases); nomes de flow e papéis de modelo exigidos por flow — 005 (validar flow e papéis, [ADR-019](../../docs/adr/ADR-019-papeis-por-flow-no-seam-execution-engine.md)); value objects da política de modelos — 006 (`ModelPolicy`, `ModelRef`, `ModelRole`: o grant carrega a política, [ADR-016](../../docs/adr/ADR-016-grant-carrega-politica-de-modelos.md)). Enquanto 007 e o índice de coleções não existem, a 003 declara a forma que exige desses catálogos e a composition root injeta catálogos vazios.
- **Expõe (seams)**: **Principal** e **Execution Grant** — consumidos por 004, 005, 006, 007, 008; **Assistant Directory** (listagem filtrada por ACL e CRUD de assistants de usuário) — consumido por 008; **API Key Admin** (emissão, listagem, revogação e rotação do segredo de chaves de API — a rotação pelo [ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md)) — consumido por 008 (superfícies privada e de administração) e pela linha de comando; **System Assistant Admin** (configuração efetiva de Assistants de sistema e sobreposições das seções que o YAML permite — `models`, `mcp` e `auth` —, Fase 9, [ADR-032](../../docs/adr/ADR-032-assistants-de-sistema-sobrepostos-em-runtime.md), [ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md)) — consumido por 008 (superfície de administração). Os escopos da chave (`inference`, `users`, `admin`) viajam no Principal ([ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md)); **Subject Erasure** (apagar o que a 003 guarda de um subject, [ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md)) — consumido pela composition root (011), que o liga ao apagamento de contas da 012.
- **Depende de infraestrutura (via portas)**: armazenamento de Assistants de usuário e de sobreposições de Assistants de sistema, configuração de Assistants de sistema, verificação de identidade (chaves públicas do emissor OIDC — o provedor da plataforma, 012, injetado pela composition root, ou um externo — e chaves de API), contadores de taxa, relógio.
- **Não conhece**: como flows executam, como tools executam, providers, o protocolo HTTP (a 008 adapta a requisição e chama a autenticação daqui), contas, senhas e login (são da 012; daqui só se verifica o token), qualquer domínio.
- **Substituição**: preservar a forma do Execution Grant e a semântica "404, nunca 403"; o formato de configuração e o armazenamento podem mudar (são adapters).
- **Insumo técnico**: [design.md](design.md); [ADR-002](../../docs/adr/ADR-002-assistant-fronteira-isolamento.md), [ADR-008](../../docs/adr/ADR-008-modelo-por-papel.md), [ADR-012](../../docs/adr/ADR-012-estilo-arquitetural-hexagonal.md), [ADR-015](../../docs/adr/ADR-015-persistencia-postgres-por-modulo.md), [ADR-016](../../docs/adr/ADR-016-grant-carrega-politica-de-modelos.md), [ADR-030](../../docs/adr/ADR-030-a-plataforma-e-o-provedor-de-identidade.md), [ADR-031](../../docs/adr/ADR-031-superficie-de-administracao.md), [ADR-032](../../docs/adr/ADR-032-assistants-de-sistema-sobrepostos-em-runtime.md), [ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md), [ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md), [ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md).
- **Não conhece (acréscimo de 2026-11-04)**: quem chama o Subject Erasure nem por quê — a conta, o apagamento em cascata e as regras de não escalar do escopo `users` são da 012; o mapa de rota para escopo é da 008.

## Clarifications

### Session 2026-09-30

- Q: O que limita um Assistant criado por usuário — quais packs, flows, modelos e limites ele pode declarar? → A: Políticas por grupo, declaradas pelo operador em configuração versionada: cada política tem um seletor (grupo ou `*`) e define packs e flows permitidos, allowlist de modelos e teto de limites. Vale a primeira política, na ordem declarada, que casa com o Principal; sem política aplicável, o Principal não cria Assistants. O Assistant de usuário é validado contra a política na criação e em cada resolução.
- Q: Onde ficam as chaves de API da superfície privada, e como uma chave é revogada? → A: Em armazenamento persistente (Postgres no perfil persistente, memória nos demais), só o hash, amarrado a subject e grupos; a chave em claro aparece uma única vez, na emissão. O operador emite, lista e revoga pela linha de comando e por um endpoint de administração na superfície privada, restrito a um grupo de administração que ele declara. A revogação vale a partir da requisição seguinte, sem restart.
- Q: Na Fase 2, sem registry MCP (007, Fase 3) nem coleções (Fase 5), como a 003 trata Assistants que declaram MCPs ou coleções? → A: Este módulo declara a forma dos catálogos que exige — aliases MCP visíveis a um Principal e nomes de coleção existentes — e a composition root (011) injeta catálogos vazios até os módulos donos existirem. Referência a MCP ou coleção deixa o Assistant indisponível com erro explícito (falha fechada). Os testes usam catálogos em memória com entradas; a 007 e o índice entram como troca de adapter, sem mudar a resolução.
- Q: Se `auth.allow` já decide quem resolve um Assistant, o que `visibility` muda? → A: Só defaults de segurança. A listagem é exatamente o conjunto que o Principal resolve. Um Assistant público nunca concede tools de escrita; um privado exige `allow` explícito, por subjects ou grupos, e `*` num privado é erro de validação. Assistants de usuário são sempre privados, com o dono como único permitido.
- Q: Como um Assistant de usuário é endereçado no id de modelo, e o que acontece se um deploy posterior traz um Assistant de sistema com o mesmo nome? → A: Assistants de usuário têm o prefixo reservado `~` (ex.: `~meu-rag/<modelo>`), que nome de sistema não pode usar; a unicidade é por (dono, nome). Colisão entre sistema e usuário é impossível por construção, nenhum deploy sombreia um Assistant de usuário, e a origem fica visível na listagem.

### Session 2026-10-02

- Q: Como a 003 sabe que um flow exige certos papéis de modelo (ex.: `agentic` exige `controller`), para recusar já na validação o Assistant que não os declara? → A: A 005 publica, no seam Execution Engine, os papéis exigidos por flow como dado — um método ao lado de `flows()`, sob o ADR-019 —, a 011 os injeta como já faz com os nomes de flow, e a 003 marca indisponível, nomeando o papel, o Assistant cujo flow exige um papel que ele não declara. A regra fica num lugar só (a 005), e motor e validação nunca discordam.
- Q: Uma entrada de `allowed_tools` ou `write_tools` que nunca pode casar com nada torna o Assistant indisponível na validação? → A: Sim. É erro de validação, nomeando a entrada: entrada sem namespace (a comparação da 004 é exata, com `<pack>.<tool>` ou `<alias>.<tool>`); namespace que não é pack nem alias MCP do próprio Assistant; e, com namespace de pack, tool que o pack não oferece (o catálogo do pack já está carregado — sem rede). Com namespace de MCP, só o alias é conferido: o nome da tool exigiria consultar o servidor, e a 004 já responde "tool inexistente". Ainda: alias MCP igual ao nome de um pack do mesmo Assistant (os nomes de tool colidiriam no catálogo da 004) também o torna indisponível.

### Session 2026-10-13

- Q: Se um deploy muda no YAML a mesma seção que já tem sobreposição, quem vale? → A: O deploy. A sobreposição guarda uma impressão digital da seção do YAML de quando foi gravada; se o deploy muda a seção, a sobreposição fica inativa (guardada, visível com o motivo "o deploy mudou a seção") e o YAML novo vale. Para reaplicá-la, um admin a grava de novo sobre o YAML atual.

### Session 2026-10-20

- Q: Quais audiências cada superfície aceita depois do renome da plataforma? → A: A pública (chat), `axon`; a de administração (console), `axon-admin` (eram `ai-core` e `ai-core-admin`; ADR-037, item 2). A separação do ADR-031 não muda: o token do chat não alcança a administração. A audiência pública continua configurável pela instalação, para um emissor externo; a padrão é `axon`.
- Q: Qual o formato da chave de API? → A: `axn_<key_id>_<segredo>` (era `aic_`; ADR-037, item 2), com o mesmo `key_id` de 16 hexadecimais e o mesmo segredo. Na superfície de administração, que aceita os dois esquemas, o prefixo `axn_` continua decidindo o caminho de chave.
- Q: O que acontece com credenciais do formato antigo? → A: Corte seco (ADR-037, item 3): chave `aic_…` e token com audiência `ai-core`/`ai-core-admin` são não autenticados, como qualquer credencial inválida, sem janela nem mensagem própria. Chaves já emitidas deixam de valer — o armazenamento guarda o hash da chave inteira, prefixo incluído —, e o ambiente local é recriado; não há migração que reescreva ou revogue as antigas, porque não há instalação com dado a preservar.
- Q: Quem acompanha a troca nesta passada? → A: Os consumidores no workspace, de forma mecânica (ADR-037, item 7): a credencial `TEST_API_KEY` do perfil `test` (mesmo nome, valor novo, com o prefixo `axn_`), a chave de desenvolvimento do perfil `memory` e a mensagem que descreve o formato dela (011), os clientes de exemplo da identidade (audiências), o e2e da console e os documentos vivos de 003, 008, 011, 012 e 013 — inclusive os trechos em que a substituição mecânica da 011 trocou uma audiência por `axon-ai`, que nunca foi audiência. O `identity.yaml` da instalação muda na passada dela.

### Session 2026-10-21

- Q: Qual padrão o nome do sistema deve seguir quando uma chave `svc:<nome>` é emitida, e ele vale também na linha de comando? → A: O dos nomes de Assistant — minúsculas, dígitos, `.`, `_` e `-`, até 64 caracteres, começando por letra ou dígito —, na administração e na linha de comando. Chaves já emitidas não mudam; subjects `user:…` seguem como hoje.
- Q: A administração pode conceder grupos a uma chave na emissão e, em particular, o grupo de administração? → A: Grupos comuns, sim. O grupo de administração, não: emissão pela administração com ele é recusada nomeando `groups`, e chave de admin continua sendo emitida só pelo operador, na linha de comando. Rotacionar e revogar uma chave de admin existente pela administração continua permitido (não amplia privilégio). Regra provisória: pode mudar quando houver gestão de acessos pela API.
- Q: Para editar `allow` pela console, a 003 precisa expor algo novo, e uma entrada que não vai casar com ninguém deve bloquear a gravação? → A: Nada novo na 003: os sistemas saem da listagem de chaves (subjects `svc:…` com chave ativa) e os grupos, da 012, pela 008. Entradas pendentes — sistema sem chave ativa, grupo inexistente, `svc:…` sem o esquema `api_key` — não são erro nem na gravação nem na validação do YAML; o aviso é apresentação (013). O que o seletor oferece (`*` só em público, `user:…` digitado) é da 013.

### Session 2026-10-22

- Q: Onde se declara que o modelo de um papel enxerga imagem ([ADR-044](../../docs/adr/ADR-044-imagens-na-conversa.md), item 10)? → A: No próprio papel, em `models`: além de `provider/modelo`, o papel aceita `{model: provider/modelo, vision: true}`. A definição guarda os papéis com `vision`, e o grant leva `vision` na `ModelPolicy` da 006 (ADR-016). Chave desconhecida no objeto, `model` ausente ou `vision` que não é booleano são problema do Assistant, nomeando o campo.
- Q: A sobreposição de `models` (ADR-032) cobre `vision`? → A: Sim: é a seção inteira, papéis e `vision`. A impressão digital da seção só muda de forma quando o YAML declara `vision`, para as sobreposições gravadas antes continuarem ativas.
- Q: Um modelo pedido na requisição (US4) herda o `vision` do `generation` declarado? → A: Não: `vision` é do modelo declarado. Pedido outro modelo, o grant sai sem `vision` no `generation`.
- Q: Assistant `chat` pode declarar `controller`? → A: Pode — o `controller` passa a ser papel opcional também no `chat` (ADR-019; 005), e é ele quem decide se uma imagem antiga vai à geração. A validação continua exigindo só os papéis obrigatórios do flow.
- Q: E o Assistant de usuário? → A: O rascunho ganha `vision` (só papel de `models`); a 008 o lê do corpo.

### Session 2026-12-01

- Q: Para quais subjects o sistema com `keys` emite chaves? → A: `user:<s>/<id>`, um namespace próprio; não precisa
  de conta na 012 (ADR-068).
- Q: Que grupos a chave emitida leva? → A: um subconjunto dos grupos da chave que a emite, nunca o de administração.
- Q: Quem concede `keys`? → A: a administração (console) e a linha de comando, como o `users`.

### Session 2026-11-04

- Q: Quantos escopos a chave tem, e o grupo de administração continua valendo tudo? → A: Três, `inference`, `users` e `admin` ([ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md)). Com chave, administrar exige o grupo **e** o escopo `admin`; com OIDC, só o grupo. As chaves existentes migram sem perder acesso: `{inference}`, e as do grupo de administração `{inference, admin}`.
- Q: A chave com o escopo `users` precisa estar no grupo de administração? → A: Não: o escopo basta para gerir contas e grupos, sob as regras de não escalar da 012. Para a 003, essa chave não é admin (não emite, lista, rotaciona nem revoga chaves; não sobrepõe Assistants).
- Q: Apagar um usuário mexe nos dados da 003? → A: Sim, em cascata ([ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md)): os Assistants de usuário do dono, as chaves do subject e as entradas do subject no `allow` das sobreposições; as referências no `assistants.yaml` só saem como aviso.
- Q: Quando o subject apagado era a única entrada do `allow` de uma sobreposição de `auth`, o que acontece com o Assistant? → A: A sobreposição fica gravada, numa versão nova sem entradas, e o Assistant fica indisponível com motivo `override.auth` até um admin corrigir ou descartar — nunca volta em silêncio ao `auth` do YAML, que pode ser mais amplo, e o apagamento não é recusado por isso.
- Q: Depois do apagamento, o que a 003 ainda guarda que identifica o subject? → A: Nada ([ADR-059](../../docs/adr/ADR-059-o-que-fica-do-apagamento-e-pseudonimizado.md), decidido na clarificação da 012): o autor das sobreposições, o ator do histórico e o subject nas listas `allow` das versões antigas guardadas no histórico passam ao pseudônimo que a 012 gera e passa ao Subject Erasure.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Operador define Assistants de sistema (Priority: P1)

O operador declara, em configuração versionada, Assistants nomeados. Cada Assistant amarra: flow, packs (em ordem), MCPs permitidos, coleções acessíveis, modelos por papel com allowlist, limites (requisições por minuto, iterações, tokens de contexto), visibilidade (pública ou privada) e regras de acesso (esquemas aceitos e principals/grupos permitidos).

**Why this priority**: O Assistant é a fronteira de isolamento (ADR-002). Tudo que vem depois — catálogo, MCP, modelos — é resolvido a partir dele.

**Independent Test**: Declarar dois Assistants (um público só com um pack, outro privado com pack + MCP) e verificar que cada um resolve para configurações efetivas diferentes e completas.

**Acceptance Scenarios**:

1. **Given** um Assistant que declara `mcp: []`, **When** resolvido, **Then** o Execution Grant não contém nenhum alias de MCP — não há caminho pelo qual um MCP de outro Assistant entre.
2. **Given** um Assistant de composição que declara dois packs, **When** resolvido, **Then** o grant contém ambos, na ordem declarada.
3. **Given** um Assistant com um único pack e sem flow declarado, **When** resolvido, **Then** o flow é o preferido pelo pack (ou `chat`, se o pack não preferir nenhum).
4. **Given** um Assistant com dois ou mais packs e sem flow declarado, **When** validado, **Then** é rejeitado — em composição o flow é escolhido pelo Assistant, não derivado (arch-v1 §11).

---

### User Story 2 - Principal autenticado por uma de duas superfícies (Priority: P1)

Quem chama a plataforma se autentica por uma de duas superfícies: pública (OIDC) ou privada (chave de API). Cada esquema produz um Principal com identificador, esquema usado e grupos.

**Why this priority**: Autenticação é propriedade do sistema e pré-requisito da autorização. Superfícies são poucas e estáveis; Assistants crescem.

**Independent Test**: Chamar com token OIDC válido, chave de API válida e credencial inválida; os dois primeiros produzem Principals distintos e o terceiro é rejeitado antes de qualquer resolução.

**Acceptance Scenarios**:

1. **Given** um token OIDC válido, **When** a requisição chega na superfície pública, **Then** o Principal é `user:<sub>` com esquema `oidc` e os grupos do token.
2. **Given** uma chave de API válida, **When** a requisição chega na superfície privada, **Then** o Principal é o dono da chave com esquema `api_key`.
3. **Given** credencial ausente ou inválida, **When** a requisição chega, **Then** é rejeitada como não autenticada.
4. **Given** uma chave emitida pelo operador (linha de comando ou endpoint de administração), **When** ela é revogada, **Then** a requisição seguinte com essa chave é rejeitada como não autenticada, sem restart.
5. **Given** um Principal da superfície privada fora do grupo de administração, **When** chama a administração de chaves, **Then** recebe a mesma resposta que um recurso inexistente (404).

---

### User Story 3 - Autorização por Assistant sem vazar existência (Priority: P1)

A resolução compara o Principal com as regras do Assistant. Não autorizado recebe exatamente a mesma resposta que um Assistant inexistente (404). Autorizado recebe um Execution Grant.

**Why this priority**: 403 revelaria a existência de Assistants privados a qualquer usuário público (elo 2 da cadeia de enforcement).

**Independent Test**: Um usuário público pede um Assistant privado existente e um Assistant inexistente; as duas respostas são indistinguíveis (status, corpo e tempo de resposta na mesma ordem de grandeza).

**Acceptance Scenarios**:

1. **Given** um Assistant privado que aceita só `api_key` e `user:caio`, **When** um Principal OIDC o solicita, **Then** recebe 404.
2. **Given** o mesmo Assistant, **When** `user:caio` o solicita via chave de API, **Then** recebe um Execution Grant.
3. **Given** um Assistant público com `allow: ["*"]`, **When** qualquer Principal autenticado por esquema aceito o solicita, **Then** recebe um grant.
4. **Given** um Assistant privado com `allow: ["*"]`, **When** validado, **Then** é rejeitado — privado exige principals ou grupos explícitos.

---

### User Story 4 - A requisição só restringe, nunca amplia (Priority: P1)

Uma requisição nomeia um Assistant e pode, no máximo, restringir dentro do permitido (ex.: escolher um modelo de geração dentro da allowlist). Campos que ampliariam capacidades — packs, servidores MCP, provider fora da allowlist, tools do cliente — são rejeitados com erro explícito.

**Why this priority**: Princípio IV. Sem isso, o cliente decide o que o agente enxerga, e isolamento vira convenção.

**Independent Test**: Enviar requisições com `packs`, `mcp_servers`, provider fora da allowlist e `tools` do cliente; todas são rejeitadas antes de qualquer custo.

**Acceptance Scenarios**:

1. **Given** um Assistant com allowlist `ollama/*`, **When** a requisição pede um modelo `openai/...`, **Then** é rejeitada como "modelo não permitido".
2. **Given** qualquer Assistant, **When** a requisição inclui lista de packs ou de servidores MCP, **Then** é rejeitada com erro que nomeia o campo.
3. **Given** um Assistant com allowlist `ollama/*`, **When** a requisição escolhe outro modelo Ollama, **Then** o grant usa esse modelo para geração.

---

### User Story 5 - Descoberta filtrada (Priority: P2)

A listagem de Assistants disponíveis mostra ao Principal exatamente os que ele pode resolver (elo 1): Assistants privados aparecem só para quem o `allow` deles nomeia, por subject ou grupo. `visibility` não é filtro de listagem.

**Why this priority**: É o que permite expor cada Assistant como "modelo" num dropdown (spec 008) sem vazar nada.

**Independent Test**: Listar com um Principal público e com o dono de um Assistant privado; as listas diferem exatamente pelos Assistants privados.

**Acceptance Scenarios**:

1. **Given** Assistants públicos e privados, **When** um Principal público lista, **Then** vê apenas os públicos que aceitam seu esquema.
2. **Given** um Assistant privado que permite `group:chefia`, **When** um Principal desse grupo lista, **Then** o Assistant aparece — e o mesmo Principal o resolve.

---

### User Story 6 - Usuário cria Assistants próprios (Priority: P2)

Um usuário autenticado cria, edita e remove Assistants próprios, que ficam persistidos e visíveis só para ele. Um Assistant de usuário pode referenciar apenas o que a política de Assistants de usuário aplicável a ele permite — packs, flows, modelos e limites até o teto — e MCPs do próprio usuário (ou globais permitidos). A política aplicável é a primeira, na ordem declarada pelo operador, cujo seletor (grupo ou `*`) casa com o Principal.

**Why this priority**: Nível 1 de extensão (ADR-003): o usuário compõe capacidades sem código e sem restart.

**Independent Test**: Criar um Assistant de usuário com um MCP próprio; outro usuário não o vê nem o resolve.

**Acceptance Scenarios**:

1. **Given** um usuário com um MCP próprio, **When** cria um Assistant que o referencia, **Then** o Assistant é salvo e resolvível só por ele.
2. **Given** um usuário, **When** tenta criar um Assistant que referencia MCP de outro usuário, **Then** a criação é rejeitada — e a mensagem não confirma a existência do MCP alheio.
3. **Given** um Assistant de usuário, **When** o operador faz novo deploy, **Then** o Assistant permanece (vive no banco, não no arquivo de configuração).
4. **Given** um usuário que cria o Assistant `meu-rag`, **When** lista ou o usa, **Then** o endereça como `~meu-rag`; outro usuário com um `~meu-rag` próprio resolve o dele, e nenhum dos dois descobre que o outro existe.
5. **Given** uma política que permite só modelos `ollama/*` e `rpm` até 10 ao grupo do usuário, **When** ele cria um Assistant com modelo `openai/...` ou `rpm: 50`, **Then** a criação é rejeitada com erro que nomeia o campo fora da política.
6. **Given** um Principal que não casa com nenhuma política de Assistants de usuário, **When** tenta criar um Assistant, **Then** a criação é rejeitada.

---

### User Story 7 - Orçamento por Principal e Assistant (Priority: P2)

Cada Assistant define limites: requisições por minuto por (Principal, Assistant), máximo de iterações e teto de tokens de contexto. Excesso de taxa é recusado (429); limites de iteração e tokens chegam ao motor pelo grant e produzem truncamento, não loop.

**Why this priority**: Orçamento é controle de segurança (elo 7), não só custo: impede que um prompt malicioso transforme uma requisição num loop caro.

**Independent Test**: Exceder o limite de requisições por minuto de um Assistant e verificar 429 só para aquele par (Principal, Assistant).

**Acceptance Scenarios**:

1. **Given** `rpm: 20`, **When** um Principal faz a 21ª requisição no minuto, **Then** recebe 429; outro Principal não é afetado.

---

### User Story 8 - Validação de Assistants antes de servir (Priority: P3)

O operador valida por linha de comando (e o sistema valida no boot) que todo Assistant referencia pack habilitado, MCP existente, coleção existente e flow existente. Assistant inválido fica indisponível com erro explícito; os demais funcionam.

**Why this priority**: Falha cedo (princípio VII). Também é o que torna seguro renomear flows numa reescrita do grafo: referências pendentes aparecem aqui.

**Independent Test**: Declarar um Assistant que referencia flow inexistente; a validação falha nomeando Assistant e referência.

**Acceptance Scenarios**:

1. **Given** um Assistant que referencia um pack em erro, **When** a validação roda, **Then** ele é marcado indisponível com o motivo, e os demais Assistants seguem disponíveis.
2. **Given** um Assistant de flow `agentic` que não declara o papel `controller`, **When** a validação roda, **Then** ele é marcado indisponível nomeando o papel, e os demais seguem disponíveis.
3. **Given** um Assistant com `allowed_tools: [calculate]` (sem namespace), ou `[outro.calculate]` com `outro` fora dos seus packs e MCPs, ou `[generic.nao_existe]`, **When** a validação roda, **Then** ele é marcado indisponível nomeando a entrada.
4. **Given** um Assistant com o pack `generic` e o alias MCP `generic`, **When** a validação roda, **Then** ele é marcado indisponível nomeando a colisão.

---

### User Story 9 - Administração por grupo, com token da plataforma ou chave (Priority: P2)

Uma terceira superfície, a de administração, aceita o token que a console recebe do provedor de identidade da plataforma
e também chave de API. Quem pertence ao grupo de administração administra, qualquer que seja o esquema; quem não
pertence recebe 404. O token que o Open WebUI guarda tem outra audiência e não vale na administração ([ADR-031](../../docs/adr/ADR-031-superficie-de-administracao.md)).

**Why this priority**: A console (013) entra com login de pessoa, e hoje só chave de API administra. Sem isso, a console
não existe.

**Independent Test**: Chamar a administração com: token de admin com a audiência da console; token de admin com a
audiência do chat; token de não admin com a audiência da console; chave de API de admin; credencial inválida. Só o
primeiro e o quarto passam; o segundo e o último são não autenticados; o terceiro é 404.

**Acceptance Scenarios**:

1. **Given** um token emitido para a console a um membro do grupo de administração, **When** chega à superfície de
   administração, **Then** o Principal é admin.
2. **Given** um token emitido para o Open WebUI ao mesmo admin, **When** chega à superfície de administração, **Then** é
   rejeitado como não autenticado.
3. **Given** um Principal autenticado fora do grupo de administração, **When** chama a administração, **Then** recebe a
   mesma resposta que um recurso inexistente (404).
4. **Given** uma chave de API de um membro do grupo de administração, **When** chama a superfície de administração,
   **Then** é aceita como admin, como na superfície privada.

---

### User Story 10 - Operador libera sobreposições de Assistants de sistema (Priority: P2)

O operador declara no YAML, por Assistant, quais seções a administração pode sobrepor — `models`, `mcp` ou nenhuma (o
padrão). Um admin troca os modelos por papel dentro da allowlist do YAML, ou os MCPs e as tools de MCP permitidas e de
escrita, e a mudança vale na requisição seguinte, sem deploy. Se um deploy tira a permissão, a sobreposição fica
inativa, guardada e visível com o motivo ([ADR-032](../../docs/adr/ADR-032-assistants-de-sistema-sobrepostos-em-runtime.md)).

**Why this priority**: Pedido do mantenedor para a console; a regra mora aqui, porque a configuração efetiva é o que a
resolução e a validação usam.

**Independent Test**: Com um Assistant que declara `overrides: [models]`, sobrepor o modelo de geração e resolver; o
grant traz o modelo novo. Tirar `models` de `overrides` e recarregar a configuração; o grant volta ao modelo do YAML e
a sobreposição aparece inativa.

**Acceptance Scenarios**:

1. **Given** `overrides: [models]` e allowlist `openrouter/*`, **When** um admin sobrepõe `generation` com
   `openrouter/openai/gpt-4.1-mini`, **Then** a resolução seguinte usa esse modelo, sem restart.
2. **Given** a mesma allowlist, **When** um admin tenta sobrepor com `openai/gpt-4.1`, **Then** é recusado com erro que
   nomeia o papel e a allowlist.
3. **Given** um Assistant sem `models` em `overrides`, **When** um admin tenta sobrepor os modelos, **Then** é recusado
   explicando que a seção só muda por deploy.
4. **Given** `overrides: [mcp]` num Assistant público, **When** um admin marca uma tool de MCP como de escrita, **Then**
   é recusado (FR-012).
5. **Given** uma sobreposição de `mcp` que cita um servidor depois apagado, **When** o Assistant é resolvido, **Then**
   fica indisponível com o motivo `override.mcp`, nunca resolvido sem o servidor em silêncio.
6. **Given** uma sobreposição ativa, **When** um deploy tira a seção de `overrides`, **Then** o YAML volta a valer e a
   sobreposição aparece inativa, com o motivo, sem ser apagada.
7. **Given** uma sobreposição ativa de `models`, **When** um deploy muda os modelos dessa seção no YAML, **Then** o YAML
   novo vale e a sobreposição aparece inativa com o motivo "o deploy mudou a seção".
8. **Given** dois admins que leram a mesma versão, **When** ambos salvam, **Then** o segundo recebe conflito, sem
   sobrescrever o primeiro.

---

### User Story 11 - Identidade Axon: credenciais com o nome da plataforma (Priority: P2)

A plataforma passa a se chamar Axon (ADR-037). O operador emite chaves de API que começam com `axn_`, e quem integra lê no prefixo de que plataforma é a chave. O provedor de identidade emite tokens com a audiência `axon` para o chat e `axon-admin` para a console, e cada superfície aceita só a sua, como antes. Credenciais do formato antigo não autenticam.

**Why this priority**: A chave de API e a audiência estão em toda requisição que a plataforma aceita, e a console e o Open WebUI se ligam por elas; as passadas da 008, da 012 e da 013 e a da instalação dependem desses nomes. P2 porque nenhum comportamento de autorização muda, só os nomes.

**Independent Test**: Emitir uma chave e ver que ela começa com `axn_` e autentica na superfície privada; apresentar uma chave do formato antigo e um token com a audiência antiga e ver os dois recusados como não autenticados; um token `axon` não entra na administração, e um `axon-admin` de admin entra.

**Acceptance Scenarios**:

1. **Given** um operador que emite uma chave, **When** a chave é mostrada, **Then** ela tem o formato `axn_<16 hexadecimais>_<segredo>` e autentica na superfície privada e, para um admin, na de administração.
2. **Given** uma credencial no formato antigo (`aic_…`), **When** chega à superfície privada ou à de administração, **Then** é não autenticada, como qualquer credencial inválida.
3. **Given** um token com a audiência `axon`, **When** chega à superfície pública, **Then** autentica; **When** chega à de administração, **Then** é não autenticado.
4. **Given** um token com a audiência `axon-admin` de um membro do grupo de administração, **When** chega à de administração, **Then** o Principal é admin.
5. **Given** um token com a audiência antiga (`ai-core` ou `ai-core-admin`), **When** chega a qualquer superfície, **Then** é não autenticado.
6. **Given** a suíte de um pack que monta a plataforma pelo perfil de teste, **When** usa a credencial de teste exportada, **Then** ela tem o prefixo novo e autentica na superfície privada.

---

### User Story 12 - Administração rotaciona o segredo de uma chave de API (Priority: P2)

Um admin (pela administração) ou o operador (pela linha de comando) gera um segredo novo para uma chave existente. A
chave continua a mesma — mesmo identificador, mesmo subject, mesmos grupos, mesmo rótulo —, o segredo novo aparece uma
única vez, como na emissão, e o antigo deixa de autenticar na requisição seguinte, sem janela de convivência. Para trocar
sem queda, emite-se uma segunda chave para o mesmo sistema, troca-se no sistema e revoga-se a primeira: um sistema pode
ter mais de uma chave ativa, distinguidas pelo rótulo ([ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md)).

**Why this priority**: É a resposta a um segredo vazado sem perder o identificador da chave nem refazer subject, grupos
e rótulo; a console (013) a oferece ao lado de criar e revogar.

**Independent Test**: Emitir uma chave, autenticar com ela, rotacioná-la; a chave antiga é não autenticada, a nova
autentica com o mesmo subject e os mesmos grupos, e a listagem mostra o mesmo identificador com o instante da rotação.

**Acceptance Scenarios**:

1. **Given** uma chave ativa, **When** um admin a rotaciona, **Then** recebe uma chave em claro nova, com o mesmo
   identificador, e a listagem mostra o subject, os grupos e o rótulo de antes e o instante da rotação.
2. **Given** uma chave recém-rotacionada, **When** o segredo antigo chega à superfície privada, **Then** é não
   autenticado; **When** chega o novo, **Then** autentica com o mesmo Principal de antes.
3. **Given** uma chave revogada, **When** alguém tenta rotacioná-la, **Then** é recusado, e a chave continua revogada.
4. **Given** um identificador que não existe, **When** um admin tenta rotacioná-lo, **Then** recebe "não existe".
5. **Given** um Principal autenticado fora do grupo de administração, **When** tenta rotacionar uma chave, **Then**
   recebe o mesmo que um recurso inexistente.
6. **Given** o operador no host, **When** rotaciona pela linha de comando, **Then** o resultado é o mesmo da
   administração, com a chave em claro mostrada uma vez.
7. **Given** duas chaves ativas para o mesmo sistema, com rótulos diferentes, **When** uma é rotacionada ou revogada,
   **Then** a outra continua autenticando.
8. **Given** um admin na administração, **When** emite uma chave com um grupo comum, **Then** a chave sai com o grupo;
   **When** tenta emitir com o grupo de administração, **Then** é recusado nomeando `groups`, e o operador continua
   podendo emiti-la pela linha de comando.

---

### User Story 13 - Administração sobrepõe quem pode usar um Assistant de sistema (Priority: P2)

O operador libera no YAML a seção `auth` de um Assistant (`overrides: [auth]`). Um admin troca os esquemas aceitos e a
lista de quem pode usar o Assistant — sistemas (`svc:…`), usuários, grupos ou, num público, `*` —, e a mudança vale na
resolução seguinte, sem deploy. A sobreposição segue o mecanismo das de `models` e `mcp`: substitui a seção inteira,
guarda a impressão digital da seção do YAML, fica inativa com o motivo se o deploy mudar a seção ou tirar a permissão,
e tem versão e histórico ([ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md), que amplia o
[ADR-032](../../docs/adr/ADR-032-assistants-de-sistema-sobrepostos-em-runtime.md)).

**Why this priority**: Dar acesso a um sistema novo ou a um grupo hoje exige editar o `assistants.yaml` e reimplantar —
o que o ADR-032 já tirou do caminho para modelos e MCPs.

**Independent Test**: Com um Assistant público que declara `overrides: [auth]`, `schemes: [oidc]` e
`allow: ["group:equipe"]`, sobrepor com `schemes: [oidc, api_key]` e `allow: ["svc:relatorios"]`; uma chave de `svc:relatorios` passa a resolver o Assistant, e um membro de `equipe` passa
a receber 404. Mudar `auth` no YAML e recarregar; a sobreposição aparece inativa e o YAML volta a valer.

**Acceptance Scenarios**:

1. **Given** `overrides: [auth]` e `schemes: [oidc]`, **When** um admin sobrepõe com `schemes: [oidc, api_key]` e
   `allow: ["svc:relatorios"]`, **Then** a resolução seguinte aceita a chave de `svc:relatorios`, sem restart.
2. **Given** um Assistant sem `auth` em `overrides`, **When** um admin tenta sobrepor o acesso, **Then** é recusado
   explicando que a seção só muda por deploy.
3. **Given** um Assistant privado com `auth` liberado, **When** um admin tenta gravar `allow: ["*"]`, **Then** é recusado
   nomeando `auth.allow` (FR-012).
4. **Given** `auth` liberado, **When** um admin tenta gravar `schemes` vazio, um esquema desconhecido, `allow` vazio ou
   uma entrada fora dos formatos aceitos, **Then** é recusado nomeando o campo.
5. **Given** uma sobreposição ativa de `auth`, **When** um deploy muda `auth` no YAML ou tira `auth` de `overrides`,
   **Then** o YAML vale e a sobreposição aparece inativa, com o motivo, sem ser apagada.
6. **Given** uma sobreposição de `auth` que não inclui nenhum grupo de que o admin faz parte, **When** o admin volta à
   administração do Assistant, **Then** continua podendo vê-la, corrigi-la e descartá-la: o acesso ao Assistant não é a
   administração dele.
7. **Given** uma sobreposição com `allow: ["group:inexistente"]`, **When** ela é gravada, **Then** é aceita, e a
   entrada não concede acesso a ninguém — a 003 não confere se subjects e grupos existem.
8. **Given** dois admins que leram a mesma versão da sobreposição de `auth`, **When** ambos salvam, **Then** o segundo
   recebe conflito.
9. **Given** um Assistant com `auth` liberado, **When** um admin consulta o Assistant, **Then** vê o `auth` do YAML, a
   sobreposição (se houver, com o estado) e o efetivo; sem `auth` liberado, vê o do YAML e o efetivo, somente leitura.

---

### User Story 14 - A chave de API tem escopos (Priority: P1)

Quem emite uma chave escolhe o que ela pode fazer: `inference` (conversar com os Assistants que a ACL concede), `users`
(gerir contas e grupos, sem ser administrador) e `admin` (administrar a instalação). Um sistema de provisionamento recebe
só `users`; um robô de atendimento, só `inference`; e a chave do operador, `admin`. Sem escolha, a chave sai com
`inference`. Os escopos não mudam depois da emissão — nem na rotação —, e as chaves que já existem continuam podendo
exatamente o que podiam ([ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md)).

**Why this priority**: É o pedido do incremento: sem escopos, quem gerencia usuários pela API recebe a administração
inteira e ainda conversa com qualquer Assistant que a ACL lhe conceda; e é pré-requisito das passadas da 012, 008, 011 e
013.

**Independent Test**: Emitir três chaves para o mesmo sistema — uma `inference`, uma `users` e, pela linha de comando com
o grupo de administração, uma `admin`. A `inference` resolve um Assistant e não é admin; a `users` não resolve nenhum
Assistant e não é admin; a `admin` é admin e não resolve Assistant. Rotacionar a `users` mantém os escopos. Uma chave
emitida antes da passada continua resolvendo, e uma de admin anterior continua administrando.

**Acceptance Scenarios**:

1. **Given** uma emissão sem escopos declarados, **When** a chave é emitida, **Then** ela tem só `inference`, e a
   listagem mostra os escopos.
2. **Given** uma chave só com `users` ou só com `admin`, **When** ela pede para resolver ou listar Assistants, ou para
   gerir Assistants de usuário, **Then** recebe o mesmo que um Assistant inexistente (404) e a listagem vem vazia.
3. **Given** uma chave com o grupo de administração mas sem o escopo `admin`, **When** chega a uma operação de
   administração, **Then** não é admin (o mesmo que recurso inexistente).
4. **Given** uma chave com o escopo `admin` e o grupo de administração, **When** chega a uma operação de administração,
   **Then** é admin; **Given** um token OIDC de membro do grupo de administração, **Then** continua admin, sem escopos.
5. **Given** a linha de comando, **When** o operador emite com `admin` sem o grupo de administração, **Then** é recusado
   nomeando `scopes`; **When** emite com os dois, **Then** a chave sai.
6. **Given** a administração, **When** um admin emite com `inference` e `users`, **Then** a chave sai; **When** tenta
   emitir com `admin`, **Then** é recusado nomeando `scopes`.
7. **Given** um escopo desconhecido ou um conjunto vazio, **When** alguém emite, **Then** é recusado nomeando `scopes`.
8. **Given** uma chave com escopos, **When** ela é rotacionada, **Then** a chave nova tem os mesmos escopos.
9. **Given** uma instalação com chaves emitidas antes da passada, **When** a migração roda, **Then** cada chave ganha
   `inference`, e as do grupo de administração ganham também `admin`, sem perder nenhuma chave nem acesso.

---

### User Story 15 - Apagar o que a 003 guarda de um subject (Priority: P2)

Quando a administração apaga uma conta (012), a plataforma apaga em cascata o que cada módulo guarda dela
([ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md)). Da 003 saem os Assistants de usuário do dono, as chaves
de API do subject e as entradas do subject no `allow` das sobreposições de `auth`. O que a 003 não pode mudar — o subject
citado no `assistants.yaml` do operador — sai como aviso, porque um usuário novo com o mesmo nome herdaria aquele acesso.
Apagar de novo não faz nada e devolve o mesmo aviso.

**Why this priority**: É a parte da 003 no apagamento em cascata; sem ela, a conta some mas o Assistant `~nome`, as
chaves e o acesso concedido pela sobreposição continuam lá, prontos para quem reaproveitar o nome.

**Independent Test**: Com `user:ana` dona de dois Assistants de usuário, com uma chave ativa, citada no `allow` de uma
sobreposição de `auth` e no `allow` do YAML de outro Assistant, apagar o subject: o relatório conta 2 Assistants, 1
chave e 1 entrada de sobreposição, e avisa do Assistant do YAML; a chave não autentica mais, os Assistants não existem e
a sobreposição tem uma versão nova sem `user:ana`. Repetir: zero em tudo e o mesmo aviso.

**Acceptance Scenarios**:

1. **Given** um subject com Assistants de usuário, **When** é apagado, **Then** os Assistants deixam de existir e saem
   da listagem de todos, e a contagem aparece no relatório.
2. **Given** um subject com chaves ativas e revogadas, **When** é apagado, **Then** nenhuma delas aparece na listagem e
   nenhuma autentica a partir da requisição seguinte.
3. **Given** um subject citado no `allow` de sobreposições de `auth`, **When** é apagado, **Then** cada sobreposição
   ganha uma versão nova sem a entrada, com autor e histórico, e o relatório conta as entradas.
4. **Given** uma sobreposição cujo único item de `allow` era o subject, **When** é apagado, **Then** o Assistant não
   fica aberto a ninguém novo: fica indisponível com motivo `override.auth` até um admin corrigir ou descartar.
5. **Given** um subject citado no `allow` do `assistants.yaml`, **When** é apagado, **Then** o YAML não muda e o
   relatório avisa, nomeando cada Assistant.
6. **Given** um subject já apagado ou que nunca teve dado, **When** é apagado de novo, **Then** o relatório tem zero em
   todas as contagens, sem erro.
7. **Given** um subject com execuções em andamento, **When** é apagado, **Then** elas terminam, e a requisição seguinte
   com uma chave dele é não autenticada (o token OIDC já emitido vale até expirar — a 003 só verifica o token; ADR-058,
   item 8).
8. **Given** um subject que gravou sobreposições e aparece em versões antigas guardadas no histórico, **When** é
   apagado com um pseudônimo, **Then** o autor das sobreposições, o ator do histórico e cada citação dele nas listas
   `allow` do histórico passam ao pseudônimo, e nenhuma linha do módulo cita mais o subject (ADR-059).

---

### User Story 16 - Um sistema integrado emite as chaves das pessoas dele (Priority: P2)

Um sistema com autenticação própria (o Gris) leva o Axon às pessoas dele, e cada pessoa conversa com a própria chave.
A chave do sistema, `svc:<s>`, recebe o escopo `keys`: com ele, o sistema emite chaves só de inferência no namespace
`user:<s>/<id>`, com grupos que a própria chave tem, e lista, revoga e rotaciona só essas. Ele não administra nada além
disso ([ADR-068](../../docs/adr/ADR-068-chaves-delegadas-por-sistema.md)).

**Why this priority**: Sem ela, o sistema ou recebe a administração inteira (`admin`) ou conversa com uma chave só para
todo mundo, e o Axon deixa de separar conversas, limite e uso por pessoa.

**Independent Test**: Emitir pela administração `svc:gris` com `keys` e o grupo `gris`. Com ela, emitir
`user:gris/p1` com o grupo `gris`: sai com `inference`. Listar: só ela aparece. Revogar ou rotacionar uma chave de outro
subject: `NotFound`. Emitir `user:ana`, ou `user:gris/p2` com `users` ou com o grupo `chefia`: recusado nomeando o campo.

**Acceptance Scenarios**:

1. **Given** a administração ou a linha de comando, **When** emite `keys` para `svc:<s>`, **Then** a chave sai;
   **When** emite `keys` para `user:<id>`, **Then** é recusado nomeando `scopes`.
2. **Given** a chave delegada `svc:<s>`, **When** emite `user:<s>/<id>` sem escopos ou com `inference`, com grupos que
   ela tem, **Then** a chave sai com `inference` e esses grupos.
3. **Given** a chave delegada, **When** emite fora de `user:<s>/` ou com `<id>` fora do formato, **Then** é recusado
   nomeando `subject`; com escopo além de `inference`, `scopes`; com grupo que ela não tem ou o de administração,
   `groups`.
4. **Given** a chave delegada, **When** lista as chaves, **Then** vê só as do namespace dela que cabem no teto da
   emissão delegada; **When** revoga ou rotaciona uma de fora, ou uma do namespace acima do teto (emitida pelo operador
   com outro escopo, outro grupo ou o de administração), **Then** recebe `NotFound`, como para uma inexistente.
5. **Given** `keys` numa chave `user:`, ou uma chave sem `keys` e sem administrar, **When** chega à gestão de chaves,
   **Then** recebe `NotFound`.
6. **Given** um token OIDC cujo subject contém `/`, **When** é verificado, **Then** não autentica: só a chave delegada
   chega ao namespace.
7. **Given** uma instalação com chaves, **When** a migração `007` roda, **Then** nenhuma chave muda e a restrição dos
   escopos passa a aceitar `keys`.

---

### Edge Cases

- Assistant de usuário com o mesmo nome de um Assistant de sistema: impossível por construção — nomes de usuário levam o prefixo `~`, que nome de sistema não pode usar (erro de configuração no boot). Dois usuários podem ter `~meu-rag`; cada um resolve e lista só o próprio.
- Chave de API revogada durante uma execução em andamento: a execução termina; novas requisições são rejeitadas.
- Grupos do Principal mudam entre requisições: a autorização é avaliada a cada requisição.
- Política de Assistants de usuário mais restrita depois de um deploy, ou usuário que sai do grupo cuja política permitia o que o Assistant declara: o Assistant continua salvo, mas fica indisponível com erro explícito que nomeia o que saiu da política — nunca é resolvido com permissões que a política atual não concede.
- Assistant privado cujo nome é adivinhado: 404 idêntico ao de inexistente.
- Allowlist de modelos vazia: Assistant inválido na validação.
- Assistant que declara MCP ou coleção antes de os módulos donos existirem (Fases 2 a 4): o catálogo injetado está vazio, e o Assistant fica indisponível com erro que nomeia a referência — nunca é resolvido com a referência ignorada.
- Execução de avaliação com data de referência fixa: só existe em processo, pelo harness (009); a API HTTP rejeita o campo (008 FR-012, ADR-013). Fixar a data não amplia capacidade.
- Sobreposição de `models` cujo flow passou a exigir outro papel num deploy: o Assistant fica indisponível nomeando o papel, como sem sobreposição.
- Sobreposição de `mcp` que mantém as tools de pack do YAML: só as entradas com namespace MCP de `allowed_tools` e `write_tools` são trocadas.
- Instalação com o provedor da plataforma ligado e um emissor externo configurado: erro de configuração no boot; a plataforma confia num único emissor (ADR-030).
- Pessoa sai do grupo de administração com um token da console ainda válido: a autorização é avaliada a cada requisição pelos grupos do token; o acesso termina quando o token expira (no máximo 10 minutos, 012).
- Chave emitida antes do renome ainda guardada: nunca autentica (o hash cobre o prefixo antigo); continua listável e revogável até o ambiente ser recriado.
- Texto que começa com `aic_` na superfície de administração: não é tratado como chave e segue o caminho de token, onde falha — o resultado é o mesmo não autenticado.
- Instalação com um `identity.yaml` cujos clientes ainda declaram as audiências antigas: os tokens emitidos não autenticam em nenhuma superfície até o arquivo ser atualizado (passada da instalação).
- Admin que rotaciona a própria chave com que está autenticado na administração: a rotação conclui e a chave em claro nova é devolvida; a requisição seguinte com o segredo antigo é não autenticada.
- Rotação e revogação simultâneas da mesma chave: uma acontece antes da outra, por inteiro — se a revogação vem antes, a rotação é recusada; se vem depois, revoga a chave já rotacionada. Nunca fica uma chave revogada que autentica, com o segredo antigo ou com o novo.
- Deploy que muda `visibility` para privado com uma sobreposição de `auth` ativa que contém `*`: o Assistant fica indisponível com motivo `override.auth`, nunca aberto a qualquer autenticado (falha fechada); um admin corrige ou descarta a sobreposição.
- Execução em andamento quando a chave dela é rotacionada: termina; novas requisições com o segredo antigo são rejeitadas (como na revogação).
- Sobreposição de `auth` gravada enquanto há execuções em andamento de um Principal que deixa de ser permitido: as execuções terminam; a requisição seguinte dele recebe 404.
- Entrada de `allow` que aponta para um sistema cuja última chave foi revogada, ou para um grupo apagado: continua na configuração efetiva sem conceder nada; o Assistant não fica indisponível por isso.
- `visibility` não é sobreponível: um Assistant privado continua privado (e sem `*`) qualquer que seja a sobreposição de `auth`.
- Chave só com `users` cujo subject é dono de Assistants de usuário: eles continuam guardados, mas a chave não os resolve nem os gere; outra chave do mesmo subject com `inference` os alcança.
- Chave com `inference` e o grupo de administração, sem `admin`: conversa com o que a ACL concede (o grupo de administração ainda pode aparecer em `allow`), mas não administra.
- Admin que rotaciona ou revoga uma chave `admin` pela administração: continua permitido (FR-036); rotacionar não muda escopos, então não amplia privilégio.
- Subject apagado enquanto alguém grava uma sobreposição que o cita: uma gravação acontece antes da outra; se a sobreposição chega depois do apagamento, a entrada fica (a 003 não confere existência, FR-032) e não concede nada a ninguém até um usuário novo reaproveitar o nome — o aviso do relatório não a cobre.
- Apagamento de um `svc:…`: o seam aceita qualquer subject; para sistema, apaga as chaves e as entradas de sobreposição (sistema não tem Assistants de usuário).

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema DEVE oferecer três superfícies de autenticação num único serviço: pública (OIDC, audiência do chat), privada (chave de API) e de administração (OIDC com a audiência da console ou chave de API — [ADR-031](../../docs/adr/ADR-031-superficie-de-administracao.md)). Na administração, credencial com o prefixo de chave da 003 segue o caminho de chave; qualquer outra, o de OIDC.
- **FR-002**: Cada esquema de autenticação DEVE produzir um Principal com identificador, esquema e grupos.
- **FR-003**: O sistema DEVE carregar Assistants de sistema de configuração versionada do operador e Assistants de usuário do armazenamento persistente.
- **FR-004**: Um Assistant DEVE declarar: visibilidade, esquemas aceitos, principals/grupos permitidos, flow, packs em ordem, MCPs, coleções, allowed tools opcional, write tools opcional, modelos por papel, allowlist de modelos e limites.
- **FR-005**: A resolução DEVE produzir um Execution Grant contendo apenas o que o Assistant permite, já interseccionado com as restrições válidas da requisição.
- **FR-006**: Principal não autorizado DEVE receber resposta indistinguível da de Assistant inexistente (404).
- **FR-007**: Campos de requisição que ampliariam capacidades DEVEM ser rejeitados com erro explícito antes de qualquer execução.
- **FR-008**: A listagem de Assistants DEVE conter exatamente os que o Principal pode resolver; `visibility` não filtra a listagem.
- **FR-009**: Usuários DEVEM poder criar, ler, atualizar e remover Assistants próprios, restritos à política de Assistants de usuário aplicável (FR-014) e a MCPs próprios ou globais permitidos.
- **FR-010**: O sistema DEVE aplicar limite de taxa por (Principal, Assistant) e repassar ao motor os limites de iteração e de tokens via grant.
- **FR-011**: O sistema DEVE validar, no boot e por linha de comando, as referências de todo Assistant (pack, MCP, coleção, flow, modelos), marcando inválidos como indisponíveis com erro explícito. Isso inclui as entradas de `allowed_tools` e `write_tools` — com namespace (`<pack>.<tool>` ou `<alias>.<tool>`), de um pack ou alias MCP do próprio Assistant e, para pack, de tool que ele oferece —, a colisão entre alias MCP e nome de pack do mesmo Assistant, e os **papéis de modelo exigidos pelo flow**, publicados pelo motor (005) como dado: Assistant cujo flow exige um papel que ele não declara (ex.: `agentic` sem `controller`) fica indisponível, nomeando o papel. Assistant de usuário que viole qualquer uma dessas regras é recusado na criação e na atualização, nomeando o campo.
- **FR-012**: Um Assistant público NÃO DEVE conceder tools de escrita — declará-las num público é erro de validação; um privado só as concede se declaradas. Um Assistant privado DEVE declarar `allow` explícito (subjects ou grupos); `*` num privado é erro de validação. Assistants de usuário são sempre privados, com o dono como único permitido.
- **FR-013**: Assistants de sistema DEVEM mudar por novo deploy e, só nas seções que o YAML declara em `overrides`, pela administração (FR-018); Assistants de usuário, apenas pelo dono. *(Emendada em 2026-10-13 pelo [ADR-032](../../docs/adr/ADR-032-assistants-de-sistema-sobrepostos-em-runtime.md); antes: "apenas por novo deploy".)*
- **FR-014**: O operador DEVE declarar, em configuração versionada, políticas de Assistants de usuário ordenadas, cada uma com seletor (grupo ou `*`) e definindo packs, flows e coleções permitidos, allowlist de modelos, teto de limites e se tools de escrita são permitidas; vale a primeira que casa com o Principal, e sem política aplicável o Principal não cria Assistants. O Assistant de usuário DEVE ser validado contra a política aplicável na criação, na atualização e em cada resolução.
- **FR-015**: Chaves de API DEVEM ficar em armazenamento persistente apenas como hash, amarradas a subject e grupos, e a chave em claro DEVE ser exibida uma única vez, na emissão. Emissão, listagem e revogação DEVEM estar disponíveis por linha de comando e por administração nas superfícies privada e de administração, restritas a um grupo de administração declarado pelo operador; a revogação DEVE valer a partir da requisição seguinte, sem restart.
- **FR-016**: A validação de MCPs e coleções DEVE consultar catálogos por portas cuja forma este módulo declara (aliases MCP visíveis a um Principal; nomes de coleção existentes). Enquanto o módulo dono não existe, o catálogo injetado DEVE estar vazio, e toda referência DEVE tornar o Assistant indisponível com erro explícito.
- **FR-017**: Assistants de usuário DEVEM ser endereçados com o prefixo reservado `~` (`~<nome>`), únicos por (dono, nome) e resolvidos apenas no escopo do dono; nome de Assistant de sistema começando com `~` DEVE ser rejeitado como erro de configuração.
- **FR-018**: Cada Assistant de sistema PODE declarar `overrides`, um subconjunto de `{models, mcp, auth}` (ausente = vazio = só por deploy; valor desconhecido é problema do Assistant). A administração DEVE poder gravar, para cada seção permitida, uma sobreposição que substitui a seção inteira: `models` são os modelos por papel, cada um dentro da allowlist `models.allow` do YAML, que continua só por deploy; `mcp` são os aliases e as entradas com namespace MCP de `allowed_tools` e `write_tools`, mantidas as entradas de pack do YAML; `auth` são os esquemas aceitos e a lista de quem pode usar o Assistant (FR-031). *(Emendada em 2026-10-21 pelo [ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md); antes: subconjunto de `{models, mcp}`.)*
- **FR-019**: Uma sobreposição só DEVE valer enquanto a seção dela estiver em `overrides` no YAML **e** a seção do YAML for a mesma de quando a sobreposição foi gravada (impressão digital da seção); fora disso, fica inativa — guardada e visível com o motivo ("o deploy não permite mais" ou "o deploy mudou a seção") — e o YAML volta a valer. O deploy sempre vence. Descoberta, resolução, validação, saúde e `assistants validate` DEVEM usar a configuração efetiva (YAML + sobreposições ativas), e a mudança DEVE valer na requisição seguinte, sem restart.
- **FR-020**: A configuração efetiva DEVE passar pelas mesmas validações da FR-011 e da FR-012. Ao gravar, violação DEVE ser recusada nomeando o campo; na resolução, sobreposição que deixou de ser válida DEVE tornar o Assistant indisponível com motivo prefixado pela seção (`override.models`, `override.mcp`, `override.auth`), nunca resolvido sem ela em silêncio. *(Emendada em 2026-10-21 pelo ADR-040: `override.auth`.)*
- **FR-021**: Cada sobreposição DEVE guardar autor, instante e versão, com histórico das mudanças; gravar com uma versão desatualizada DEVE ser recusado como conflito.
- **FR-022**: O seam System Assistant Admin DEVE expor, por Assistant de sistema, o YAML de cada seção sobreponível, a sobreposição (ativa ou inativa, com motivo), a configuração efetiva, o estado e as seções permitidas; e as operações de gravar e descartar uma sobreposição, restritas a admin.
- **FR-023**: Admin DEVE ser o Principal que pertence ao grupo de administração, em qualquer esquema; cada superfície limita os esquemas que aceita (FR-001). O verificador OIDC DEVE conferir a audiência esperada pela superfície e aceitar um único emissor, cujas chaves públicas chegam pela composition root — em processo, quando o emissor é a própria plataforma (012).

- **FR-024**: A superfície pública DEVE aceitar, por padrão, tokens com a audiência `axon`, e a de administração, só tokens com a audiência `axon-admin` (ADR-037; ADR-031). Token com outra audiência, inclusive as antigas `ai-core` e `ai-core-admin`, DEVE ser não autenticado.
- **FR-025**: Chaves de API DEVEM ter o formato `axn_<key_id>_<segredo>`, com o `key_id` de 16 hexadecimais; credencial com o prefixo antigo `aic_` DEVE ser não autenticada, sem janela de compatibilidade (corte seco, ADR-037, item 3).
- **FR-026**: Na superfície de administração, o prefixo `axn_` DEVE decidir o caminho de chave; o resto segue o caminho de token.
- **FR-027**: Os consumidores no workspace — a credencial de teste exportada pelo perfil de teste, a chave de desenvolvimento, os clientes de exemplo da identidade, o e2e da console e os documentos vivos que citam a audiência ou o formato da chave — DEVEM usar os nomes novos na mesma passada (ADR-037, item 7).
- **FR-028**: Um admin, pela administração, e o operador, pela linha de comando, DEVEM poder rotacionar o segredo de uma chave de API ativa: a chave mantém identificador, subject, grupos, rótulo e instante de emissão; um segredo novo é gerado e a chave em claro nova é exibida uma única vez, como na emissão; o instante da rotação fica registrado e aparece na listagem ([ADR-040](../../docs/adr/ADR-040-rotacao-de-chaves-e-acesso-sobreponivel.md)).
- **FR-029**: Depois da rotação, o segredo anterior NÃO DEVE autenticar a partir da requisição seguinte, sem restart e sem janela de convivência. Chave revogada ou inexistente NÃO DEVE ser rotacionada, e a troca do segredo DEVE ser atômica em relação à revogação (FR-015).
- **FR-030**: Um mesmo subject PODE ter mais de uma chave ativa, distinguidas pelo rótulo; rotacionar ou revogar uma NÃO DEVE afetar as outras. Os sistemas que a administração conhece são os subjects `svc:…` das chaves listadas — não há cadastro de sistemas. Na emissão, pela administração ou pela linha de comando, o nome do sistema em `svc:<nome>` DEVE seguir o padrão dos nomes de Assistant (minúsculas, dígitos, `.`, `_`, `-`; até 64; começando por letra ou dígito); fora dele, a emissão é recusada nomeando o subject. Chaves já emitidas continuam valendo.
- **FR-031**: A sobreposição de `auth` DEVE conter `schemes` (não vazio, entre `oidc` e `api_key`) e `allow` (não vazio, com `*`, `user:…`, `svc:…` ou `group:…`), e a configuração efetiva DEVE passar pela FR-012: `*` num Assistant privado é recusado nomeando `auth.allow`. A sobreposição PODE ampliar ou restringir o acesso do YAML; o teto é a liberação de `auth` em `overrides`. `visibility` NÃO DEVE ser sobreponível.
- **FR-032**: A 003 NÃO DEVE conferir se os subjects e grupos de `allow` existem nem se casam com algum esquema aceito — nem no YAML nem na sobreposição —: entrada sem correspondência (sistema sem chave ativa, grupo inexistente, `svc:…` sem `api_key` em `schemes`) não concede acesso, não é recusada na gravação e não torna o Assistant indisponível. A 003 não expõe operação nova para a escolha de entradas: os sistemas vêm da listagem de chaves (FR-030).
- **FR-033**: A sobreposição de `auth` DEVE decidir só quem usa o Assistant nas superfícies pública e privada; a administração do Assistant continua restrita ao grupo de administração (FR-023), qualquer que seja a sobreposição.
- **FR-034**: O seam System Assistant Admin DEVE expor, para todo Assistant de sistema, o `auth` do YAML e o efetivo — inclusive quando `auth` não está em `overrides`, para leitura — e, quando liberado, a operação de gravar e descartar a sobreposição de `auth`, com versão e histórico como as demais (FR-021, FR-022).
- **FR-035**: O armazenamento persistente DEVE acompanhar as duas mudanças por migrações novas do próprio módulo — o instante da rotação nas chaves e `auth` entre as seções de sobreposição —, aplicáveis sobre uma instalação com dados, sem perder chaves nem sobreposições existentes.
- **FR-036**: Pela administração, a emissão DEVE aceitar grupos comuns e DEVE recusar, nomeando `groups`, o grupo de administração; chave com o grupo de administração só é emitida pelo operador, na linha de comando. Rotação e revogação pela administração valem para qualquer chave ativa, inclusive as do grupo de administração. *(Revista em 2026-11-04 com os escopos, [ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md): mantida; o escopo `admin` segue a mesma regra, FR-040.)*
- **FR-037**: Um papel em `models` DEVE aceitar `{model, vision}` além de `provider/modelo`; a definição, a sobreposição de `models`, o rascunho de Assistant de usuário e a `ModelPolicy` do grant DEVEM carregar `vision`, e um modelo pedido na requisição diferente do declarado NÃO DEVE herdá-lo ([ADR-044](../../docs/adr/ADR-044-imagens-na-conversa.md), item 10).
- **FR-038**: Toda chave de API DEVE ter um conjunto não vazio de escopos, fixado na emissão, de um conjunto fechado: `inference`, `users` e `admin` ([ADR-057](../../docs/adr/ADR-057-escopos-da-chave-de-api.md)). Emissão sem escopos declarados DEVE sair com `{inference}`; escopo desconhecido ou conjunto vazio DEVE ser recusado nomeando `scopes`. A listagem e o Principal da chave DEVEM carregar os escopos; o Principal OIDC não tem escopos e continua regido só pelos grupos.
- **FR-039**: Com chave, admin DEVE ser o Principal que tem o grupo de administração **e** o escopo `admin`; com OIDC, o que tem o grupo (FR-023). Chave sem o escopo `admin` NÃO DEVE ser admin em nenhuma operação desta spec — emissão, listagem, rotação e revogação de chaves e System Assistant Admin —, inclusive com o grupo de administração. *(Emenda a FR-023.)*
- **FR-040**: O escopo `admin` DEVE ser aceito só em chave com o grupo de administração e só pela linha de comando; pela administração, DEVE ser recusado nomeando `scopes` (FR-036). `inference` e `users` PODEM ser concedidos pela linha de comando ou pela administração.
- **FR-041**: Resolução, listagem e gestão de Assistants de usuário (Assistant Directory) DEVEM exigir, para Principal de chave, o escopo `inference`; sem ele, a resposta DEVE ser a de Assistant inexistente e a listagem DEVE vir vazia. O escopo `users` não concede nada nesta spec: ele vale nas operações de contas e grupos (012) que a 008 expõe.
- **FR-042**: Os escopos de uma chave NÃO DEVEM mudar depois da emissão; a rotação (FR-028) DEVE preservá-los. Mudar escopos é emitir outra chave e revogar a anterior (FR-030).
- **FR-043**: O armazenamento persistente DEVE ganhar os escopos por migração nova do próprio módulo, aplicável sobre uma instalação com dados: toda chave existente DEVE receber `{inference}`, e a que tem o grupo de administração, `{inference, admin}`; nenhuma chave e nenhum acesso existente se perdem.
- **FR-044**: O módulo DEVE expor o seam **Subject Erasure**: apagar, dado um subject, o ator que o pede e o pseudônimo
  (FR-048), os Assistants de usuário do dono, todas as chaves de API do subject (ativas e revogadas) e as entradas do subject no `allow` das sobreposições de `auth`, devolvendo um relatório com a contagem de cada tipo e os avisos ([ADR-058](../../docs/adr/ADR-058-apagar-conta-em-cascata.md)). A operação DEVE ser idempotente: repetida, devolve zero nas contagens e os mesmos avisos, sem erro.
- **FR-045**: A remoção de uma entrada de `allow` de uma sobreposição DEVE gravar uma versão nova da sobreposição, com o ator como autor e entrada no histórico (FR-021). Se a entrada era a única, a versão nova DEVE ficar com `allow` vazio — única exceção à FR-031, que vale para as gravações da administração —, a sobreposição NÃO DEVE ser descartada nem ampliar o acesso, e o Assistant DEVE ficar indisponível com motivo `override.auth` até um admin corrigir ou descartar (FR-020); o apagamento NÃO DEVE ser recusado por isso.
- **FR-046**: Referências ao subject no `assistants.yaml` (entradas de `allow`) NÃO DEVEM ser alteradas; o relatório DEVE nomear cada Assistant que as tem, como aviso. Contadores de taxa do subject PODEM ser descartados.
- **FR-048**: O Subject Erasure DEVE receber o pseudônimo da conta apagada (`deleted:<16 hexadecimais>`, gerado pela 012;
  outro formato é recusado nomeando `pseudonym`) e trocar por ele cada citação do subject que fica no módulo: o autor
  (`updated_by`) das sobreposições, o ator do histórico e o subject nas listas `allow` das versões guardadas no histórico
  ([ADR-059](../../docs/adr/ADR-059-o-que-fica-do-apagamento-e-pseudonimizado.md)). O relatório DEVE contar essas trocas;
  repetido, devolve zero.
- **FR-047**: O Subject Erasure NÃO DEVE ser exposto por superfície HTTP nem pela linha de comando da 003: quem o chama é o apagamento de contas da 012, ligado pela composition root (011), que é quem decide a autorização.
- **FR-049**: O conjunto de escopos DEVE incluir `keys`, concedido só a chave `svc:<s>` (pela administração ou pela linha
  de comando); em outro subject, a emissão DEVE ser recusada nomeando `scopes`
  ([ADR-068](../../docs/adr/ADR-068-chaves-delegadas-por-sistema.md)).
- **FR-050**: A chave delegada (com `keys`, sem administrar) DEVE emitir só `user:<s>/<id>`, com `<id>` em
  `[A-Za-z0-9][A-Za-z0-9._@+-]{0,127}`, escopos `{inference}` e grupos contidos nos dela, sem o de administração; senão,
  recusa nomeando `subject`, `scopes` ou `groups`.
- **FR-051**: A chave delegada DEVE listar, revogar e rotacionar só as chaves cujo subject começa com `user:<s>/` e que
  cabem no teto do FR-050 (`{inference}`, grupos contidos nos dela, sem o de administração); a de fora DEVE responder
  `NotFound`, como a inexistente.
- **FR-052**: O subject OIDC que contém `/` NÃO DEVE autenticar.
- **FR-053**: O `api.py` DEVE expor `delegated_prefix(principal)`, o namespace da chave delegada (`user:<s>/`) ou `None`,
  para a 008 restringir o relatório de uso.


### Key Entities

- **Principal**: identificador (`user:…`, `svc:…`), esquema, grupos e, só no esquema de chave, escopos.
- **API Key**: identificador público, hash, subject e grupos do dono, escopos (imutáveis), rótulo, estado (ativa ou revogada), instante de emissão, da última rotação e da revogação; a chave em claro não é armazenada.
- **Scope**: `inference` (resolver e usar Assistants), `users` (contas e grupos, na 012 pela 008), `admin` (administração; só com o grupo de administração, só pela linha de comando).
- **Erasure Report**: subject, contagens de Assistants de usuário, chaves e entradas de sobreposição apagadas, e avisos (Assistants do YAML que citam o subject). Um subject pode ter várias chaves ativas. "Sistema" não é entidade: é o subject `svc:…` de uma ou mais chaves.
- **Assistant**: configuração nomeada (ver FR-004); origem sistema ou usuário; dono (quando de usuário). Nome de usuário leva o prefixo `~` e é único por dono; nome de sistema é único na instalação e não começa com `~`. `visibility` define defaults de segurança (FR-012), não a listagem.
- **Execution Grant**: configuração efetiva de uma execução — Assistant, Principal, flow, packs ordenados, aliases MCP, coleções, tools permitidas, tools de escrita, política de modelo por papel, limites.
- **Rate Budget**: contador por (Principal, Assistant).
- **User Assistant Policy**: seletor (grupo ou `*`), packs, flows e coleções permitidos, allowlist de modelos, teto de limites, permissão de tools de escrita (default: não); declarada pelo operador, avaliada em ordem (primeira que casa).
- **System Override**: Assistant de sistema, seção (`models`, `mcp` ou `auth`), conteúdo, estado (ativa ou inativa, com motivo), versão, autor, instante; histórico de versões.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em teste automatizado, um Principal não autorizado não consegue distinguir Assistant privado existente de inexistente por nenhum campo da resposta.
- **SC-002**: 100% das execuções partem de um Execution Grant; teste adversarial confirma que nenhuma capacidade fora do grant é alcançável.
- **SC-003**: Adicionar ou alterar um Assistant exige zero mudanças de código; Assistants de usuário ficam disponíveis sem restart.
- **SC-004**: 100% das referências pendentes em Assistants são detectadas antes de servir tráfego.
- **SC-005**: 100% das requisições com campos de ampliação são rejeitadas antes de qualquer chamada de modelo.
- **SC-006**: Uma sobreposição gravada vale na requisição seguinte, sem restart; e nenhuma sobreposição amplia o que o YAML permite (allowlist, tools de escrita em público), verificado por suíte adversarial.
- **SC-007**: Em teste, nenhum token emitido para o chat é aceito na superfície de administração, e nenhum Principal fora do grupo de administração distingue uma rota de administração de uma inexistente.
- **SC-008**: Depois da passada da US11, zero ocorrências do prefixo `aic_` de chave e das audiências `ai-core`/`ai-core-admin` no código, nos testes, na configuração e nos documentos vivos do workspace e das specs do core (fora do histórico do ADR-037, item 6, do contrato da instalação, do `CLAUDE.md`, do cookie da 012, que muda na passada dela, e dos testes e textos que nomeiam o antigo de propósito), e as suítes do workspace e da console passam.
- **SC-009**: Em teste, 100% das rotações deixam o segredo anterior não autenticado já na requisição seguinte, e nenhuma resposta, listagem ou registro, fora a da própria rotação, contém a chave em claro ou o hash.
- **SC-010**: Uma sobreposição de `auth` vale na requisição seguinte, sem restart; suíte adversarial confirma que nenhuma sobreposição põe `*` num Assistant privado, deixa esquemas ou `allow` vazios, sobrepõe `auth` não liberado ou altera `visibility`.
- **SC-011**: Em suíte adversarial, nenhuma chave sem o escopo `admin` é admin, nenhuma chave sem `inference` resolve ou lista um Assistant, e nenhuma emissão pela administração sai com `admin`; e, depois da migração, 100% das chaves existentes autenticam com o mesmo acesso de antes.
- **SC-012**: Depois do apagamento de um subject, zero Assistants de usuário, chaves e entradas de sobreposição dele restam no armazenamento do módulo, em memória e no Postgres, e nenhuma linha do schema `assistants` cita o subject (ADR-059); a segunda execução devolve zero em todas as contagens.
- **SC-013**: Em suíte adversarial, nenhuma chave delegada emite fora do namespace, com escopo além de `inference` ou
  com grupo que não tem, nem lista, revoga ou rotaciona chave de outro subject; e nenhum token OIDC chega a um subject
  com `/`.

## Assumptions

- Um operador por instalação, com múltiplos usuários. Isolamento entre organizações (multi-tenancy) está fora de escopo; instalação separada é o default (arch-v1 Parte IX).
- O emissor OIDC é o provedor da própria plataforma (012) ou, como alternativa de instalação, um externo — nunca os dois. Senhas, contas e login são da 012; a 003 só verifica o token. *(Emendada em 2026-10-13 pelo [ADR-030](../../docs/adr/ADR-030-a-plataforma-e-o-provedor-de-identidade.md); antes: "Provedor OIDC externo; a plataforma não gerencia senhas.")*
- Chaves de API são emitidas pelo operador; a primeira sai pela linha de comando, já que o endpoint de administração exige uma credencial do grupo de administração.
- Sobreposições ficam em cache por processo, invalidado a cada gravação — a mesma premissa de processo único dos contadores de taxa.
- A verificação de que o modelo solicitado existe no provider é feita pela spec 006; esta spec aplica a allowlist.
- US12 e US13 (ADR-040): expiração de chaves, "último uso" e o subject no trace e no uso ficam para um ADR próprio; a rotação mantém o identificador estável para não fechar essas portas.
- US14 (ADR-057): o mapa de rota para escopo nas superfícies é da 008; as regras de não escalar do escopo `users` (não tocar no grupo de administração nem em seus membros) são da 012. Escopos em token OIDC estão fora de escopo.
- US15 (ADR-058): quem apaga a conta e decide a ordem da cascata é a 012; a auditoria de tools de escrita (004) e o uso (009) não são dados da 003 e ficam como estão.
- US11 (ADR-037): a instalação continua presa a uma tag antiga do core, com os nomes antigos de ponta a ponta, até a passada dela; o pack de domínio, que usa a credencial de teste exportada, a recebe com o prefixo novo quando passar à tag nova (101).
