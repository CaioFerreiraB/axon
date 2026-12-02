# axon — Plataforma Axon (SDD com spec-kit)

Este repositório é o **Spec-Driven Development** da plataforma: `axon-ai` (runtime genérico), `axon-generic` (pack de referência)
e `axon-scouting` (pack de domínio escoteiro). Spec-kit 1.0.6, integração Claude em modo skills (`/speckit-*`).

## Onde está cada coisa

| O quê | Onde |
|---|---|
| Princípios (lidos por toda skill do spec-kit) | `.specify/memory/constitution.md` |
| Mapa de módulos, seams e dependências | `specs/README.md` |
| Uma spec por módulo + insumo técnico | `specs/NNN-nome/spec.md` e `specs/NNN-nome/design.md` |
| Decisões arquiteturais | `docs/adr/` |
| Estilo arquitetural (microkernel · monolito modular · hexagonal) e seus motivos | ADR-012 e `docs/relatorio-estilo-arquitetural.md` |
| Fases → specs/user stories | `docs/roadmap.md` |
| Arquitetura original (histórico, "arch-v1") | `docs/archive/architecture-v1.md` |
| Overrides de template do projeto | `.specify/templates/overrides/` |
| Marca (símbolo, lockups, tokens, voz) e regras visuais | `brand-kit/`, `DESIGN.md`, `PRODUCT.md`; ADR-037 a ADR-039 |
| Site público (GitHub Pages: home, tutoriais, referência da API, agents) | `site/` (Astro); referência gerada do OpenAPI da 008 (`axon openapi`, ADR-066); `.github/workflows/site.yml`; direção em `.impeccable/surfaces/axon-site.md` |

## Regras para trabalhar neste repositório

1. **Modularidade é inegociável (princípio II).** Antes de mexer numa spec ou em código, leia a seção *Module Boundary* dela e a
   tabela de seams em `specs/README.md`. Nunca referencie internals de outro módulo (nomes de nós, campos de estado interno,
   tabelas, classes privadas) — só seams. Se uma mudança exige editar outra spec, pare: ou um seam está mudando (precisa de ADR)
   ou a fronteira está sendo violada.
2. **`/speckit-plan`**: leia obrigatoriamente o `design.md` da pasta da spec e os ADRs citados. Essas decisões são pré-aprovadas —
   leve-as para `research.md` como "Decision / Rationale (ADR) / Alternatives", sem re-pesquisar. Divergência = ADR novo.
3. **`/speckit-specify` (spec nova)**: escolha o número no bloco do módulo — `0xx` core, `1xx` scouting, `2xx`+ packs futuros — e
   passe `SPECIFY_FEATURE_DIRECTORY=specs/NNN-nome` explicitamente (a numeração automática do spec-kit só faz "maior + 1").
   A seção *Module Boundary* é obrigatória (vem no template do projeto). Registre a spec em `specs/README.md`.
4. **Core agnóstico de domínio (princípio I)**: nada de escotismo em specs, código ou prompts do `0xx`.
5. **Idioma**: conteúdo em português; títulos de seção dos templates em inglês (compatibilidade com as skills).
6. **ADR aceito não se edita**: cria-se outro que o substitui (`docs/adr/README.md`).
7. **Portas e adapters (princípio XIII, ADR-012).** Dentro de cada módulo: `api.py` (seams), `domain/` (políticas puras),
   `ports.py` (portas secundárias), `service.py` e `adapters/` (infraestrutura). I/O, tempo, segredos e trace ficam atrás
   de portas; um módulo só importa o `api.py` de outro; só a composition root (spec 011) — ou o `pack.py`, num pack —
   instancia serviços e adapters. Todo `design.md` tem a seção "Portas e adapters". Porta nova só onde há I/O,
   não-determinismo ou troca prevista.

## Skills de design (interface, UX, gráficos)

Valem para toda superfície visual: a console (`axon-ai/console/`), as páginas da 012, os gráficos da conversa (ADR-052)
e a marca (`brand-kit/`). `DESIGN.md` e `PRODUCT.md` mandam sobre o gosto de qualquer skill.
- **Direção, crítica, auditoria e polimento: `impeccable`** (plugin; lê `DESIGN.md`, `PRODUCT.md` e `.impeccable/`).
  Tela nova ou redesenho começa por ele.
- **Animação e detalhe de interação: `emil-design-eng`** (easing, duração, press/hover, origem de popover,
  reduced-motion; revisão em tabela Before/After). Vários elementos animando juntos (stagger, crossfade, troca de
  view): `choreograph`.
- **Revisão de conformidade: `web-design-guidelines`** (Vercel Web Interface Guidelines, regras fixadas em
  `references/command.md`; saída `file:line`). Complementa o `audit` do impeccable e o axe do Playwright.
- **Gráficos: `dataviz`**, antes da primeira linha de qualquer gráfico, tile ou KPI (o `DailyChart` e a página Meio
  ambiente da console, o desenhista `axon-chart.js` da 008). A paleta dele é provisória: valem as 8 cores de série e os
  tokens do `DESIGN.md`.

## Fluxo por spec

```text
/speckit-clarify   → resolve ambiguidades (máx. 5 perguntas) e grava na spec
/speckit-plan      → plan.md, research.md, data-model.md, contracts/, quickstart.md
/speckit-tasks     → tasks.md (limite às user stories da fase, ver docs/roadmap.md)
/speckit-analyze   → consistência entre spec, plano e tarefas
/speckit-implement → executa tasks.md
```

**Spec ativa**: as skills usam `.specify/feature.json` (`{"feature_directory": "specs/NNN-nome"}`), que é local e fica fora do git.
Para trocar de spec: edite esse arquivo ou exporte `SPECIFY_FEATURE_DIRECTORY=specs/NNN-nome`.

## Reescrever um módulo

Ver "Como reescrever um módulo" em `specs/README.md`. Resumo:
- **Grafo do core** → só `specs/005-core-execution-engine/` muda; nomes de nós, estado interno e framework são livres (ADR-011).
  Na prática, troca-se `axon_ai/graph/adapters/langgraph/` e preservam-se `api.py` e `domain/` (ADR-012).
- **axon-scouting** → só `specs/1xx-*` mudam; o core enxerga o pack apenas pelo contrato 001 e pelo nome do flow preferido.

## Código

Implementado até agora: `axon-ai-contracts` (spec 001, Fase 0) em `axon-ai/packages/contracts/`; a distribuição
`axon-ai` em `axon-ai/packages/core/`, com o Pack Runtime (`axon_ai/packs/`, spec 002, Fase 1: US1, US2, US3 cenários
2–4), o trace por requisição (`axon_ai/observability/`, spec 009, Fase 1: US1) — seam Trace Sink com eventos tipados,
consulta por requisição, redação de credenciais e backends de memória e JSONL (`axon_ai/eval/`, o harness, é Fase 6) —
o Model Router (`axon_ai/llm/`, spec 006, Fase 1: US1) — resolução de papel a partir de uma Model Policy, allowlist,
saúde sob demanda, trace por chamada e o provider local do Ollama pela camada compatível com OpenAI (SDK `openai`,
confinado a `adapters/` por import-linter), mais o provider simulado do perfil de teste; OpenAI e OpenRouter chegaram na Fase 3 (abaixo)
— e o motor de execução (`axon_ai/graph/`, spec 005, Fase 1: US1) — seam Execution Engine (`run(grant, request)` →
token, progresso e evento final), o flow `chat` em LangGraph (framework preso a `adapters/langgraph/` por
import-linter) e o grant chegando como `Protocol` estrutural até a 003 existir (substituído pelo grant da 003 na Fase 3,
ADR-018); `agentic` é Fase 3 (abaixo) e `rag_first`, Fase 5
— e a API HTTP (`axon_ai/http/`, spec 008, Fase 1: US1) — chat completions compatível com OpenAI, com e sem streaming
SSE, nas superfícies `/v1` e `/private/v1`, com autenticação e resolução de Assistant atrás de portas até a 003
existir; listagem de modelos, conversas e fila são Fases 2 e 7 — e a composition root (`axon_ai/bootstrap/`, spec 011,
Fase 1: US1, US2 em memória, US3) — boot por etapas declaradas com falha fechada, perfis `memory` e `test`, resolvedor
de grant a partir de `assistants.yaml` e o comando `axon serve`; saúde agregada e subcomandos de módulo são Fase 2.
**A Fase 1 do roadmap está completa**: `axon serve` sobe a plataforma e uma conversa atravessa HTTP, motor, packs e
modelo local;
e o pack de referência `axon-generic` em `axon-ai/packages/generic/` (spec 010, Fase 1: US1) — prompt de uso geral,
tool nativa `calculate` e validator `non_empty_answer`, descoberto pelo entry point `axon.packs` como qualquer pack
externo (a Fase 3 da 010 está abaixo). O resto dos caminhos-alvo está nos `design.md`, no layout hexagonal do ADR-012.
Decidido em 2026-09-15 (plano da 001) e revisto em 2026-10-07 (ADR-021): `axon-ai/` **permanece** neste repositório
— as tags `contracts-v*` são criadas aqui, e packs de domínio vivem em repositórios próprios, ligados como submódulos na
raiz (`axon-scouting/`);
Python 3.14 no workspace, piso 3.12 em `axon-ai-contracts`; CI em `.github/workflows/` da raiz. O `axon-scouting` mora
no repositório privado `CaioFerreiraB/axon-scouting` (submódulo `axon-scouting/`): o código dele é commitado lá, e aqui só
muda o ponteiro; ele depende só de `axon-ai-contracts`, resolvido pela tag `contracts-v*` deste repositório.

**A Fase 2 do roadmap está completa.** O módulo Assistants & Access (`axon_ai/assistants/`, spec 003, US1–US7):
autenticação OIDC (JWT verificado localmente contra o JWKS) e por chave de API (só o hash; emissão e revogação pela CLI
e pela superfície privada, restritas ao grupo de administração), resolução de grant com 404-não-403, allowlist aplicada
na resolução, orçamento em janela deslizante, Assistants de usuário `~nome` sob políticas por grupo e validação de
referências. É o primeiro módulo com Postgres — psycopg 3, schema `assistants`, migrações SQL no próprio adapter
(ADR-015) —, e o grant carrega a `ModelPolicy` da 006 (seta 003 → 006, ADR-016). Da 002, a US4: `packs list` e `packs
check` em `axon_ai/packs/adapters/cli.py`. Da 008, a Fase 2 (US2, US3, US4 de Assistants, US5, US7): a API consome os
seams da 003 direto (`Authorization: Bearer`, erros no envelope da OpenAI, 424 para Assistant indisponível), com
`/models`, a requisição nativa `POST /chat`, o CRUD de Assistants de usuário em `/v1/assistants`, a superfície privada
(`/packs` e `/admin/keys` só para o grupo de administração, `/health` para qualquer chave) e as conversas no servidor,
em memória e em Postgres (schema `http`). Os endpoints de MCP chegaram na Fase 3 (abaixo).
Da 011, a Fase 2 (US2 persistente, US4, US5) liga tudo isso: três perfis — `memory`, `persistent` (Postgres em
`AXON_DATABASE_URL`, migrações de `assistants` e `http` na etapa `adapters`) e `test` —, todos com a autenticação
real da 003 (o anônimo saiu; o `memory` aceita a chave de `AXON_DEV_API_KEY`, e o `test` exporta `TEST_OIDC_TOKEN`
e `TEST_API_KEY` em `axon_ai.bootstrap.profiles`); a raiz `axon` com `serve`, `packs list|check`, `assistants
validate`, `keys create|list|revoke|rotate` e `health`, registrados numa lista em `bootstrap/cli.py`; a saúde agregada
(`bootstrap/health.py`, 503 só quando o banco ou uma etapa crítica falha); e a expiração periódica das conversas no
ciclo de vida da app. O pool do psycopg pertence ao laço em que abre: o de serviço abre no ciclo de vida da app, e o
boot e a CLI usam uma sessão de armazenamento própria (`wiring.storage`).

**A Fase 3 do roadmap está completa.** O registry e o cliente MCP (`axon_ai/mcp/`, spec 007, US1–US6) existem como módulo: servidores
por alias — globais pela API (`http`/`sse`) ou pelo arquivo do operador `mcp.yaml` (único lugar de `stdio` e dos hosts
internos e da allowlist de hosts de destino), e de usuário com prefixo `~`, sempre `https` e sem credencial —, política por
servidor com allowlist de tools obrigatória, credencial só por referência (`AXON_MCP_SECRET_<REF>`), descoberta com
cache por TTL e o cliente restrito ao grant (`client_for(grant)`, com `discover` que devolve também os servidores com
falha). O SDK oficial `mcp` (2.x, com `httpx2`) fica em `adapters/`; o transporte HTTP aplica a política de rede a cada
conexão, conectando no IP validado (fecha DNS rebinding). Postgres no schema `mcp` (ADR-015). A 008 o expõe na
Fase 3: `/v1/mcp` (servidores do próprio usuário, `available` e saúde do próprio servidor) e `/private/v1/mcp` (globais,
só para o grupo de administração, 404 para os demais; entradas do `mcp.yaml` somente leitura), com o corpo no formato do
`mcp.yaml` e nenhuma resposta com valor de credencial.
O catálogo de capacidades e o gateway de tools (`axon_ai/capabilities/`, spec 004, US1–US5) também existem como módulo:
uma sessão por execução (`Capabilities.open(grant, ToolContext)`) monta o catálogo — tools de pack, retrievers com todas
as coleções no grant e tools de MCP pelo cliente restrito da 007, com namespace, `allowed_tools`/`write_tools` exatos — e
executa chamadas (fora do catálogo é "tool inexistente"; argumentos validados com `jsonschema`, sem regex de terceiro
em esquema de MCP; prazo e tamanho do gateway; resultado cercado em `<tool_result>` com o conteúdo neutralizado). Tool
de escrita é auditada **antes** de executar (sem auditoria, não executa), em memória ou Postgres (schema
`capabilities`); `audit_command` em `adapters/cli.py`. Cada chamada vira o evento `tool_call` da 009 (acrescentado
nesta passada). A 002 já expõe o seam **Pack Toolset** (`PackRuntime.toolset(composition)`, US3 cen. 1), que cumpre
a porta `PackToolSource` da 004. A 003 (passada de encaixe da Fase 3) valida as referências que o loop usa: papéis de
modelo exigidos pelo flow — o motor os publica em `ExecutionEngine.flow_roles()` (ADR-019) e a 011 os injeta, então um
Assistant `agentic` sem `controller` fica indisponível (424 pela API) —, entradas de `allowed_tools`/`write_tools`
sempre com namespace, de um pack ou MCP do próprio Assistant e, para pack, de tool que ele oferece, e a colisão de alias
MCP com pack; Assistant de usuário que viole uma delas é recusado na criação e na atualização, nomeando o campo.
O motor tem o flow `agentic` (spec 005, US2): a sessão de tools da 004 abre depois da preparação; a cada iteração o
papel `controller` devolve uma ação por `response_format` (um ramo `anyOf` por tool do catálogo, parâmetros sem regex),
o gateway executa e o resultado cercado volta pelo formato nativo de tool (`assistant` com `tool_calls` + `tool`), com
a `FENCE_INSTRUCTION` no sistema. Limite do grant ou 3; teto de contexto do grant aplicado ao loop e à geração
(estimativa por caracteres, resultados mais antigos omitidos com marca); falha do controller segue para a geração.
As políticas são puras em `axon_ai/graph/domain/` (`actions`, `limits`, `budget`, `transcript`). Mudanças de seam no
ADR-018: o motor recebe o `ExecutionGrant` da 003 (reexportado pelo `api.py` da 005) e `ExecutionIssue` tem `severity`
(`error`/`notice`; `ExecutionFinished.ok` ignora `notice`). A decisão do controller é o evento `controller_decision` da
009 (ADR-017). O `ExecutionService` aceita `capabilities` (seam da 004): sem ele, `agentic` não está em `flows()`.
A 008 decide o desfecho por `severity` (FR-022): só `notice` → 200 e `finish_reason: "stop"`; algum `error` → 502 sem
streaming, com `x-should-retry: false` para o SDK oficial não reexecutar o loop (nem tools de escrita). Checkpoint
adiado até haver retomada (FR-014).
A composition root (011, passada de encaixe da Fase 3) liga tudo isso nos três perfis: portas `mcp_store`, `mcp_dns`,
`mcp_transports`, `mcp_secrets`, `mcp_cache` e `audit` (memória; Postgres no `persistent`, com as migrações de `mcp` e
`capabilities`; no `test`, um transporte MCP programado sem servidores); o `mcp.yaml` (`AXON_MCP_FILE`) lido na etapa
`configuration`; a etapa nova `mcp_registry` (sem rede; entrada com problema ou credencial sem
`AXON_MCP_SECRET_<REF>` degrada; logger `mcp` fixo em `INFO`); o gateway no motor (`agentic` em `flows()`); a 003
validando contra o registry real; um item de saúde não crítico `mcp:<alias>` por servidor global; `axon audit`; e
`AXON_TOOL_TIMEOUT_MS`/`AXON_TOOL_MAX_RESPONSE_BYTES`/`AXON_MCP_DISCOVERY_TTL`. O `McpService` da plataforma
fica em `Platform.mcp` para as rotas da 008. As suítes trocam portas na montagem —
`platform(profile="test", overrides={"providers": …, "mcp_transports": …})` — para programar controller e servidores
MCP (portas de armazenamento não se trocam); sem trocas, o modelo simulado do `test` responde `{"action": "answer"}`
como controller. Uma conversa `agentic` + MCP atravessa a API sem rede
(`tests/bootstrap/integration/test_platform_agentic_mcp.py`).
Os providers remotos da 006 (US2–US5) também: `OpenAIProvider` e `OpenRouterProvider` são arquivos finos sobre a
camada compatível (`adapters/remote.py`), com a credencial lida uma vez, na construção, pela porta `SecretResolver`
(`AXON_OPENAI_API_KEY`/`AXON_OPENROUTER_API_KEY`; ADR-020) — sem ela, o remoto fica registrado e explica a falta
na saúde e na chamada, sem tocar a rede, e o valor da chave nunca entra em mensagem. O `ModelRef` recusa roteamento
automático (`openrouter/auto` e o namespace `openrouter/…`) na construção, antes da allowlist. Nenhuma chamada do papel
`controller` sai sem `response_format` de esquema (guarda pura em `llm/domain/output.py`, aplicada no cliente
instrumentado, com `ModelCall` de erro); o adapter envia `strict: true` e, no OpenRouter, `require_parameters`; recusa
do provider é `ModelCallFailed`, sem reenvio. A 011 monta `llm_secrets` (ambiente no `memory`/`persistent`, memória
vazia no `test`) antes de `providers`, que nos dois primeiros perfis tem `ollama`, `openai` e `openrouter`.
Onde o provider segue as regras da API da OpenAI (`OpenAIProvider` e modelos `openai/…` do OpenRouter —
`_follows_openai_rules`), o adapter as cumpre por quem chama (ADR-023): o esquema de saída vai no subconjunto estrito
(`llm/domain/strict.py`: raiz embrulhada em `value`, opcional obrigatório e anulável, `additionalProperties: false`,
`type` inferido em `const`/`enum`; o que não tem equivalente falha antes da rede) e a conversão é desfeita no conteúdo
da volta; nomes de função com namespace viram apelidos na ida (`llm/domain/names.py`) e voltam nas `tool_calls`. Com
isso a OpenAI serve de controller do `agentic` sem mudança na 005 (verificado com `openai/gpt-4.1-nano`). A integração
paga (`tests/llm/integration/test_remote_real.py`) só roda com as credenciais no ambiente.
A 010 fechou a fase (US2): o `axon-generic` **continua pack** — a FR-005 é regra permanente, e ele agrega `calculate` e
`non_empty_answer` além do prompt — e **sem flow preferido** (FR-007): o Assistant genérico com MCP declara `flow:
agentic`, `controller` e `mcp`; `packs: [generic]` sem `flow` segue no `chat`. O prompt é neutro quanto ao flow
(FR-008): orienta a usar os resultados de ferramentas que a conversa trouxer e nunca manda chamar ferramenta — no
`agentic` ele só chega à geração. A US2 é provada no core sem importar `axon_generic` (o prompt vem pelo seam `PackHooks`)
em `tests/bootstrap/integration/test_generic_agentic_mcp.py`; `test_generic_agentic_real.py` repete com um Ollama de
verdade, só com `OLLAMA_BASE_URL`.

**A Fase 4 do roadmap está completa.** As tags `contracts-v0.1.0` e `v0.1.0` (core e `axon-generic`) existem (ADR-021), e o pack de domínio `axon-scouting` (spec 101,
Fase 4: US1–US3) mora no submódulo `axon-scouting/` (repositório privado `CaioFerreiraB/axon-scouting`): pack `scouting`
0.1.0, dependendo só de `axon-ai-contracts>=0.1,<0.2`, resolvido pela tag por SSH. Na Fase 4 o manifest declara só nome
e versão (o `rag_first`, a coleção e o esquema de configuração chegam na Fase 5, com a US5); o prompt manda declarar
que nenhum documento foi consultado e nunca citar documento (FR-011); e `prepare_context` é uma derivação pura de
(pergunta, dia de referência, léxico) — ramo, temas, tipos de documento e vigência como **intervalo**, com consulta
histórica (`include_superseded`, `previous_version`) —, publicada em `context` e `retrieval_filters`. O dia de
referência é o de Brasília (UTC−03:00 fixo; o core entrega UTC). O léxico (`context/lexicon.py`) é dado em código; a
semente foi aprovada como primeira versão. A suíte padrão roda só com os contratos (SC-003); a integração com a
plataforma fica no grupo opcional `platform` (o `axon-ai` pela mesma tag, Python 3.14) e usa só a superfície da 011
para packs externos (variáveis `AXON_*` e `platform(profile="test")`). Rode dentro de `axon-scouting/`:
`uv run pytest && uv run mypy && uv run ruff check && uv run lint-imports`, e a integração com
`uv run --python 3.14 --group platform pytest tests/integration`. Código do pack é commitado no `axon-scouting`; aqui, o
SDD e o ponteiro do submódulo. O esqueleto da 104 também está lá (`axon_scouting/validators/`): `citation_integrity`
(só fica citação `[[chunk_id]]` que esteve no `generation_context`; as válidas viram `[n]` com a proveniência; sem
nenhuma, aviso de "não fundamentada") e `validity_notice` (aviso para citação não `vigente`, inclusive vigência não
confirmada, sem duplicar o que o modelo já disse) — testados com Turn Views sintéticas e **não publicados** pelo pack
até a Fase 5. A instalação (002 US5) mora no submódulo `axon-deploy/` (repositório privado
`CaioFerreiraB/axon-deploy`, ADR-009 e ADR-022): Dockerfile em três estágios — `core` (contratos, core e
`axon-generic` da tag `CORE_REF`, hoje `v0.2.0`), `packs` (o build-arg `PACKS` + `axon packs check`, que falha o
build com pack incompatível) e `runtime` (sem `uv`, `pip` nem `ensurepip`; usuário sem escrita no ambiente) —, código
privado por montagem SSH do BuildKit (identidades `core` e `packs`, `--no-sources`), `config/packs.yaml` na imagem e
`config/assistants.yaml` montado. `scripts/check-build.sh` é o teste da US5 (local, com o agente SSH; na CI, com deploy
keys só de leitura do `axon` e do `axon-scouting`). Os contratos estão em `0.1.1`
(ADR-024): um validator pode implementar `StreamingValidator` (`open_stream` → sessão com `feed`/`finish`, igual ao
`validate` e só acrescentando no fim); o Pack Hooks abre o filtro com o prefixo desses validators
(`open_answer_stream`) e o motor passa cada pedaço da geração por ele, emitindo depois, como token, o que os validators
em lote só acrescentam. O `citation_integrity` da 104 já filtra (nenhuma citação inventada sai, nem em streaming).

**A Fase 5 do roadmap está completa.** A 102 (US1–US5) existe no `axon-scouting`: `rag/index/` é o seam *Índice do
scouting* — `api.py` com `IndexedChunk`, `IndexFilters` (vigência como intervalo, `include_superseded`,
`previous_version`, ramo ou geral, tipos), `IndexVersion` e `ChunkIndex` (`search`/`get`/`version`, erros
`IndexUnavailable` e `IndexMismatch`) —, com o `QdrantIndex` (um build por coleção atrás de um alias trocado numa
operação, RRF nativo sobre `dense` + `sparse` com IDF, versão do índice na `metadata` da coleção, texto original em
pontos sem vetor) e o `MemoryIndex` (as mesmas fórmulas), numa suíte de conformidade contra memória, Qdrant local e
servidor (`AXON_SCOUTING_TEST_QDRANT_URL`, job `qdrant` da CI). O denso é o `multilingual-e5-small` em ONNX no processo,
fixado por revisão e sha256 (`axon-scouting-corpus model fetch`, nunca baixa em runtime); o esparso, BM25 com stemmer
português. `rag/ingestion/` é o pipeline offline: catálogo `corpus.yaml` validado por inteiro, linhagem sem relógio
(status pela posição; vigência numa data pelas datas), PDFium, limpeza (índice, cabeçalho corrido, hifenização,
crédito de foto), unidade normativa pelo tipo (regra no POR, artigo no estatuto e na resolução), janelas que não
cortam frase, ids determinísticos e execução tudo ou nada que reaproveita os vetores do que não mudou. A CLI
`axon-scouting-corpus` (`ingest`, `reindex`, `status`, `original`, `model fetch`) é composta no `pack.py`. O corpus
inicial — POR 2025 v2.1, Estatuto 2024, Resolução CAN 08/2021 e "Escotistas em Ação — Ramo Lobinho", catálogo revisado
pelo curador, `source_url` em cada entrada — mora em `axon-scouting/corpus/`, no git normal; ingerido, dá 413 chunks
(197 regras, 74 artigos). Configuração por `AXON_SCOUTING_QDRANT_URL`, `AXON_SCOUTING_QDRANT_API_KEY`, `AXON_SCOUTING_INDEX` e
`AXON_SCOUTING_EMBEDDING_DIR`. A 103 (US1–US5) também existe: `rag/retrieval/` tem o `ScoutingRetriever` (o `Retriever`
da 001 sobre `rag.index.api`), que traduz os `retrieval_filters` da 101 sem ler relógio (temas ignorados; filtros
ausentes ou com chave desconhecida → `InvalidFilters`), devolve `score` = similaridade densa — a 102 passou a devolver
`IndexedChunk.similarity` (ADR-025) — e ordena pela fusão com empates desfeitos por metadados (vigente, ramo, tipo),
sem pesos, gravando as marcas nos metadados; o `MetadataReranker` reconstrói essa ordem sem depender da entrada; a
tool `search_docs` devolve 5 trechos por padrão (teto 30). No corpus real a similaridade do e5 é comprimida (coberto
0,85–0,92; fora do corpus até 0,84): o limiar do portão precisa da 105.
O motor tem o flow `rag_first` (spec 005, US3–US4): depois da preparação, abre a sessão de tools e executa cada tool de
recuperação do catálogo com a pergunta e `top_k = candidates` (os filtros do pack vão opacos pelo gateway); recuperação
com status diferente de `ok` é `RetrievalFailed` (`error`) e encerra **sem gerar**. Cada pack reordena os próprios
chunks com o reranker dele (`PackHooks.reranker(composition, pack)`, toque na 002; trecho estranho, repetido, além de
`top_k` ou exceção → `RerankFailed` `notice` e a ordem do retriever), e a junção vai pelas cabeças dos grupos, sem
desfazer a ordem de cada reranker. O portão (`graph/domain/gate.py`, puro) cobre quando há trechos e, havendo limiar,
o melhor score o alcança — **sem limiar por default**; sem cobertura, escala para o loop do `agentic` só se o Assistant
declara `controller` (e há tool), senão gera sem trechos com `CoverageInsufficient` (`notice`). A decisão é o evento
`coverage_gate` da 009 (ADR-017). No caminho coberto, uma chamada de modelo (SC-003): os trechos entram como passo de
tool sintético (`ToolStep.synthetic`, resultado de `ToolSession.fence_chunks`, toque na 004), cortados por posição no
teto (`fit_chunks`), e o `generation_context` é exatamente o que entrou. Todo trecho que o core mostra ao modelo traz
`[documento — seção, p. N · id: <chunk_id>]` (ADR-026), e a recuperação acima do limite do gateway é cortada por trecho
inteiro (`render_within`). `flow_roles()["rag_first"] == ("generation",)`; `RagSettings` vem de `AXON_RAG_CANDIDATES`
(20), `AXON_RAG_PASSAGES` (5) e `AXON_RAG_MIN_SCORE` (sem valor = sem limiar), pela 011, que também passou a
atender o `CollectionCatalog` da 003 pelo Pack Registry (`PackCollectionCatalog`: existem as coleções dos retrievers de
packs habilitados). Prova ponta a ponta sem rede em `tests/bootstrap/integration/test_platform_rag_first.py`. O core está na tag `v0.2.0`
(contratos `0.1.1`, `axon-generic` 0.1.0).
O pack `scouting` está em 0.2.0 (101 US4–US5, com a 104 publicada): o manifest declara `rag_first`, a coleção lógica
fixa `scouting` (o que se configura é o **índice**, o alias no Qdrant) e o `config_schema` — `qdrant_url` (default
`http://localhost:6333`) ou `qdrant_path` (embutido), `index` (`scouting`), `embedder` (`e5`, que exige `embedding_dir`
com `model.onnx` e `tokenizer.json`, ou `hashing`, só para suítes), `default_limit`/`max_limit` (5/30) —, com os
defaults e as combinações conferidos por `read_config` no `pack.py` (configuração inválida deixa o pack em erro, na
introspecção; `packs.yaml` sem `config` falha, porque o default é o e5). A chave do Qdrant vem só de
`AXON_SCOUTING_QDRANT_API_KEY`. O `pack.py` compõe, dentro dos hooks, o `QdrantIndex` (cliente sem checagem de versão na
carga), o `ScoutingRetriever` (tool `scouting.search_docs`), o `MetadataReranker` e os validators `citation_integrity`
e `validity_notice`, nessa ordem. O prompt da Fase 5 traz as cinco prioridades de fonte (US4), a citação `[[id]]` pelo
identificador depois de `id:` (ADR-026), o caminho sem trechos ("nenhum documento oficial foi encontrado") e a
vigência. Contratos e core vêm da **mesma** tag `v0.2.0` (o `uv` não aceita duas fontes para os contratos). A US5 é
provada ponta a ponta no grupo `platform` (`tests/integration/test_rag.py`: Qdrant embutido, embedder de teste, uma
chamada de modelo, citação `[1]`), e uma conversa real com o índice e o e5 cita POR e manual com página e vigência.
A CI do `axon-scouting` marca os submódulos do `axon` com `update = none` antes do `uv sync` (o `uv` os
inicializaria ao clonar a tag, e a deploy key não os lê). A instalação (`axon-deploy`, passada de encaixe da Fase 5
na 002, research R31–R35) traz o RAG: `CORE_REF` `v0.2.0` e o `axon-scouting` fixado no commit da Fase 5; o estágio
`packs` baixa o e5 (`axon-scouting-corpus model fetch /opt/axon-scouting/e5-small`, verificado por sha256) antes do `packs
check`, e o `runtime` o copia; `ORT_DISABLE_TELEMETRY=1`. O `config/packs.yaml` dá ao `scouting` `qdrant_url:
http://qdrant:6333` e o `embedding_dir`; o Assistant `scouting` não declara `flow` (logo `rag_first`) e concede a
coleção. O `docker-compose.yml` sobe o Qdrant (`v1.19.2`, volume `qdrant-data`, sem porta publicada; chave opcional, o
mesmo valor em `QDRANT_API_KEY` e `AXON_SCOUTING_QDRANT_API_KEY`) e a porta do host vem de `AXON_HOST_PORT`. A
ingestão usa a CLI da própria imagem com o `corpus/` de um clone do `axon-scouting` montado (`docker compose run --rm -v
../axon-scouting/corpus:/corpus:ro axon axon-scouting-corpus ingest /corpus/corpus.yaml`). O estágio `core` já clona o
`axon` sem submódulos, então o deploy não precisa do ajuste da CI do pack. Segue a 105 (limiar do portão — sem
ele, pergunta fora do corpus ainda chega à geração com trechos); a curadoria do catálogo fica para depois do
desenvolvimento.

**A Fase 6 do roadmap está em andamento.** A 009 (US2–US4) tem o harness de avaliação em `axon_ai/eval/`, adapter
primário sobre seams: `axon eval run --golden <yaml> [--assistant] [--judge provider/modelo] [--baseline]
[--update-baseline] [--force] [--report] [--principal svc:eval] [--annotate]` roda cada item do conjunto dourado pelo
Execution Engine com a data do item (o único caminho que fixa `reference_time`), sob o grant que a 003 resolve para o
`Principal` da rodada (a ACL do Assistant precisa admiti-lo), e lê o trace da requisição. O conjunto dourado é YAML
(`version: 1`), com evidência por **documento** (seção ou `chunk_id` opcionais, casamento normalizado — sobrevive a
mudança de chunking); item malformado vira `invalid` e o resto roda; evidência que nenhum candidato da rodada casa sai
como aviso "evidência não vista". Para medir, a 005 passou a emitir o evento `retrieval` da 009 (ADR-017) na validação:
os trechos candidatos, reordenados e entregues (id, score, proveniência; o **texto só dos entregues**, cortado em 2.000
caracteres e redigido — é o que o juiz lê). Métricas: recall@k, MRR, recall dos entregues e ganho do rerank (as
**determinísticas**, as únicas que barram o CI), citação resolvível/inventada/esperada, fidelidade e cobertura pelo
juiz offline (Model Router da 006, três julgamentos, média e variância; sem `--judge`, ausentes), latência e tempo até
o primeiro token p50/p95, tokens, chamadas, tokens/s, ações inválidas do controller, erros, e frações de flags e de rotas
do portão (informativas). Métricas de domínio vêm do pack pelo contrato 001 `0.1.2` (`axon_ai_contracts.eval`:
`EvalItem`, `EvalObservation`, `EvalMetric`, hook opcional `eval_metrics` — ADR-027), coletadas pela 002 (seam
`PackEvalMetrics`) e reportadas como `<pack>:<nome>`. Linha de base = um relatório JSON; tolerância absoluta por métrica
(default 0,02); saída 0, 1 (regressão determinística) ou 2 (entrada inválida). `axon eval compare` põe relatórios
lado a lado (benchmark: Assistants que diferem no modelo; RAM e CPU por `--annotate`). O core está na tag `v0.3.0`
(contratos `0.1.2`).
Da 105 (US1, US2), a infraestrutura de avaliação do scouting, sobre um conjunto **semente provisório** — a curadoria das
perguntas reais e a calibração (US3–US5) ficam para depois do desenvolvimento, por decisão do mantenedor: o pack
`scouting` 0.3.0 (contratos `>=0.1.2`, contratos e core da tag `v0.3.0`) publica em `eval_metrics` as métricas puras de
`axon_scouting/eval/` — `context_accuracy` (refaz a derivação da 101 para a pergunta e o dia do item e compara com
`extra.context`), `current_document_rate` (trechos entregues `vigente`, fora de item histórico) e
`validity_notice_rate` (flag `non_current_source` quando a resposta cita fonte não vigente; não determinística). Em
`axon-scouting/eval/`: `golden.yaml` (10 perguntas tiradas do corpus, `extra.provisional`, datas entre aspas),
validado sem o core contra `corpus/corpus.yaml` e o léxico (`tests/eval/test_golden.py`); `packs.yaml` (`embedding_dir:
.cache/e5`, relativo à raiz) e `assistants.yaml` (ACL `svc:eval`); e `baseline.json`, gerado com o corpus real, o e5 e
o gerador simulado do perfil `test`. O workflow `eval.yml` (filtro de caminhos: corpus, `rag/`, `prompts/`,
`context/`, `eval/`, `pack.py`, dependências) ingere o corpus num Qdrant de serviço com o e5 em cache e roda `axon-ai
eval run` contra a base; a integração (`tests/integration/test_eval.py`) chama o comando `axon` em subprocesso. 
**Revisão do RAG do scouting (2026-10-27)** — `docs/revisao-rag-scouting-2026-10.md`: diagnóstico com evidências e a
ordem das correções (102 ingestão → ADR do pack + 101/103 Filhotes e facetas → 103 reranker que lê a pergunta → core
só se medido → 101 prompt). O corpus tem 593 documentos e os PDFs ficam **fora do git** (`.gitignore` do pack; os
originais só na máquina de quem ingere, com URL e sha256 em `corpus/fontes.yaml`). Feito: a 105 US6 —
`scouting:fact_recall` (fatos de `extra.facts` no texto dos trechos entregues; o `pack.py` injeta a leitura do artefato,
só com `store: memory`), `eval/regression.yaml` com `eval/regression-baseline.json` (0,52) e o CI que confere o artefato
contra o catálogo (`tests/rag/ingestion/test_artifact_catalog.py`) em vez de reingerir. Toda correção do RAG mostra o
`fact_recall` antes e depois. Feita também a 102 US6 (texto indexado fiel à página): o `PdfiumParser` entrega, além do
texto bruto (o original), a ordem de leitura pela geometria das linhas (`domain/layout.py`: sem duplicatas, de cima
para baixo numa página de uma coluna) — o POR desenha o título de cada regra depois do corpo da página —, a limpeza
tira blocos corridos de várias linhas e o U+FFFE do PDFium, nenhum trecho fica só com título, e as janelas são
`estrutural-v2;janela=250-450`; o artefato (15.504 trechos, só e5) tem invariantes em
`tests/rag/ingestion/test_artifact_quality.py`, e o `fact_recall` foi a 0,75. E o ADR-045: `filhotes` é ramo (léxico,
`BRANCHES`, catálogo); a derivação publica `branches` (dois ramos ou mais, ou "cada ramo"/"os 5 ramos" → os cinco) em
vez de `branch`, e o `ScoutingRetriever` faz uma busca por ramo, intercaladas com `facet_rank`/`facet_order` nos
metadados, que o `MetadataReranker` respeita — `fact_recall` 0,81. O reranker que lê a pergunta foi medido e **não**
adotado (103 R14): dois cross-encoders em ONNX empatam ou ganham 0,01 por segundos e GB a cada pergunta, e tirar o
corte do gateway piora; com `AXON_RAG_PASSAGES=10` o v1 vai a 0,86. O que falta é recuperação dentro da faceta e o POR
geral (faixas etárias). O prompt (101 R36) trata cobertura parcial, o conceito perguntado e a resposta por ramo, e a
105 tem `scouting:absence_claim_rate` (não determinística) e `eval/assistants-openrouter.yaml` para a rodada manual com
modelo real: com o `glm-5.3-flash` e juiz `gpt-4.1-mini`, fidelidade 0,95 → 1,00 e a troca de conceito some (105 R17).
Os fatos de faixa etária aceitam a redação da Regra 013 (105 R18): `fact_recall` da linha de base 0,90. Depois do
teste do mantenedor no dev (17 perguntas; relatório "RAG do scouting por dentro"), o ADR-046: só o tipo de documento
**citado** filtra; o sugerido por tema vai em `suggested_types` e só desempata a ordem (o tema "especialidades" filtrava
por `programa_educativo`, que nenhum documento tem, e nenhum tema incluía `guia`); o prompt fala de "documentos
consultados", nunca de "trechos"; e "último ano"/"este ano" viram período. O conjunto de regressão tem 28 itens (8 das
perguntas do dev, grupos `lista` e `pessoa`). Com o modelo real, 10/20/30 trechos entregues dão `fact_recall` 0,90/0,98/0,99
(105 R20): a instalação passa a 20 candidatos, 20 trechos e `AXON_TOOL_MAX_RESPONSE_BYTES=65536`, e a regressão da CI
roda nessas quantidades. E o ADR-047, a **lista de documentos**: a derivação publica `catalog: {kind, terms}` quando a
pergunta pede uma enumeração ("quais são as políticas…"); o índice expõe o seam *Catálogo de documentos*
(`DocumentCatalog.catalog(filters)`, a vigência da busca, nos três adapters); a tool `scouting.list_documents` devolve
uma ficha por documento cujo título casa (`<doc_key>#acervo`, "ficha do acervo, N de M", até 15), que o
`MetadataReranker` põe antes dos trechos; o core não muda. Depois, o conjunto do **acervo** (`eval/acervo.yaml`, 105
R22): 43 perguntas escritas lendo 21 PDFs, com fatos conferidos no texto e metade de **controle** (só se mede), na CI
com 20 trechos; e a hierarquia dos títulos na ingestão (`estrutural-v3`, 102 R32: subtítulo recorrente sob o título
anterior, item numerado que recomeça não é título, a sobra da capa não corta a frase do artigo), reindexada (13.973
trechos). Linhas de base: acervo 0,882, regressão 1,0. A fusão k=60 subiu só o desenvolvimento e não entrou. E o ADR-048, a **árvore de unidades** (implementado: `estrutural-v4`, 14.706 trechos com 349 `list` e 311 sumários `outline`; itens de pauta e perguntas do FAQ; a rota de enumeração da 101/103; a entrega dos irmãos juntos e o parágrafo do prompt): o corpus segue a taxonomia do mantenedor (`corpus/taxonomia.yaml`, pastas `<categoria>/<subcategoria>/<nível>/`, a região como subpasta, OCR espelhado sob `ocr/`; reorganizado em 2026-10-27, com `corpus.yaml`, `fontes.yaml` e o `source_file` do artefato atualizados), e `corpus/estrutura.yaml` dá a forma de cada documento — o tipo semântico da pasta escolhe o perfil (`artigos`, `ata`, `regras`, `especialidades`, `progressao`…), com exceções para os guias, e as fontes da árvore são marcadores, sumário, bookmarks e rodapé corrido (hoje descartados), com `shape` e ramos por unidade; a enumeração ("quais são as especialidades") sai pela tool `list_units`, e não pela busca, onde a lista perde da prosa — só tipos com nome próprio, em até 3 documentos; senão, 2 trechos `list` e 1 sumário, e nada numa pergunta por ramo (102 R33–R34, 101 R39, 103 R17, 105 R23). Acervo 0,882 → 0,910. Depois, o ADR-049 (**a taxonomia é a única
tipologia**): o `type` saiu do `corpus.yaml` (entrada com ele é recusada) e o tipo é o `tipo` da pasta na taxonomia, como
id (`taxonomy_id`: "P.O.R." → `por`, "Ata" → `ata`); o seam do índice tem `document_type: str`, `bodies` (categoria e
subcategoria) e `scope` (nível, senão jurisdição), com os filtros `bodies`/`scopes` nos três adapters; a taxonomia é
obrigatória na ingestão; a derivação cita 13 tipos, 11 órgãos e 5 abrangências, e órgão e abrangência só filtram com tipo
citado ou pedido de lista (senão `suggested_bodies`, desempate); a lista de documentos escolhe pelo tipo e pela
classificação. E o ADR-050 (**leitura fiel**, `estrutural-v5`): colunas de texto lidas uma a uma (`leitura-v2`; o erro do
Prêmio Walter Dohme × Aldo Chioratto no relatório 2023), títulos pela tipografia (tamanho efetivo pela matriz, família,
negrito; `tipografia-v1`; o destaque no meio do parágrafo não é título), seções pequenas juntas à mãe ou à irmã sem
engolir unidade com nome, teto de 512 tokens do e5 em todo trecho (`domain/ceiling.py`, `E5TokenCounter`; partes "Art. N
(parte i de n)" com o caput e as páginas de cada parte), transcrição de digitalizado em `corpus/ocr/<caminho>.txt`
(`TranscriptionParser`; `scripts/ocr.py` com o Tesseract local e o prompt de revisão pelo Codex em
`scripts/ocr-codex-prompt.md`; nada de API paga), filtro de ruído de OCR pelo vocabulário dos nascidos digitais, e as
unidades `under` (13 cargos, competências com `trim`), `sources` por exceção e reuniões sem ordinal. Entraram 46
documentos (39 atas da Assembleia Regional de SP de 1994 a 2026, 6 do Fórum Regional Pioneiro, pasta nova
`programa-educativo/comissao-regional-pioneira/regional`, e o Manual de Reconhecimentos e Condecorações): 639
documentos, 15.607 trechos, nenhum truncado. `fact_recall`: regressão 0,991 → 0,977, acervo 0,910 → 0,892 (a Regra 178
e o marco simbólico acertavam por trechos que o e5 truncava; 105 R24), linhas de base regravadas. A ingestão pode
codificar na GPU: `scripts/gpu-venv.sh` monta `.cache/gpu-venv` com o `onnxruntime-gpu`, e
`AXON_SCOUTING_EMBEDDING_DEVICE=cuda` faz a reindexação em ~3 min (RTX 5060: 251 trechos/s contra ~10 na CPU; 102 R40).
Pendente: a revisão das 91 transcrições pelo Codex e a troca das 57 cópias OCR em PDF pelos `.txt`.
**Revisão "Diretoria Regional" (2026-11-09)** — `docs/revisao-rag-scouting-2026-11-diretoria-regional.md`:
- **O caso.** A pergunta de 08/11 (um vice regional pode ser presidente?) não achou o Estatuto Art. 27 §3º.
  - A causa principal é o vocabulário (448º no denso, 1.273º no BM25).
  - Agrava-se porque as atas, 36% dos trechos, abafam as normas.
- **ADR-061, `scouting` 0.9.0, não publicado.**
  - O órgão só filtra quando é o **emissor** do tipo citado ou da lista. O órgão-assunto vai em `suggested_bodies`, e
    o nome dele não vira abrangência.
  - A busca filtrada vazia é refeita sem `bodies`/`scopes` (marca `relaxed`).
  - A pergunta de seguimento herda o assunto da última pergunta do usuário em `retrieval_filters.anchor`. A derivação
    recebe `previous=earlier_questions(view)`, e o retriever junta a busca com a âncora e a sem ela pela melhor posição.
  - O prompt junta os níveis das normas.
- **Avaliação.** O acervo tem 46 itens, a linha de base é 0,8768, e a pergunta de 08/11 é controle.
- **ADR-062, `scouting` 0.10.0: a busca global pelas atas.**
  - **Extração offline** (`axon-scouting/scripts/fichas.py extract`, `gpt-4.1-mini` pelo OpenRouter, com a chave
    `AXON_OPENROUTER_API_KEY` só no ambiente).
    - Uma ficha estruturada por ata: reunião, deliberações nas palavras da ata, eleições e números, cada item com a
      página. Vai para `corpus/resumos/atas/`.
    - Cada item é conferido por código contra a página (`rag/ingestion/domain/minutes.py`).
  - **Montagem sem modelo** (`build`). A ficha e a linha do tempo por órgão e ano vão para
    `src/axon_scouting/data/index/summaries.jsonl`, sem vetores e fora do manifesto, servidos pelo seam
    `MeetingSummaries`.
  - **Na pergunta.**
    - A derivação publica `synthesis` (anos, abrangência, órgãos), por marcador de síntese ou por palavra de reunião
      com ano.
    - A tool `scouting.search_summaries` entrega até 10 resumos à frente dos trechos (`summary_rank`).
  - **Avaliação.** `eval/sintese.yaml` (13 perguntas, escritas antes) foi de 0,4551 a 0,8462 com as 256 atas
    (5.298 de 5.677 itens conferidos, ~US$ 1,30); os outros conjuntos não mudaram.
  - **Instalação.** A cópia do índice na instalação precisa levar o `summaries.jsonl`.
- **ADR-063, `scouting` 0.11.0: o grafo das normas por órgão.**
  - **Catálogo.** `corpus/organizacao.yaml` traz os tipos de órgão e instituição.
  - **Ligação.** `DISCIPLINA` sai pelo título da seção das normas vigentes (o nome mais longo), ou pelo regulamento
    inteiro cujo título nomeia um órgão. `scripts/grafo.py build` grava `data/index/graph.jsonl` (seam `NormGraph`).
  - **Derivação.** Publica `organs` (termos injetados pelo pack). Fica vazio na síntese, na lista, na enumeração e com
    período.
  - **Busca.** O `ScoutingRetriever` traz à frente (`graph_rank`) até 3 trechos por documento, da norma de cima para a
    de baixo, sem o filtro de tipo.
  - **Resultado.** A pergunta de 08/11 põe o Estatuto Art. 27 em 1º, e o acervo foi de 0,8768 a 0,9203.
- **Próximos passos.** O desenho do grafo aprovado (camadas organização, normas e ponte, mais a busca global) está em
  `axon-scouting/corpus/Organização Escoteira.revisado.json`. O rascunho da camada de organização, com fonte por
  relação, está em `corpus/organizacao.yaml`, ainda não lido por código. A Fase 2 (grafo, parágrafo e inciso) e a
  Fase G (fichas de ata e linha do tempo) estão no relatório.

**A Fase 8 do roadmap está completa, sem o G7 opcional** (grafo de domínio e consultas do scouting,
[plano](docs/plano-sdd-grafo-de-dominio-scouting-2026-11.md)). O ADR-064 está aceito:
- a 106 passa a ser o módulo do grafo de domínio (`rag/graph/`, seam *Grafo de domínio*);
- a aresta `SOBRE` tem um modo, que vem do papel do tipo de documento;
- há sete consultas com nome, e o plano viaja em `retrieval_filters`;
- core e contratos não mudam.

A medida veio primeiro (105 US7, R26). O `eval/programa-adultos.yaml` tem 33 itens, metade de controle, em doze formas
de pergunta. A linha de base é a do 0.11.1 (0,8409), e o CI o roda ao lado dos outros três conjuntos. O
`scripts/eval_diff.py` mostra o `fact_recall` antes e depois, por item e por grupo, e todo incremento da 106 o mostra
nos quatro conjuntos.
A 106 está especificada e planejada (spec reescrita, clarify, `design.md`, plano, contratos e 69 tarefas G1–G6). O
clarify decidiu que a 103 escolhe os trechos e que os tetos são 3×3 por consulta, com 8 de 20 vagas no total a partir
do G2. O catálogo curado fica no `organizacao.yaml` mais o `dominio.yaml`, a ementa sai por regra e o modelo entra só
no resto, e o plano e o papel são da 106. Os encaixes são 101 FR-037, 102 FR-037 e 103 FR-022. A 101 passa a importar
`rag.graph.api`, com o import-linter ajustado (106 R14).
O G1 está implementado (`scouting` 0.12.0, 106 R18). O `NormGraph` saiu do *Índice do scouting* para `rag/graph/`,
com o `DomainGraphService` sobre o `ArtifactGraphStore` e o `graph.jsonl` v2, que tem as entidades, as versões com
papel, as seções com `SOBRE` e a governança, cada uma com fonte e origem. A derivação publica `entities` e `plan`, e o
retriever executa o plano. O `scripts/grafo.py` tem `build`, `query`, `plan` e `export --arrows`. Os quatro conjuntos
e a semente ficaram idênticos ao 0.11.1, e a identidade dos trechos foi provada antes de mudar o comportamento (o teste saiu no G2).
O G2 está implementado (`scouting` 0.13.0, 106 R19):
- `corpus/dominio.yaml` tem ramos, seções, áreas e conceitos, e o `organizacao.yaml` ganhou os cargos de programa e
  adultos;
- o `SOBRE` sai pelo título (o das regras do POR vem do texto) e pelo manual do ramo;
- "adultos" é o termo genérico de escotista e dirigente (`E_UM`), e o salto pela área usa o `REGE` e o `DE_AREA`;
- a derivação escreve o plano pela forma da pergunta: `para_cada` em "cada ramo", `todas` em combinações, e nenhum plano
  com uma entidade sozinha;
- a 103 corta em 3 documentos pela relevância e escolhe os trechos pela posição numa busca híbrida funda.

Resultado: acervo 0,9549, regressão 0,9696 (−0,007) e programa-adultos 0,8485, com as linhas de base regravadas. O
SC-004 (metade dos 10 itens-alvo em 1) não foi cumprido: foram 3 de 10.

O G3 está implementado (`scouting` 0.14.0, 106 R20):
- o `organizacao.yaml` tem `instituicoes` (OMME, Interamericana, UEB, Região SP, GE Inah) e `orgaos` (15, nacionais e
  de SP), cada um com o tipo, a instituição de cima e a fonte num trecho;
- o grafo tem `INSTANCIA_DE`, `PARTE_DE` (também entre os tipos), `APLICA_SE_A` em todo documento e `EMITIDO_POR`
  (pela pasta, com a fonte `pasta:<caminho>`), e o documento cujo título nomeia a instituição trata dela por inteiro;
- `aplicavel_a` sobe até 5 níveis, e o `sobre` de uma instituição real traz o tipo e as partes dele;
- a derivação escreve `sobre ∩ aplicavel_a` quando a pergunta cita a Região SP ou o GE.

Resultado: o `inah-balanco-rejeitado` foi a 1 (SC-005), e o programa-adultos a 0,8636. Os outros conjuntos e a semente
não mudaram.

O G4 está implementado (`scouting` 0.15.0, 106 R21):
- as fichas das atas viram 4.423 eventos no grafo, com a página, os trechos da ata nela e nas vizinhas, `GERA` e `DE`
  (pelo tema e pelo órgão que emite a ata; pessoa nunca é entidade);
- a `linha_do_tempo` dá os eventos de uma entidade por data, e o `dominio.yaml` ganhou `documentos` (Regulamento
  Regional SP, Estatuto da UEB) como alvo;
- a derivação escreve `linha_do_tempo` na síntese com entidade (só eleições quando a pergunta fala delas; duas
  entidades, a interseção);
- a `search_summaries` é uma fachada dela, com o mesmo nome e a mesma saída, e no retriever a linha do tempo fica numa
  faixa só ("as últimas" pela data; as cópias de uma reunião valem uma).

Resultado: síntese 0,8462 → 0,9487 (SC-006) e programa-adultos 0,8636 → 0,8939. Acervo, regressão e semente não
mudaram.

O G5 está implementado (`scouting` 0.16.0, 106 R22):
- as resoluções têm a ementa lida por regra (271 de 273), que dá o `SOBRE` de 61, e um `doc:` reconhecível pelo
  número ("Resolução CAN 15/2025");
- `ALTERA` de regra do POR pelo título que a resolução reproduz (a numeração mudou: a 178 de 2021 é a 183 de hoje), e
  pelo número só depois do POR vigente; `ALTERA`/`REVOGA` entre resoluções pelo número (a passiva inverte); `CITA`;
  `SUBSTITUI` pela linhagem (zero hoje). São 27, 38 e 20, cada uma com o trecho como fonte;
- `ligados` completo e `documentos` (antes do G6, com os filtros do plano); a derivação escreve "o que mudou" →
  `ligados` e "o que o órgão publicou sobre X" → `sobre ∩ documentos(emissor)`;
- o assunto das resoluções que a regra não resolve não usou o OpenRouter (decisão do mantenedor): as propostas da
  sessão estão em `corpus/resumos/resolucoes/assuntos.yaml` e o build as confere (9, todas aprovadas).

Resultado: programa-adultos 0,8939 → 0,9091 (`dr-sp-cursos-distritais` 0,5 → 1). Acervo, regressão, síntese e semente
não mudaram.

O G6 está implementado (`scouting` 0.17.0, 106 R23): as 993 unidades dos tipos com nome (ADR-048) estão no grafo, com a
posição na árvore; `itens` as lista (ou, com `de`, os órgãos de uma instituição), e `documentos` ordena do mais recente.
`list_documents` e `list_units` são fachadas: o grafo diz quem pode entrar, e o catálogo e a árvore da 102 continuam
dando os filtros e o texto das fichas; sem grafo ao lado do índice, as listas são as de hoje. A saída das duas tools é
idêntica à gravada antes (`tests/rag/retrieval/data/list_facades_reference.json`), e nenhum conjunto mudou.

Para a instalação: a `axon-cfblabs` troca o índice inteiro do pacote pela cópia em `packages/scouting-index/`, e o
`graph.jsonl` de lá ainda é o v1 do ADR-063. O código novo recusa esse grafo (`GraphUnavailable`) e não responde sem
ele, então subir o `PACKS` para 0.12.0 ou mais exige copiar junto o `graph.jsonl` do pack (106 T067). O
`axon-deploy/template` usa o índice do pacote e não precisa de nada.

O ambiente de dev local (`axon-scouting/.cache/dev/
dev.sh`, fora do git: Postgres e Open WebUI em contêiner, `axon serve` do venv do pack, trace em `.cache/dev/trace/`)
serve para testar antes de publicar. A chave do
OpenRouter da instalação está em `~/Documents/cfblabs-management/stacks/axon/env` (materializada do cofre); use-a só no
ambiente do processo, nunca em arquivo.

**A Fase 7 do roadmap está completa.** Da 008 (US6, US8), a API pronta para o Open WebUI: admissão
(`domain/admission.py`, puro; `ExecutionSlots` no `service.py`, vagas e fila FIFO em memória, por processo) entre a
resolução do grant e o motor — vaga livre executa, vagas cheias com fila livre esperam (em streaming, o aviso de fila sai
na hora como raciocínio), fila cheia é 503 `overloaded` com `Retry-After` antes de qualquer chamada de modelo, espera
esgotada é 503 sem streaming e chunk final de erro (`QueueTimeout`) em streaming; a conversa nova só nasce depois da
admissão. Configuração na 011: `AXON_MAX_EXECUTIONS` (2), `AXON_QUEUE_SIZE` (8; 0 = sem fila) e
`AXON_QUEUE_WAIT_MS` (60 000), provisórios até a medição no hardware alvo. O progresso sai também em
`delta.reasoning_content` — uma linha em português por etapa (`domain/progress_text.py`, indexada pelos estágios que a
005 publica, inclusive `retrieve`/`rerank`/`gate` do `rag_first`; estágio novo cai em "Etapa …") — só até o primeiro
texto. O cabeçalho `x-axon-store: false` torna efêmero o pedido sem id de conversa (nada gravado, sem id); com id, 400
`store_conflict`. A autenticação não mudou: o Open WebUI repassa o access token de cada usuário (`system_oauth`) e a 003
o verifica. A compatibilidade com o Open WebUI v0.12 é provada com o pedido dele como fixture
(`tests/http/open_webui_v0_12.py`). A passada de encaixe da 002 levou isso à instalação (`axon-deploy`, research R36–R40 da 002):
`CORE_REF=v0.4.1`, o pack `scouting` 0.3.0 (com ele, `axon eval run` na imagem) e o perfil `webui` do compose —
Keycloak 26.7.5 de desenvolvimento (`start-dev --import-realm`, dados no volume `keycloak-data` para o `sub` dos
usuários não mudar, realm `config/keycloak/agentic-realm.json`: cliente
`open-webui`, audiência `axon` e `groups` no access token, usuários `ana` e `bia` do grupo `equipe`; o navegador usa
`localhost:8180`, o emissor, e os contêineres `keycloak:8080`, por `KC_HOSTNAME_BACKCHANNEL_DYNAMIC`) e Open WebUI
v0.12.0 configurado só por ambiente (`OPENAI_API_CONFIGS` com `system_oauth` e o cabeçalho, `BYPASS_MODEL_ACCESS_CONTROL`,
tarefas auxiliares desligadas, `DEFAULT_USER_ROLE=user` e chamada de função legada (`DEFAULT_MODEL_PARAMS`) sem as
ferramentas embutidas (`DEFAULT_MODEL_METADATA`) — no v0.12 a nativa é o padrão, e as embutidas iriam em `tools`,
recusado pela plataforma; o cadastro de modelo feito pela tela vence o metadado, mas não os parâmetros; e a sessão de 8 h,
menor que a de 10 h do realm — se a do provedor cai antes, o Open WebUI fica sem token e mostra "Model '' was not
found"); o core lê `AXON_OIDC_*` do `.env` (subject por
`preferred_username`), e o Assistant `interno` (só `group:equipe`) prova a lista por usuário. `scripts/check-webui.py`
(só biblioteca padrão, manual) entra pelo formulário do Keycloak como `ana` e `bia`, compara as listas, manda uma
mensagem montada como a tela de chat do v0.12 (conversa salva, `session_id`) e confere um `POST /v1/chat/completions`
com 200 no log do core. A prova
achou um defeito na 003: o JWKS do Keycloak traz uma chave de cifragem (`use: enc`, `RSA-OAEP`) que derrubava a
atualização inteira e recusava todo token; o `JwksOidcVerifier` agora guarda só chaves de assinatura e ignora, uma a
uma, as que não carregam (003 research R24). O core está na tag `v0.4.1` (contratos `0.1.2`, `axon-generic` 0.1.0).
Depois da Fase 7, a **timeline de status** no Open WebUI (ADR-028; 005 FR-012a, R49; 008 FR-005a, R42): o motor fecha
cada etapa com `StepFinished(stage, outcome)` — desfechos tipados em `graph/api.py` (`ToolCallsOutcome` com
`ToolCallSummary` e `SourceRef`, `RerankOutcome`, `GateOutcome`, `ControllerOutcome`, `GenerationOutcome`,
`CatalogOutcome`), montados por `graph/domain/steps.py`, com argumentos de tool e fontes, sem texto de trecho, de
resultado ou de erro de tool; o motor não mede tempo. Com o cabeçalho `x-axon-progress: status` (padrão `reasoning`;
outro valor → 400), a 008 manda cada início, desfecho, aviso e a conclusão como evento `status` do Open WebUI (chave
`event` do chunk, `delta: {}`), também depois do primeiro texto e sem `reasoning_content`; as linhas pt-BR e os tempos
(pelo `Clock`) saem de `http/domain/timeline.py`. A conexão da instalação manda o cabeçalho, e o `check-webui.py` lê o
`statusHistory` gravado. Core `0.5.0` (tag `v0.5.0`, com o aval do mantenedor).

**A Fase 9 do roadmap está em andamento** (console de administração e identidade própria, ADR-029 a ADR-034). O
provedor de identidade (`axon_ai/identity/`, spec 012, US1–US7) existe como módulo: a plataforma é o próprio emissor OIDC
(ADR-030) — descoberta com backchannel dinâmico, autorização só por código (PKCE S256 obrigatório para cliente público),
troca de código e renovação (rotação com detecção de reuso para cliente público; o confidencial não rotaciona),
`userinfo`, JWKS, revogação e logout —, com as páginas próprias (login por usuário ou e-mail, troca obrigatória da senha
temporária, "Minha conta"; HTML sem script, escape por padrão, CSS do desenho aprovado no Penpot), contas e grupos com o
grupo de administração protegido, senha temporária gerada (só a operação que a define a devolve), argon2id
(`argon2-cffi`, confinado a `adapters/`), bloqueio de 5 falhas em 15 min por usuário e por origem, Google só para contas
cadastradas (vínculo pelo `sub` no primeiro sucesso), chaves RS256 com a privada selada por AES-GCM com subchave HKDF da
chave mestra (ADR-033) e rotação normal ou forçada. Seams em `identity/api.py`: `AccountAdmin` e `LoginSettings` (para a
008) e `PublicKeySet` (a 011 o injeta no verificador da 003); o protocolo é o adapter primário `router(service,
settings)` de `adapters/http.py`. Postgres no schema `identity` (ADR-015); clientes no `identity.yaml` do operador; CLI
`users …` e `identity keys rotate` em `adapters/cli.py` (a 011 registra). A suíte de protocolo usa o authlib como RP
(grupo de desenvolvimento; o authlib 1.9 fala `httpx2`). O encaixe — verificador e superfície `/admin/v1` na 003, rotas
na 008, etapa `identity` e configuração na 011, instalação sem Keycloak na 002 — vem nas passadas delas.
Já encaixados (incremento 9.1): a 003 tem três superfícies (`SCHEMES_OF_SURFACE`; `admin` aceita chave ou OIDC com a
audiência `axon-admin`; `SCHEME_OF_SURFACE` ficou depreciado), admin pelo grupo em qualquer esquema (ADR-031) e o
`JwksOidcVerifier(issuer, source)` com `HttpJwksSource` (provedor externo, com cache) ou `CallableJwksSource` (o
`jwks()` da 012, sem rede); a 011 liga a identidade com `AXON_IDENTITY_ENABLED` (+ `AXON_PUBLIC_URL`,
`AXON_IDENTITY_CLIENTS_FILE`, `AXON_MASTER_KEY`, `AXON_DISPLAY_NAME`, `AXON_LOGO_FILE`,
`AXON_TRUSTED_PROXIES`, `AXON_COOKIE_SECURE`) — etapa crítica `identity` depois de `adapters`, portas
`identity_*` nos três perfis (`bootstrap/identity.py`), router da 012 no app, item crítico `identity` na saúde, chaves
carregadas no início do ciclo de vida no `persistent` e `axon users create|list|disable|enable|password|groups` e
`axon identity keys rotate`. No `test` com identidade, o admin `TEST_ADMIN_USERNAME`/`TEST_ADMIN_PASSWORD` e os
clientes de exemplo vêm de `axon_ai.bootstrap.identity`, e o `TEST_OIDC_TOKEN` deixa de valer (sem identidade, segue
valendo). Com a identidade ligada, o subject é o `preferred_username` (o nome de usuário, como na Fase 7) e a CLI tem
também `axon groups create|list`. A instalação (`axon-deploy`, 002 US7 parcial) já usa isso, com
`CORE_REF=v0.6.0-rc2`: o `axon-ai` roda sempre no `persistent` com o Postgres do compose (`POSTGRES_PASSWORD`,
`AXON_MASTER_KEY`), o Keycloak saiu e o Open WebUI entra pelo login da plataforma (`config/identity.yaml`, cliente
`open-webui` com PKCE S256, contas da Fase 7 religadas pelo e-mail); `scripts/dev-users.sh` cria `equipe`, `ana` e
`bia`, e o `check-webui.py` entra pelo formulário da plataforma.
Incremento 9.2 (a API de administração, sem tela): a 003 tem as **sobreposições** de Assistants de sistema (US10,
ADR-032) — `overrides: [models, mcp]` no YAML libera a seção; a sobreposição guarda a impressão digital da seção do YAML
e fica inativa, com o motivo, se a seção mudar no deploy ou sair de `overrides`; a efetiva vale na resolução seguinte
(cache de 5 s), com histórico e versão por seção, pelo seam `SystemAssistantAdmin`; Postgres na migração
`003_system_overrides.sql`. A 009 tem o **uso e custo** (US5: `UsageDestination` com buffer e lote, relatório por dia
local, modelo ou Assistant, preços com vigência, custo calculado na consulta, origem `production`/`evaluation`), o
**Langfuse** (US6: OpenTelemetry por OTLP/HTTP, confinado a `adapters/langfuse.py`; o exportador observado leva a
falha à saúde) e a **captura opcional** de prompt e resposta (US7: o evento `model_exchange`, que a 006 emite e que só
chega a destinos com `accepts_content`, nunca ao JSONL nem à memória), com ajustes em precedência instalação > console
> padrão e o segredo selado pela chave mestra (ADR-033, ADR-034); schema `observability`. A 008 tem a superfície
**`/admin/v1`** (US9, ADR-031; `http/adapters/admin.py`, formatos puros em `http/domain/admin_*.py`): `me` com a marca
da instalação, Assistants de sistema e sobreposições, "testar modelo" pela 006, MCP globais, uso e preços, Langfuse e
captura, contas, grupos e login da 012, chaves e saúde; token da console (audiência `axon-admin`) ou chave; quem não
administra recebe em toda rota o 404 de rota inexistente; `no-store` e `X-Request-Id` em toda resposta (middleware do
prefixo); versão no corpo e 409/422 com `param`. A 011 liga tudo (`bootstrap/observability.py`): portas
`system_overrides`, `usage_store`, `price_store`, `destination_settings` e `langfuse_transport` (simulado no `test`),
`AXON_LANGFUSE_*` (tudo ou nada) e `AXON_USAGE_TIMEZONE`/`AXON_USAGE_RETENTION_DAYS`, tarefas `usage.flush`
(2 s) e `usage.purge`, ajustes lidos quando o pool abre, itens `trace:usage`/`trace:langfuse` e os modelos efetivos na
saúde; `TEST_ADMIN_USERNAME`/`TEST_ADMIN_PASSWORD` também em `axon_ai.bootstrap.profiles`. A prova sem rede é
`tests/bootstrap/integration/test_platform_identity_admin.py`.
Incremento 9.3: a **console de administração** (spec 013, US1–US7) em `axon-ai/console/` — SPA React 19 + TypeScript
(Vite 8, React Router 8, TanStack Query, `zod`, Radix, gráficos em SVG próprio com `d3-scale`, CSS Modules sobre os
tokens do desenho aprovado no Penpot, Mona Sans e JetBrains Mono servidas pela própria console). Entra pela 012 como
cliente público `console` (PKCE, `nonce`, tokens só em memória; renovação pelo token de renovação) e fala só com
`/admin/v1`; telas de uso e custo (página inicial), preços, Assistants (Modelos — a sobreposição de `models` é a seção
inteira —, MCP e Histórico), servidores MCP, observabilidade e acesso (usuários, grupos e login), temas claro e escuro.
Fronteira por ESLint: `fetch` só em `src/api/` e `oidc-client-ts` só em `src/auth/`. Rode a partir de `axon-ai/console/`
com `source ~/.nvm/nvm.sh && nvm use` (Node 24): `npm ci && npm run typecheck && npm run lint && npm test` (Vitest + MSW)
e `npx playwright install chromium && npm run e2e` (Playwright + axe; o `webServer` sobe a plataforma em memória com
`uv run python console/e2e/serve_platform.py` na porta 8765 e o `vite preview` na 4173). O nginx da instalação está em
`deploy/nginx.conf.template` (teste de fumaça: `e2e/serve_nginx.sh` e `CONSOLE_NGINX_URL=http://127.0.0.1:8080 npx
playwright test e2e/serving.spec.ts`); a CI é `.github/workflows/console.yml`. O e2e achou dois defeitos da 012,
corrigidos: `Referrer-Policy: same-origin` (com `no-referrer`, o Chromium mandava `Origin: null` no formulário de login;
R18) e a Mona Sans servida pelas páginas (R19). A instalação com a console (002 US7) é o incremento 9.4.
Custo informado e providers prontos (ADR-035, core `0.6.0rc5`, contratos `0.1.3`): o OpenRouter informa o custo de cada
chamada em `usage.cost` (`ChatUsage.cost`), o adapter o lê e o pede (`usage.include`), e o `ModelCall` o leva em
`cost_usd`; no relatório da 009 o informado vence a tabela, que só cobre os tokens das chamadas sem custo informado
(coluna `reported_cost_usd`, migração `004`). O Model Router lista os providers com a prontidão de cada um
(`providers()`; o remoto pela chave, o local se responde), exposto em `GET /admin/v1/providers`, e a console escolhe o
provedor numa lista — no modelo por papel e no novo preço — com o modelo digitado sem o prefixo.
Provider que informa o custo não tem preço de tabela (ADR-036, core `0.6.0rc6`): `ModelProvider.reports_cost` (o
OpenRouter declara `True`) chega ao `ProviderStatus` e a `GET /admin/v1/providers`, e `POST /admin/v1/prices` recusa o
preço dele com 422. A console mostra o custo parcial (selo "Parcial") na tabela e no gráfico, "Não informado" sem custo
nenhum, e nunca "Cadastrar" para esse provider; a tabela de preços o tira do formulário. O `UsageDay` da 009 traz as
requisições distintas do dia (`requests`), e o gráfico da tela de uso alterna entre custo, requisições e tokens (total,
entrada, saída) — `metrica` e `tokens` na URL; por modelo, requisições numa barra só (`DailyChart`, `series.ts`).

Incremento 9.5, **identidade Axon** (ADR-037, ADR-038, ADR-039): a plataforma se chama Axon, em corte seco. Os
nomes antigos (`ai-core`, `ai_core`, `AI_CORE_*`, `ai-scouting`, `agentic-app`…) só aparecem no histórico — ADRs
aceitos, `docs/archive/`, os `research.md`/`plan.md`/`tasks.md` já executados — e se leem pela tabela do ADR-037. A
distribuição do core é `axon-ai` (import `axon_ai`, pasta `axon-ai/`, comando `axon`, prefixo `AXON_`); o boot recusa
qualquer `AI_CORE_*` e o pack, qualquer `AI_SCOUTING_*`, nomeando a variável nova. Contratos `axon-ai-contracts` 0.2.0
(tag `contracts-v0.2.0`), core `0.7.0rc1` (tag `v0.7.0-rc1`), `axon-generic` 0.2.0, `axon-scouting` 0.4.0; grupo de
entry point `axon.packs`; audiências `axon`/`axon-admin`; chave de API `axn_<id>_<segredo>`; cookie `axon_session`;
rótulos HKDF `axon-ai/identity/v1` e `axon-ai/observability/v1`; cabeçalhos `x-axon-store`/`x-axon-progress` (os antigos
recebem 400); extensão `x_axon`; `me.instance.custom` na 008. A marca (ADR-038): sem nome nem logotipo da instalação,
as páginas da 012 e a console mostram o lockup Axon; com eles, a marca da instalação e "com Axon"; o favicon é sempre o
símbolo; os tokens da marca têm contraste AA nos dois temas, com o hover do botão primário no escuro em `#1D4ED8`
(ADR-039). Os arquivos da marca estão em `brand-kit/` (`svg/`, tokens, `BRAND.md`). Os repositórios são `axon`,
`axon-scouting` e `axon-deploy`, e os submódulos ficam em `axon-scouting/` e `axon-deploy/`; a instalação usa o projeto
`axon` fixo no compose (serviço `axon`, Postgres `axon`, `/etc/axon`). Os segredos de CI `AGENTIC_APP_DEPLOY_KEY` e
`AI_SCOUTING_DEPLOY_KEY` mantêm o nome. O flow `agentic` não muda de nome.

Chaves de API e permissões pela console (ADR-040): a 003 rotaciona o segredo de uma chave
(`ApiKeyAdmin.rotate`/`rotate_as_operator`, `axon keys rotate`; mesmo `key_id`, o hash é trocado pela porta
`ApiKeyStore.rotate` só para chave ativa, e o segredo anterior morre na hora, sem janela), emite `svc:<nome>` só no
padrão dos nomes de Assistant e recusa o grupo de administração na emissão com ator (só a CLI o concede); `auth`
(`schemes` + `allow`, `AuthOverride`) é a terceira seção de `overrides`, com o mecanismo do ADR-032, e `*` num Assistant
que virou privado o deixa indisponível com `override.auth`; a 003 não confere se subjects e grupos de `allow` existem
(migrações `004_api_key_rotation` e `005_auth_overrides`). A 008 tem `POST /admin/v1/keys/{key_id}/rotate` (só na
administração; 409 `key_revoked`), `rotated_at` nas duas superfícies e `PUT /admin/v1/assistants/{name}/auth`, com
`auth` em `yaml`/`effective` da visão. A console tem a aba "Chaves de API" em Acesso (`/acesso/chaves`; a chave em claro
só num diálogo, nunca no cache — mutação com `gcTime: 0` — nem no registro, `no-console` no ESLint) e a aba
"Permissões" no Assistant (`/assistentes/:nome/permissoes`; sugestões de sistemas com chave ativa e grupos, `user:`
digitado, `*` só em público). Expiração, "último uso" e o subject no trace e no uso ficam para outro ADR. O core está
em `0.7.0rc3` (tag `v0.7.0-rc3`, com a correção de `axon health` da 011 R34), e a instalação o usa
(`CORE_REF=v0.7.0-rc3`), com `auth` em `overrides` no
`scouting`, no `geral` e no `interno`.

O pack prepara os próprios dados no build (ADR-041; passo 1 do deploy por camadas do ADR-042): os contratos `0.2.1`
têm o protocolo opcional `PreparesData` (`prepare(ctx) -> None`, síncrono e idempotente; `PackBase.prepare` não faz
nada, e o `AgentPack` não muda) e `PackContext.data_dir: Path | None` (`Path` só sob `TYPE_CHECKING`: o runtime dos
contratos não importa `pathlib`); o kit chama `prepare` duas vezes num diretório temporário (ou no `data_dir=` de
`acheck_pack`), e os hooks seguintes o recebem. A 002 entrega `data_dir = <raiz>/<nome>` na carga, sem criar nem
preparar (porta `PackDataDirs`, `adapters/data_dirs.py`), e `PackRuntime.prepare_data()` (o nome `prepare` já é do Pack
Hooks) leva cada pack habilitado só até a configuração validada — sem os hooks de catálogo, que podem precisar do que o
`prepare` baixa —, cria o diretório e chama o hook; `axon packs prepare` sai com 1 nomeando o pack que falhou e com 2
com `packs.yaml` malformado, e `axon serve` nunca o chama. A raiz é `AXON_PACKS_DATA_DIR` (011; sem ela, `data_dir` é
`None`). O core pede `axon-ai-contracts>=0.2.1,<0.3` e está em `0.7.0rc4` (tags `contracts-v0.2.1` e `v0.7.0-rc4`
pendentes do aval do mantenedor); o `axon-generic` não muda.

A instalação é por camadas (ADR-042, que substitui o ADR-022; 002 R66–R71): o `axon-deploy` deixou de ser a instalação
do mantenedor — o que as passagens acima dizem do `Dockerfile` de estágio único, do Qdrant e do `config/` dele é
histórico — e passou a ser a referência: `images/Dockerfile` (alvos `build`, `runtime`, `console`) gera
`axon-build`, `axon-runtime` e `axon-console`, publicadas pelo workflow manual `images.yml` em `ghcr.io/caioferreirab/`
com a tag do `axon` sem o `v` (imutável, sem `latest`), com `AXON_PACKS_DATA_DIR=/opt/axon-data` e só o `generic`; e
`template/` é o modelo que cada instalação copia para um repositório privado — `Dockerfile` sem nada de pack (`PACKS`
→ `axon packs prepare` → `axon packs check`, `config/` em `/etc/axon`), `compose.yml` só com imagens, sem porta nem
arquivo montado, na rede externa `AXON_PROXY_NETWORK` com os apelidos `axon-api`, `axon-console` e `axon-chat`,
`compose.local.yml` para a máquina do operador e o workflow de release. A prova é `axon-deploy/scripts/check-build.sh`
(imagens base, o modelo sobre elas, o incompatível recusado), que só lê o `axon`.

O índice do scouting vem com o pack (ADR-043; 101 R32–R34, 102 R21–R25): a ingestão roda no desenvolvimento e grava o
artefato em `axon-scouting/src/axon_scouting/data/index/` (`manifest.json`, `chunks.jsonl`, `documents.jsonl` e
`vectors/<modelo>-<impressão digital>.f32`, um conjunto por modelo; 413 trechos, 2,5 MB com o e5), commitado e
distribuído no pacote; o `ArtifactIndex` o carrega em memória sobre o `MemoryIndex` (as mesmas fórmulas — o eval dá os
números do Qdrant). Pack `0.5.0` (contratos 0.2.1 pela `v0.7.0-rc4`): `store: memory` (default) ou `qdrant`,
`index_dir`, `embedder: e5 | pplx | hashing` — o `pplx` é o `perplexity/pplx-embed-v1-0.6b` pelo OpenRouter, com a
chave `AXON_SCOUTING_EMBEDDING_API_KEY`, exigida só na codificação —, e o `prepare` baixa o e5 em `data_dir/e5-small`
só quando ele é o escolhido. CLI: `ingest`/`reindex --embedder e5|pplx --dir`, `status`, `original`, `load-qdrant` (o
artefato num Qdrant, sem PDF nem modelo) e `model fetch`. O workflow `eval` roda sem Qdrant e confere que o artefato
espelha o corpus; a comparação dos modelos é `eval/packs-pplx.yaml` + `axon eval compare`.

Imagens na conversa (ADR-044; verificação do Open WebUI v0.12 na clarificação de 2026-10-22 da 008): os contratos
`0.2.2` têm `Attachment(mime, data, alt)` — `id` calculado (`img-` + 12 hexadecimais do SHA-256), tipos fechados em
`ATTACHMENT_MIME_TYPES` (PNG, JPEG, WebP, GIF), `alt` limpo na construção —, `ToolResult.attachments` e
`Message.attachments`; o `ChatMessage` não mudou (alargá-lo seria breaking): a mensagem com partes `text`/`image_url`
é o `ModelMessage` da 006, e `vision` é por papel na `ModelPolicy`, declarado no Assistant como `{model, vision: true}`
(003, sobreponível pela console e na mesma forma na administração da 008), com a guarda no cliente instrumentado. A 007
preserva a imagem do MCP (teto `AXON_TOOL_MAX_ATTACHMENT_BYTES`; fora da lista ou acima dele, a marca de omissão com o
motivo; o transporte ganhou folga para quatro anexos), e a 004 a tira da cerca (`[imagem <id> mostrada ao usuário:
<alt>]` no texto, resumo sem bytes no `tool_call` e na auditoria, migração `002`). O motor publica `AttachmentEvent` e
`FinalEvent.attachments` e não manda a imagem ao modelo no turno em que ela nasce; a do usuário vai à geração; as da
resposta anterior só quando a pergunta é sobre elas — `view_image` no loop (`controller_decision` com `images`),
etapa `image_gate` no `chat` e no `rag_first` com `controller` (opcional no `chat`, resolvido só com a etapa), todas
sem `controller` —, com custo fixo de 1.000 tokens por imagem no teto (`graph/domain/images.py`). A 008 aceita partes
e valida só a pergunta (data URI, tipo, tamanho, quantidade, `vision_unsupported`), troca as imagens do histórico por
marcas (bytes só da última resposta), devolve as imagens das tools em markdown depois do texto (no streaming, depois
do último token) com `x_axon.attachments`, guarda-as em `http.attachments` (migração `002`, cascata da conversa) e as
serve em `GET /v1/conversations/{id}/attachments/{attachment_id}`; o corpo tem teto (`AXON_MAX_REQUEST_BYTES`, 413).
A 011 lê `AXON_TOOL_MAX_ATTACHMENT_BYTES`, `AXON_MAX_REQUEST_BYTES`, `AXON_MAX_INPUT_IMAGE_BYTES` e
`AXON_MAX_INPUT_IMAGES`; a prova sem rede é `tests/bootstrap/integration/test_platform_images.py`. Os packs veem os
anexos pela Turn View. O core está em `0.7.0rc7` (tag `v0.7.0-rc7`, com a nota de que a plataforma mostra as imagens das tools, 005 R52; contratos `0.2.2` na tag `contracts-v0.2.2`;
a `v0.7.0-rc5` foi a republicação multi-arch da rc4).

Referências com link no Open WebUI (ADR-051): os contratos `0.2.3` têm `Citation.url` (o endereço do original para o
usuário abrir, montado pelo pack; o core só o repassa, e só `http(s)`). A 008 lê o cabeçalho `x-axon-citations`
(`none` padrão | `sources`, outro valor → 400): em streaming, depois do último texto e antes do chunk final, cada
citação sai como evento `source` do Open WebUI na chave `event` (`http/domain/sources.py`, puro: id = `chunk_id`, nome =
`Documento — seção, p. N`, `url`, `document` com a proveniência, `metadata.page` = página − 1), e o `[n]` vira um chip
que abre o modal da fonte, com o nome ligado ao PDF, mais a lista colapsável "N Fontes". Nunca `embed_url`: o painel
lateral do Open WebUI é um iframe com `sandbox`, e o Chrome não mostra PDF nele (verificado no dev). No pack,
`IndexedChunk.source_url` vem do registro do documento (reescrito por `with_document` no reaproveitamento), vai aos
metadados do `Chunk` (`source_url`, também nas fichas de unidades), e o `citation_integrity` monta `url` =
`source_url#page=N`; o artefato foi regravado só com o link (mesmos 15.607 trechos e vetores; `fact_recall` igual). A
instalação (`axon-deploy/template`, `axon-cfblabs`) e o dev mandam `x-axon-citations: sources`, e o `check-webui.py` do
`axon-cfblabs` confere as fontes gravadas. O core está em `0.7.0rc8` (tag `v0.7.0-rc8`, contratos `0.2.3` na tag
`contracts-v0.2.3`), e o pack `scouting` em `0.8.0`, pela mesma tag.
Em 2026-11-06, o `scouting` 0.8.1 trouxe só dados: três documentos do GE Professora Inah de Mello (lei de
utilidade pública, estatuto e política; pastas novas `legislacao/utilidade-publica/local` e `…/politicas/local`, tipo
`Lei`), com 642 documentos e 15.685 trechos e `fact_recall` igual.
Em 2026-11-15, o `scouting` 0.17.1 trouxe só dados: o Regulamento do Fórum Regional Pioneiro de SP (aprovado em
16/02/2025; pasta nova `programa-educativo/comissao-regional-pioneira/regulamentos/regional`, tipo `Regulamento`), lido
pela transcrição em `corpus/ocr/` porque a camada de texto do Canva repete os rótulos de artigo; 643 documentos, 15.730
trechos, grafo refeito e `fact_recall` igual nos quatro conjuntos.
No 0.17.2, o ADR-065: a seção de uma política que nomeia um órgão também o disciplina (nunca instituição, nunca a
política inteira), e "equipe regional pioneira" é apelido da Comissão Regional Pioneira — a PNEJ §4 e §4.3 vêm antes
do regulamento regional; `fact_recall` igual.

Gráficos na conversa (ADR-052): os contratos `0.2.4` têm `Chart` (com `ChartSeries` e `ChartPoint`) e
`ToolResult.charts`. O esquema é fechado: tipos `line|area|bar|stacked_bar|scatter|pie|donut`, eixo
`temporal|quantitative|nominal`, até 8 séries e 500 pontos, `id` do conteúdo (`chart-` + 12 hex).
- **Caminho do gráfico.** O gráfico segue pelo canal lateral das imagens. A 004 o tira da cerca e deixa a marca
  `[gráfico <id> mostrado ao usuário: <título>]`, com o resumo no `tool_call`. A 005 emite `ChartEvent` e
  `FinalEvent.charts`, e o modelo nunca recebe os dados de volta (`CHARTS_INSTRUCTION` na geração).
- **API.** Só a 008 escreve HTML (`http/domain/charts.py`):
  - a tabela em `<details>` sempre no texto (é o histórico do modelo) e o `Chart` em `x_axon.charts`;
  - com `x-axon-charts: embeds`, em streaming, um evento `embeds` do Open WebUI com uma página por gráfico;
  - a página não tem script inline: a especificação vai em JSON escapado, e o ECharts 6.1.0 vendorizado, o locale
    pt-BR e o desenhista `axon-chart.js` vêm de `/static/echarts/6.1.0/…` e `/static/charts/<impressão>/…`, rotas
    públicas, imutáveis e com `integrity`;
  - o tema segue o `prefers-color-scheme` (sem `color-scheme`, que daria fundo opaco no Open WebUI), com as 8 cores de
    série do DESIGN.md.
- **Montagem e console.** A 011 lê `AXON_CHARTS_SCRIPT_BASE_URL` (senão `AXON_PUBLIC_URL`; sem os dois, só a tabela e
  o aviso no item informativo `charts` da saúde). O nginx da console repassa `/static/`.
- **A tool.** `generic.chart` (`axon-generic` 0.3.0, `contract_version` 0.2.4) recebe os dados, infere o eixo
  temporal de datas ISO e devolve erro legível ao controller.
- **Provas.** Ponta a ponta sem rede em `tests/bootstrap/integration/test_platform_charts.py`. Verificado no dev com o
  Open WebUI e o glm-5.3-flash. O teste achou um defeito da 012, corrigido: no `persistent`, a CSP das páginas ficava
  sem as origens dos clientes, e o Chrome bloqueava o login por senha (012 R27).
- **Limite do loop.** Em produção, o loop do `geral` acabava (3 iterações padrão) antes do gráfico, buscando dados
  num MCP paginado. A geração depois do loop passou a receber `NO_TOOLS_INSTRUCTION` e, no corte pelo limite,
  `LIMIT_INSTRUCTION` (005 R54); o `geral` do `axon-cfblabs` declara `max_iterations: 8`.
- **Passos em texto.** Mesmo com o aviso, numa conversa longa a geração escrevia a chamada de ferramenta como texto:
  ela passou a receber os passos do loop em texto (`Resultado da ferramenta …`), e só o passo sintético do
  `rag_first` segue no formato nativo (005 R55).
- **Waterfall.** Entrou nos contratos `0.2.5` (ADR-053), e aumentar `CHART_KINDS`/`ChartKind` passou a ser aditivo no
  diff de superfície. A API calcula o total e desenha com `candlestick`. A tool é a do `axon-generic` 0.3.1.
- **Gráfico pela geração.** Em produção, o controller paginava o Mango e o loop acabava antes do gráfico. Pelo
  ADR-054, a geração pode escrever um bloco ` ```axon-chart {json} ```` na resposta. O motor o tira do texto em
  streaming (`graph/domain/chart_blocks.py`), valida pelo `Chart` e o entrega como os gráficos de tool. O aviso com o
  formato só entra em execução com tools.
- **Versão.** O core estava em `0.7.0rc12` (contratos `0.2.5`) nesta passada; a do MCP delegado (ADR-055) levou a `0.7.0rc15`.

Impacto ambiental (incremento 9.6, ADR-056): cada chamada de modelo com tokens de saída é estimada pelo EcoLogits
0.11.3 no `flush` do destino de uso (porta `ImpactEstimator`; o adapter `observability/adapters/ecologits.py` é o único
import de `ecologits` e `rapidfuzz`) e gravada na própria linha de `observability.model_calls` (migração `005`: mínimo e
máximo de energia, GWP, ADPe, PE e água, e de GWP, ADPe e PE por fase; modelo da base, casamento `exact`/`approximate`/
`none`, zona e versão). A resolução do nome é pura (`domain/impact.py`): nome normalizado igual → exato; senão o mais
parecido com nota ≥ 75 **e** a mesma família → aproximado (o método do LiteLLM ligava o GLM ao Gemini); senão sem
estimativa. O seam **Impact Report** agrega por dia, semana ISO, mês, trimestre ou semestre, com período anterior,
cobertura, respostas estimadas e árvores (140 kg CO₂e por árvore da Mata Atlântica em 20 anos); a 008 o expõe em
`GET /admin/v1/impact` (números em texto decimal); a 011 monta o estimador real nos três perfis
(`AXON_IMPACT_ENABLED`, `AXON_IMPACT_ZONE`, `AXON_IMPACT_TREE_KG_CO2E`), o item informativo `impact` da saúde e
`axon usage impact-backfill`; a 013 tem a página Meio ambiente (`/meio-ambiente`) e a célula Emissões em Uso e custo,
pelo mockup aprovado no Penpot ("axon mockup"). O `DailyChart` aceita baldes (rótulos de grão em
`features/impact/grain.ts`). Valores reais são pequenos: o `gpt-4.1-mini` com 500 tokens dá 0,03–0,10 g CO₂e. O core está em `0.7.0rc16` (tag
`v0.7.0-rc16`, contratos `0.2.5`).

Usuários pela API e escopos de chave (incremento 9.7, ADR-057, ADR-058, ADR-059): toda chave de API tem escopos —
`inference`, `users`, `admin` (`Principal.scopes`; `None` no OIDC, que segue pelo grupo) —, e com chave administrar exige o
grupo **e** o escopo `admin`, que só a CLI concede (`axon keys create --scope`; migração `006` da 003: as chaves com o
grupo de administração viraram `{inference, admin}`, as demais `{inference}`). A 008 declara o escopo de cada rota de
`/private/v1` e `/admin/v1` (`http/domain/scopes.py`; `@scoped(...)` na privada e `route(..., scopes=)` na
administração, padrão `admin`; uma suíte falha em rota sem declaração): sem o escopo, 404 de rota inexistente. A chave
`users` gerencia contas e grupos sem o grupo de administração e lê tudo; escrever no grupo de administração ou numa conta
dele é 403 `actor_not_allowed` — a 008 passa `actor_can_admin` à 012, que aplica a regra. Uma conta pode ser **apagada**
(`DELETE /admin/v1/users/{u}`, `axon users delete`): a 012 a põe em apagamento (sem login, sem grupos, com um pseudônimo
`deleted:<16 hex>` guardado) e chama a porta `SubjectDataEraser`, que a 011 monta em `bootstrap/erasure.py` com cinco
apagadores, na ordem 003 → 007 → 008 → 004 → 009 — Assistants `~`, chaves e entradas de `allow` (003), servidores `~`
(007), conversas e imagens (008, o primeiro seam Python dela, `http/api.py`) — e troca pelo pseudônimo o que fica: autores
e histórico das sobreposições (003), o Principal da auditoria (004), os autores de preços e ajustes (009) e o
`updated_by` de outras contas (012). Um apagador que falha deixa a conta em apagamento (`deleting` na visão) e dá 503
`deletion_incomplete` com o relatório parcial; repetir retoma. As referências do `assistants.yaml` saem como aviso. Um
grupo de cada vez: `PUT`/`DELETE /admin/v1/users/{u}/groups/{g}` e `axon groups add|remove`. O perfil `test` exporta
`TEST_USERS_API_KEY` (só `users`). A prova é `tests/bootstrap/integration/test_platform_user_admin_scopes.py`: no
`persistent`, nenhuma linha dos seis schemas cita a conta apagada. A console escolhe os escopos ao criar a chave (sem
`admin`), apaga a conta confirmando pelo nome e mostra o relatório, e os grupos da ficha valem na hora. Fica fora o que já
saiu do processo (log, trace em arquivo, Langfuse). O core está em `0.7.0rc17` (tag `v0.7.0-rc17`, contratos
`0.2.5`, sem mudança).

A console no celular e instalável (incremento 9.8, ADR-060; 013 US13): abaixo de 640px, a casca troca a barra lateral
por cabeçalho de app (`AppBar`, título publicado pelo `PageHeader` em `PageChromeSetter`) e barra inferior (`BottomNav`:
`NAV_PRIMARY` e "Mais", a folha `MoreSheet` com `NAV_SECONDARY`, tema, sessão e "Instalar app"); as primitivas mudam,
não as telas — a `Table` vira lista de linhas (rótulo `data-label` tirado do cabeçalho, papéis ARIA explícitos;
`stack={false}` para não), o `Dialog` vira folha, abas e segmentados rolam de lado, alvos de 44px e campo de 16px. PWA:
`public/manifest.webmanifest` (`standalone`, `start_url` `/uso`), ícones de `scripts/pwa-icons.mjs`, `offline.html` sem
script, e o `sw.js` gerado pelo plugin `pwaServiceWorker` do `vite.config.ts` a partir de `src/pwa/sw.js` (precache do
build, navegação pela rede, nunca os prefixos do core). O nginx serve o manifest como `application/manifest+json`. Os
projetos `celular`, `celular-escuro` e `pwa` do Playwright cobrem isso; os outros bloqueiam o service worker. Desenho:
Penpot, página "Console — celular". O core está em `0.7.0rc18` (tag `v0.7.0-rc18`, contratos `0.2.5`, sem mudança).

Uso por usuário e por resposta (ADR-067, pedido pela integração com o Gris): o `ExecutionStarted` da 009 leva o
`subject` do grant (a 005 o emite), e o destino de uso o grava em `model_calls` e `executions` (migração `006` da
`observability`). `GET /admin/v1/usage` aceita `by=subject` e o filtro `subject=user:<id>`; as chamadas de antes ficam em
`key: null` ("não registrado"). Cada resposta de chat traz `x_axon.usage` (`input_tokens`, `output_tokens`, `calls`,
`cost` em texto decimal ou nulo, `currency`, `priced`) sem streaming, no último chunk e no 502 — ausente quando a
execução não chamou modelo ou a coleta falhou —, e o `usage` da OpenAI só sem streaming: o seam *Request Usage* da 009 (`UsageService.take`) retira as chamadas que o `UsageDestination` guardou
da execução e aplica a regra de custo do relatório. O apagamento de conta troca o subject das linhas de uso pelo
pseudônimo (`usage_rows`), também nas execuções abertas e no lote ainda não gravado (`UsageDestination.replace_subject`,
com `flush` serializado). A console tem "Por usuário" em Uso e custo. O core 0.7.0rc19 tem a tag `v0.7.0-rc19`.

Chaves delegadas (ADR-068, também pedido pela integração com o Gris, que tem login próprio): o quarto escopo `keys`, só
em chave `svc:<s>` (concedido pela console ou pela CLI), emite pela `/admin/v1/keys` chaves só de `inference` no
namespace `user:<s>/<id>` (`<id>` opaco, `[A-Za-z0-9][A-Za-z0-9._@+-]{0,127}`), com grupos contidos nos da própria chave
e nunca o de administração; lista, revoga e rotaciona só as desse namespace que cabem nesse teto (a de fora é 404, como a
inexistente; a posse vem do prefixo e do teto, sem coluna nova, e a rotação nunca entrega segredo acima do teto); e lê `GET /admin/v1/usage` só desse namespace. Na 003, a política pura é
`assistants/domain/delegation.py`, `delegated_prefix(principal)` está no `api.py`, o subject OIDC com `/` não autentica e
a migração `007` troca a restrição dos escopos; na 008, `KEYS = {keys, admin}` e `DELEGATED = {users, keys}` em
`http/domain/scopes.py`, e o handler de uso passa `subject_prefix` (nunca da query string); na 009,
`UsageQuery.subject_prefix` (comparação pelo começo, sem `LIKE`); na 011, `TEST_KEYS_API_KEY` (`svc:integra`, grupo
`integra`); na 013, "Emitir chaves delegadas" e o campo "Grupos repassáveis". O apagamento em cascata não alcança
subjects delegados: o sistema revoga a chave e manda `x-axon-store: false`. A prova é
`tests/bootstrap/integration/test_platform_delegated_keys.py`. O core está em `0.7.0rc20` (tag pendente do aval).

O `axon-generic` é o exemplo a copiar num pack novo: piso de Python dos contratos (`>=3.12`, não o 3.14 do core),
dependência pela faixa derivada da `contract_version` (`>=0.1,<0.2`, ADR-014) com `[tool.uv.sources] ... { workspace =
true }`, suíte de conformidade nos próprios testes e zero import do core (import-linter, nas duas direções). Ele é
dependência de desenvolvimento do workspace porque o teste de carga real por entry point roda na suíte do core
(`packages/core/tests/packs/integration/test_packs_generic_entry_point.py`). A etapa de distribuição da conformidade só
verifica a faixa numa instalação normal — no workspace tudo é editável —, então ela vale no ambiente limpo:

```bash
tmp=$(mktemp -d) && uv venv --python 3.12 "$tmp/venv"
uv pip install --python "$tmp/venv/bin/python" ./packages/contracts ./packages/generic pytest
(cd packages/generic && "$tmp/venv/bin/python" -m pytest -q tests) ; rm -rf "$tmp"
```

Verificação dos contratos (a partir de `axon-ai/`; roteiro completo no quickstart da 001):

```bash
uv sync
uv run pytest && uv run mypy && uv run ruff check packages && uv run lint-imports
uv run python packages/contracts/tools/check_clean_env.py      # SC-001: pack só com os contratos
```

O workspace exige Python 3.14 (por causa do core); o piso 3.12 dos contratos roda fora dele:
`uv run --no-project --python 3.12 --with ./packages/contracts --with pytest --with pytest-asyncio --with hypothesis
--with packaging pytest packages/contracts/tests`.

Conformidade contra o Postgres real (ADR-015; a CI do core tem o serviço): sem `AXON_TEST_POSTGRES_DSN`, esses casos
são pulados.

```bash
docker run -d --rm --name axon-ai-pg -e POSTGRES_PASSWORD=pg -p 55432:5432 postgres:17
AXON_TEST_POSTGRES_DSN=postgresql://postgres:pg@localhost:55432/postgres uv run pytest
```

Nesta máquina, rode o `uv` com `XDG_DATA_HOME=$HOME/.local/share` (o VSCode snap aponta o XDG para uma pasta que some).

## graphify

O repositório tem um grafo de conhecimento em `graphify-out/` (nós centrais, comunidades e relações entre arquivos),
versionado para todos. Os submódulos `axon-scouting/` e `axon-deploy/` ficam fora dele (`.graphifyignore`); cada um
tem o próprio repositório.

Preparação, uma vez por máquina e por clone:
- A CLI é pré-requisito — sem ela, os hooks de `.claude/settings.json` (`graphify hook-guard`) dão erro a cada
  leitura ou busca: `XDG_DATA_HOME=$HOME/.local/share uv tool install "graphifyy[gemini]"` (o pacote tem dois "y").
- `graphify hook install` em cada clone (refaz o grafo no commit e no checkout); depois de `git pull` ou merge,
  `graphify update .`.
- A extração completa (código local por tree-sitter; specs, ADRs e docs pelo Gemini) é `graphify extract . --backend
  gemini`, com `GEMINI_API_KEY` no ambiente (no `~/.profile`, nunca no repositório). O `/graphify .` dentro do Claude
  Code usa o modelo da sessão, não o Gemini.

Regras:
- Com `graphify-out/graph.json` presente, rode `graphify query "<pergunta>"` antes do primeiro grep, busca ou leitura
  de código-fonte numa pergunta sobre o código, e repita esta regra no prompt de todo subagente que explore código.
  Leia arquivos crus só nas linhas que o grafo ou uma leitura anterior já localizou. Use `graphify path "<A>" "<B>"`
  para relações e `graphify explain "<conceito>"` para conceitos pontuais — devolvem um subgrafo, em geral bem menor que
  o `GRAPH_REPORT.md` ou a saída de um grep.
- Se `graphify-out/wiki/index.md` existir, use-o para a navegação ampla, em vez de percorrer o código.
- Leia `graphify-out/GRAPH_REPORT.md` só numa revisão ampla da arquitetura ou quando query/path/explain não bastarem.
- Depois de mudar código, rode `graphify update .` para manter o grafo atual (só AST, sem custo de API).
- O `graphify-out/graph.json` versionado (~16 MB) é reescrito inteiro a cada build: diff grande dele num PR é esperado.
  Não o aponte como ruído nem sugira pular a reconstrução ou os hooks. Para o histórico não crescer a cada commit, ele
  só é commitado de tempos em tempos (no fechamento de uma fase ou incremento); no dia a dia, o grafo local fica atual
  pelo `graphify update .` e pelos hooks, sem entrar no commit. O `graphify hook install` também instala o merge driver
  do `graph.json` (união dos dois lados); sem ele, num conflito, aceite qualquer lado e rode `graphify update .`.
