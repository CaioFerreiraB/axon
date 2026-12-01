# Research — 009 Trace por requisição, Fase 1 (US1)

Insumos pré-aprovados: [design.md](design.md) (atualizado em 2026-09-17), [spec.md](spec.md) §Clarifications,
[ADR-007](../../docs/adr/ADR-007-citacao-mecanica.md),
[ADR-012](../../docs/adr/ADR-012-estilo-arquitetural-hexagonal.md),
[ADR-013](../../docs/adr/ADR-013-seams-transversais-trace-e-tempo.md), constituição (princípios V, VI, VII, XII, XIII).
Código já implementado: `ai-core-contracts` 0.1.0 (001), Pack Runtime (002), `ai-generic` (010).

## R1 — Forma do seam Trace Sink

**Decision**: `TraceSink` é um `Protocol` no `api.py` da 009 com um único método de emissão, que recebe um evento
tipado (dataclass congelada publicada no mesmo `api.py`). Nenhum tipo de biblioteca de observabilidade aparece no
seam. OpenTelemetry segue candidato como **adapter** do `TraceExporter`.

**Rationale (clarificação de 2026-09-17; ADR-013; princípio XIII)**: o ADR-013 listou a API do OpenTelemetry como
candidata para a porta, mas quem emite é 004, 005 e 006 — a biblioteca apareceria nos `api.py` desses módulos, e o
princípio XIII proíbe framework de infraestrutura em `api.py`, `domain/`, `ports.py` e `service.py`. O próprio ADR
autoriza outra forma desde que a semântica se mantenha, então não há divergência a registrar em ADR novo.

**Alternatives**: API do OpenTelemetry como porta (rejeitada acima); um método por tipo de dado
(`record_model_call`, `record_tool_call`, …), que exigiria mudar o seam — logo ADR — a cada módulo novo (004 e 007 na
Fase 3, RAG na Fase 5); spans hierárquicos com início/fim, que põem ciclo de vida de span em todo emissor e
transformam span vazado em bug silencioso.

## R2 — Eventos da Fase 1

**Decision**: cinco tipos, todos com `request_id`: `ExecutionStarted` (assistant, flow, packs, `reference_time`),
`ModelCall` (papel, provider, modelo, tokens de entrada e saída, duração, motivo de parada), `ValidationRun` (pack,
validator, resultado, issues, flags), `ExecutionError` (etapa, tipo, mensagem) e `ExecutionFinished` (duração,
resultado, motivo). Tool, iteração de controller e recuperação entram como tipos novos nas Fases 3 e 5.

**Rationale (clarificação; princípio XII)**: é o conjunto que os módulos da Fase 1 produzem (005 US1, 006 US1, hooks
de validator da 002) e é suficiente para o SC-001 no flow `chat`. `ExecutionFinished` carrega `ok: bool` e um `reason`
livre em vez de um enum de desfechos, para não fixar aqui o vocabulário de estados do motor — que é interno da 005
(princípio II).

**Alternatives**: modelar já os eventos de tool e de recuperação (a 009 teria de descrever dados de módulos que não
existem); nenhum evento concreto na Fase 1 (o SC-001 ficaria indemonstrável e cada módulo inventaria seu formato).

## R3 — Quem estampa o instante do evento

**Decision**: o `service.py` da 009 estampa o instante de recebimento, por uma porta `Clock` declarada em `ports.py`.
O emissor não passa horário; durações (`duration_ms`) vêm no evento, medidas por quem executou a operação. O
`reference_time` da execução (ADR-013) é dado do `ExecutionStarted`, distinto do instante do evento.

**Rationale (ADR-013, 011 FR-008)**: um relógio só para todo o processo, injetado pela composition root, mantém a
ordem dos eventos coerente e torna o trace determinístico em teste (relógio fixo). Deixar o horário a cargo do
emissor espalharia a porta de tempo por todos os módulos emissores sem ganho.

**Alternatives**: `datetime.now()` dentro do service (não-determinismo sem porta, proibido pelo princípio XIII);
horário no evento, preenchido pelo emissor (mais um campo obrigatório em cada evento e uma porta de tempo a mais por
módulo emissor).

## R4 — Escrita por evento, não por requisição

**Decision**: cada evento é entregue ao exporter no momento da emissão, um registro por evento.

**Rationale (clarificação; FR-011, FR-012)**: o trace de uma execução interrompida — queda, travamento, encerramento
forçado — é o que mais interessa, e ele só existe se cada evento já estiver gravado. Uma escrita bufferizada em disco
local custa microssegundos contra segundos de uma chamada de modelo, então "não atrasar perceptivelmente" continua
verdadeiro sem fila nem thread.

**Alternatives**: acumular por requisição e gravar um documento no fim (perde exatamente o trace das execuções que
falham); fila com escrita assíncrona (concorrência, ciclo de vida no boot/encerramento e um modo de falha novo, sem
medição que justifique — princípio XII).

## R5 — Duas portas: escrever e ler

**Decision**: `TraceExporter` (escrita, obrigatória) e `TraceReader` (leitura por identificador de requisição,
opcional). Quando o perfil não tem `TraceReader`, a consulta responde explicitamente que o backend configurado não
oferece consulta, em vez de devolver vazio.

**Rationale (princípio VII)**: um exporter para ferramenta externa (OpenTelemetry, por exemplo) escreve mas não lê —
a leitura é da ferramenta. Uma porta única obrigaria esse adapter a implementar uma leitura que não existe. Com duas
portas, o seam de consulta continua honesto e a falha é explícita.

**Alternatives**: uma porta com `export` e `read` (empurra leitura falsa para adapters que só escrevem); consulta
sempre lendo direto do arquivo, sem porta (amarra o seam de consulta ao formato de arquivo).

## R6 — Adapters da Fase 1

**Decision**: `memory.py` (`InMemoryTraceBackend`, escrita e leitura, para teste e perfil de teste) e `jsonl.py`
(`JsonlTraceBackend`: um arquivo JSONL por dia, `trace-YYYY-MM-DD.jsonl`, append com `flush` por linha, leitura por
varredura filtrando o identificador).

**Rationale (design.md, roadmap "Trace → arquivo na Fase 1")**: arquivo é o que o roadmap pede na Fase 1, JSONL
casa com a escrita por evento (R4) e um arquivo por dia torna a retenção uma operação de arquivo. O volume da Fase 1
(uma instalação, poucas requisições por minuto) não pede índice.

**Alternatives**: Postgres já (o roadmap só prevê armazenamento persistente de trace depois, e a porta permite);
arquivo único crescendo sem limite (retenção viraria reescrita de arquivo).

## R7 — Redação de credenciais

**Decision**: `domain/redaction.py` puro: substitui por `«redigido»` (a) o valor de chave cujo nome casa com a lista
de nomes sensíveis (`authorization`, `api_key`, `apikey`, `token`, `access_token`, `refresh_token`, `secret`,
`password`, `passwd`, `cookie`, `set-cookie`, `private_key`), em qualquer profundidade de mapeamento, e (b) os
padrões de credencial em texto livre: `Bearer <valor>`, `<nome sensível>=<valor>` ou `: <valor>` após nome sensível,
e credencial embutida em URL (`esquema://usuário:senha@host`). Texto acima de 2000 caracteres é truncado com marca.

**Rationale (FR-002, princípio VI)**: com eventos tipados não há campo onde um segredo caiba por descuido, mas
mensagem de erro é texto livre e é por onde um token vaza de verdade (exceção de cliente HTTP que ecoa o cabeçalho).
A regra é pura e testável sem backend, e o truncamento evita que um erro gigante domine o arquivo.

**Alternatives**: confiar em quem emite (transfere a garantia de um requisito duro para cada módulo futuro); permitir
mapas livres nos eventos e depender só da lista de nomes (um nome fora da lista passa direto).

## R8 — Sinalização de dados perdidos

**Decision**: o `service.py` captura qualquer exceção do exporter, não a propaga, registra um `logger.warning` com o
tipo do erro e incrementa um contador de eventos descartados, legível pelo seam de consulta
(`dropped_events()`), que a saúde agregada (011 US5) consome depois.

**Rationale (FR-011)**: "dados perdidos são sinalizados" não pode depender do backend que acabou de falhar; um
contador em memória mais log é o que sobrevive. Falha de trace nunca derruba execução (princípio VII aplicado ao
lado certo: o trace é observação, não o trabalho).

**Alternatives**: propagar a exceção (uma falha de disco derrubaria a conversa); registrar a perda no próprio trace
(impossível, é o destino que falhou); silenciar (perda invisível).

## R9 — Consulta devolve registros genéricos

**Decision**: a emissão é tipada; a **leitura** devolve `TraceRecord(at, type, request_id, attributes)` com
`attributes` em JSON, agregados em `Trace(request_id, records)` na ordem de emissão. Não há reconstrução dos
dataclasses de evento.

**Rationale (princípio XII)**: quem escreve precisa de tipo (erro de campo é erro de compilação); quem lê — a
superfície privada da 008 (Fase 2) e o operador — só renderiza ou inspeciona JSON. Reconstruir exigiria um registro
de tipos e versionamento de formato sem nenhum consumidor que precise disso.

**Alternatives**: desserializar de volta para os tipos de evento (registry de tipos, migração de formato a cada
evento novo); devolver o texto bruto do arquivo (vaza o formato do adapter para o seam).

## R10 — Serialização do registro

**Decision**: `domain/records.py` puro converte evento + instante em registro JSON: `at` (ISO 8601 com timezone),
`type` (nome do evento em `snake_case`), `request_id` e os demais campos do evento, já redigidos. `None` é omitido.

**Rationale**: um conversor puro mantém `service.py` livre de formatação e dá um ponto único de teste para o formato
que o arquivo e a consulta compartilham. `snake_case` derivado do nome da classe evita uma tabela de nomes a manter.

**Alternatives**: cada evento com seu método de serialização (espalha o formato por cinco classes e impede validar
o formato num só teste); `pickle` ou repr (ilegível e inseguro).

## R11 — Retenção

**Decision**: na Fase 1 não há expurgo automático; a rotação diária de arquivo (R6) é o que prepara a retenção.
Política por dias entra quando existir a configuração do operador que a expresse (011) e um caso de uso.

**Rationale (princípio XII, edge case da spec)**: "retenção limitada e configurável" descreve o estado final; nesta
fase não há operador configurando trace nem volume que exija expurgo, e o arquivo por dia permite apagar por data com
uma linha de shell.

**Alternatives**: expurgo por idade já no adapter (parâmetro que ninguém ajusta e um caminho de exclusão de arquivo
sem quem o peça).

## R12 — Fronteiras de import

**Decision**: contratos novos de import-linter para o módulo — `api.py` não importa `domain`/`ports`/`service`/
`adapters`; `domain` não importa `ports`/`service`/`adapters`; `service` não importa `adapters`; `api`, `domain`,
`ports` e `service` não importam bibliotecas de observabilidade (`opentelemetry`, `logfire`, `sentry_sdk`) — mais o
contrato geral de que `ai_core.observability` não importa outros módulos do core.

**Rationale (princípio XIII, R1)**: é a mesma forma usada no Pack Runtime (002 R13), e o contrato sobre
`opentelemetry` torna executável a decisão R1: se alguém puser a biblioteca no seam, o CI barra.

**Alternatives**: confiar na revisão (a 002 já estabeleceu que fronteira se verifica em CI).

## Fase 6 (US2, US3, US4: harness de avaliação) — 2026-10-13

> Insumos: [design.md](design.md) ("Harness de avaliação", "Julgamento por LLM", "Benchmark de modelos", "Portas e
> adapters"), ADR-007, ADR-012, ADR-013, ADR-017 e o [ADR-027](../../docs/adr/ADR-027-metricas-de-dominio-pelo-contrato-de-pack.md);
> as cinco clarificações de 2026-10-13. Conferido no código: o seam Execution Engine (005, `reference_time` no
> `ExecutionRequest`), a consulta de trace (`TraceQuery`), o `GrantResolver` da 003, o Pack Runtime (002), o Model Router
> (006) e o registro de subcomandos da 011.

### R13 — Escopo e toques fora da 009

**Decision**: o módulo `ai_core/eval/` (US2–US4). Toques declarados: **001** — `ai_core_contracts.eval` (`EvalItem`,
`EvalObservation`, `EvalChunk`, `EvalMetric`, `ProvidesEvalMetrics`) e o default em `PackBase`, contratos `0.1.2`
(ADR-027); **002** — coleta do hook `eval_metrics` na carga e o seam `PackEvalMetrics`; **005** — o evento `Retrieval`
emitido na validação (R15); **009/observabilidade** — o tipo `Retrieval` e `RetrievedChunk` (aditivos, ADR-017);
**011** — os subcomandos `ai-core eval run` e `ai-core eval compare` e a composição do harness. Ao fim, as tags
`contracts-v0.1.2` e `v0.3.0` (ADR-021).

**Rationale**: o harness é adapter primário sobre seams que já existem; o resto são as duas lacunas que a clarificação
nomeou (o que foi recuperado e as métricas de domínio).

**Alternatives**: um repositório ou distribuição à parte para o harness (o design o põe em `ai_core/eval/`; a imagem de
instalação já tem os packs, R25).

### R14 — O harness como adapter primário

**Decision**: `eval/service.py` (`EvalService`) executa cada item pelo seam **Execution Engine** (`run(grant,
ExecutionRequest(..., reference_time=item))`), consumindo os eventos, e depois lê o trace da requisição pela consulta
deste módulo. O grant vem do `GrantResolver` da 003, pelo nome do Assistant e um `Principal` da rodada (R21). Nada de
internals do motor, do Pack Runtime ou do índice.

**Rationale** (design.md; 008 FR-012; ADR-013): é o único caminho que fixa a data de referência, e ler o trace é o que
torna as métricas independentes do flow.

**Alternatives**: chamar a API HTTP (não fixa a data; 008 FR-012).

### R15 — O evento `Retrieval` (clarificação 1)

**Decision**: tipo novo e aditivo da 009 (ADR-017): `Retrieval(request_id, retrieved, reranked, delivered)`, cada lista
de `RetrievedChunk(chunk_id, score, document, version, status, section, page)` — a proveniência do contrato 001, **nunca
o texto**. A 005 o emite uma vez por execução, no passo de validação, a partir da Turn View que já monta
(`retrieved`, `reranked`, `generation_context`), e só quando alguma das três listas tem trecho. *Revisto na
implementação (clarificação de 2026-10-13, sexta pergunta)*: os trechos **entregues** levam também o `text` — o que o
modelo viu —, cortado em 2.000 caracteres e redigido pela serialização do trace, porque o juiz precisa dele para julgar
a fidelidade (R19); candidatos e reordenados seguem sem texto, e o `EvalChunk` do contrato 001 também (ADR-027): o
harness passa o texto ao juiz à parte. Vale para qualquer
flow: no `agentic`, os trechos das tools de recuperação do loop; no `rag_first`, os candidatos, a junção do rerank e os
entregues.

**Rationale**: o motor já projeta exatamente essas listas para os validators (US4 da 005); emitir a projeção é o menor
toque, e o harness lê o mesmo que os validators leram. Sem texto, o trace segue sem conteúdo do corpus.

**Alternatives**: no evento final do seam (muda o seam, ADR); no `ToolCall` da 004 (não veria o rerank nem o corte por
teto).

### R16 — Formato do conjunto dourado (FR-003; clarificação 2)

**Decision**: arquivo YAML (`version: 1`), versionado pelo pack:

| Campo | Regra |
|---|---|
| `name` | texto não vazio |
| `assistant` | default da rodada (o `--assistant` da CLI tem prioridade) |
| `k` | lista de inteiros ≥ 1 para recall@k; default `[5, 20]` |
| `tolerances` | métrica → tolerância absoluta ≥ 0; default 0,02 para as determinísticas |
| `items[].id` | único no arquivo, `^[a-z0-9][a-z0-9._-]*$` |
| `items[].question` | texto não vazio |
| `items[].reference_time` | ISO 8601 com fuso (obrigatório, ADR-013) |
| `items[].expected_documents` | lista de evidências: `document` (obrigatório), `section` e `chunk_id` opcionais |
| `items[].reference_answer` | texto (pode faltar: cobertura fica ausente para o item) |
| `items[].expected_citations` | lista de evidências, como acima |
| `items[].extra` | mapeamento JSON opaco, entregue às métricas de domínio |

Item com problema de formato vira **item inválido**, nomeado no relatório, e não roda; o arquivo inteiro só é recusado
quando não é YAML ou não tem `items`. Documento fora do corpus (Edge Case da spec): o core não conhece o corpus — a
conferência contra o catálogo é do pack (105, nos testes dele) —; o harness aponta, como **aviso** no item, cada
evidência esperada que não aparece entre os candidatos (`retrieved`) de nenhum item da rodada ("evidência não vista").
É sinal de evidência mal escrita ou fora do índice, sem invalidar o item. Casamento de evidência: `document` (e `section`, se dada) por igualdade
normalizada — caixa, espaços em sequência e acentos —; `chunk_id`, se dado, por igualdade exata e com prioridade.

**Rationale**: YAML como os outros arquivos do operador (`packs.yaml`, `assistants.yaml`, `mcp.yaml`); evidência por
documento sobrevive a mudanças de chunking (clarificação 2).

**Alternatives**: JSONL (pior para revisão humana de 30–50 perguntas).

### R17 — Métricas do core (FR-004)

**Decision**: por item, sobre o `Retrieval` e os demais eventos do trace e da execução; agregadas pela média entre os
itens em que se aplicam (salvo as de operação):

| Camada | Métrica | Definição | Determinística |
|---|---|---|---|
| Recuperação | `recall@k` (cada k) | fração das evidências esperadas casadas nos k primeiros de `retrieved` | sim |
| Recuperação | `mrr` | 1/posição da primeira evidência casada em `retrieved` (0 se nenhuma) | sim |
| Recuperação | `delivered_recall` | fração das evidências casadas em `delivered` (o que o modelo viu) | sim |
| Rerank | `rerank_gain` | `recall@n(reranked) − recall@n(retrieved)`, com n = tamanho de `reranked` | sim |
| Citação | `citation_resolvable_rate` | fração das citações finais cujo `chunk_id` está em `delivered` | não |
| Citação | `citation_invented_rate` | fração das citações finais fora de `delivered` | não |
| Citação | `expected_citation_recall` | fração das citações esperadas casadas nas finais | não |
| Geração | `faithfulness`, `coverage` | juiz (R19), 0 a 1 | não |
| Operação | `latency_ms` p50/p95, `ttft_ms` p50/p95, `tokens_per_answer`, `model_calls_per_answer`, `generation_tokens_per_s`, `controller_invalid_rate`, `error_rate`, `gate_routes` (distribuição) | dos eventos da execução e do trace | não |
| Flags | `flag_rate:<flag>` | fração das respostas com cada flag do evento final, sem interpretar o nome | não |

"Determinística" depende só do índice, da data e da composição — não do texto gerado. Recuperação "sem trecho nenhum"
num item com evidência esperada conta 0; item sem evidência esperada fica fora das métricas de recuperação.

**Rationale**: tabela do design; a citação é mecânica (ADR-007) e se mede por `chunk_id`; as flags (por exemplo a de
"não fundamentada") são contadas sem o core conhecer o domínio (princípio I).

**Alternatives**: recall por trecho (quebra com chunking, clarificação 2).

### R18 — Métricas de domínio (FR-005; ADR-027)

**Decision**: o harness pede ao seam `PackEvalMetrics` da 002 as métricas da composição do Assistant, monta o
`EvalItem` e o `EvalObservation` (contrato 001) de cada item e chama `measure`. Nome no relatório: `<pack>:<métrica>`.
Exceção numa métrica de domínio vira registro no relatório (métrica ausente para o item), nunca falha da rodada. Só as
declaradas `deterministic` podem barrar.

**Rationale**: ADR-027.

**Alternatives**: as do ADR-027.

### R19 — Juiz (FR-006; clarificação 4)

**Decision**: porta `Judge` (`async judge(question, answer, passages, reference) -> Judgement(faithfulness, coverage)`);
adapter sobre o Model Router (006) com uma `ModelPolicy` da rodada (`generation` = o modelo juiz; allowlist = só ele),
`request_id` próprio por julgamento (`<id do item>:judge:<n>`), saída por `response_format` com esquema
(`{"faithfulness": number, "coverage": number | null}`, 0 a 1). Os trechos que o juiz lê são o `text` dos entregues no
evento `Retrieval` (R15). Três julgamentos por item; o relatório traz média e
variância. Juiz que falha num julgamento: ele fica fora da média, e a métrica do item fica ausente se os três falham.
Sem juiz configurado (`--judge`), `faithfulness` e `coverage` aparecem como ausentes. O prompt do juiz é do core,
neutro quanto ao domínio.

**Rationale**: o design restringe o juiz ao offline; o Model Router já aplica allowlist, trace e saída estruturada.

**Alternatives**: o modelo de geração do Assistant (clarificação 4, opção C — juiz e réu iguais).

### R20 — Linha de base, tolerância e CI (FR-007, FR-008; US3)

**Decision**: porta `BaselineStore` (`load(path)`, `save(path, report)`), adapter em arquivo JSON — o próprio relatório
de uma rodada aceita. Comparação pura (`domain/compare.py`): por métrica agregada, `delta = atual − base`, regressão
quando `delta` piora além da tolerância no sentido da métrica (`better`); só métricas determinísticas barram. A CLI sai
com **0** sem regressão, **1** com regressão determinística, **2** com entrada inválida (arquivo ilegível, Assistant
inexistente). `--update-baseline` grava o relatório como nova base depois de uma rodada sem regressão (ou com
`--force`). Métrica nova (sem valor na base) não regride; métrica que sumiu é apontada.

**Rationale**: SC-003 (toda regressão determinística barrada) sem que a variância do texto gerado derrube o CI.

**Alternatives**: tolerância relativa (instável perto de 0).

### R21 — O `Principal` da rodada

**Decision**: a CLI aceita `--principal <subject>` (default `svc:eval` — o `Principal` da 003 exige `user:<id>` ou
`svc:<id>`) e `--group` (repetível); o `Principal` usa o esquema `api_key`. A grant é resolvida a cada item, para o
orçamento valer como em produção. O Assistant avaliado precisa admiti-lo na ACL (`allow`), como qualquer chamador; orçamento e
limites valem como para os outros.

**Rationale**: a resolução de grant é a da 003, sem atalho — avaliar o que roda em produção.

**Alternatives**: um principal privilegiado que ignora a ACL (avaliaria outra coisa).

### R22 — Execução e tempo

**Decision**: itens em sequência, na ordem do arquivo; `request_id` = `eval-<rodada>-<item>`, com a rodada estampada pela
porta `Clock`; latência e tempo até o primeiro token medidos pelo `monotonic` da mesma porta (do `run` ao `FinalEvent`
e ao primeiro `TokenEvent`); `stream=True`. Falha antes do primeiro evento (`ExecutionRequestInvalid`, Assistant
indisponível) marca o item como falho e segue.

**Rationale**: o hardware alvo é um nó só, e a ordem fixa torna as rodadas comparáveis; SC-002 (50 perguntas em até
30 min) cabe com modelo local de 1–2 s por resposta.

**Alternatives**: concorrência (mediria disputa pelo modelo, não o sistema).

### R23 — Relatório (formato de seam)

**Decision**: JSON (`version: 1`): metadados da rodada (nome do conjunto, Assistant, juiz, horário, versão do core,
`k`), `metrics` (agregadas: `value`, `variance` quando houver, `n` de itens, `deterministic`, `better`), `items` (por
item: métricas, citações, flags, registros, rotas do portão, invalidez ou falha) e `annotations` (texto livre do
operador). Saída humana no terminal: uma tabela das métricas e, na comparação, o delta e a regressão.

**Rationale**: o relatório é seam (Module Boundary): a linha de base é um relatório, e o `compare` lê dois.

**Alternatives**: CSV (perde a estrutura por item).

### R24 — Benchmark de modelos (US4; clarificação 5)

**Decision**: comparar modelos = comparar Assistants que diferem só no modelo — o operador os declara no
`assistants.yaml` — rodando `eval run` uma vez por Assistant, e `ai-core eval compare <relatório>…` mostra as métricas
lado a lado. RAM e CPU entram por `--annotate "<texto>"` no `eval run` (gravado em `annotations`). A confiabilidade de
tool calling é a `controller_invalid_rate`; a "qualidade em português" da US4 é a `coverage` julgada num conjunto dourado
em português, ao lado da `faithfulness` — nenhuma métrica nova.

**Rationale**: o grant continua o da 003 (sem trocar modelo por fora da allowlist); o benchmark é o mesmo harness.

**Alternatives**: um `--model` que sobrescreve a política do grant (contornaria a allowlist do Assistant).

### R25 — Onde roda

**Decision**: subcomandos da 011 — `ai-core eval run --golden <arquivo> [--assistant] [--judge provider/modelo]
[--baseline <arquivo>] [--update-baseline] [--report <arquivo>] [--principal] [--group] [--annotate]` e `ai-core eval
compare <relatório> <relatório>…` —, que sobem a plataforma do perfil configurado sem abrir a API e compõem o
`EvalService` com o motor, a consulta de trace, a 003, a 002, o juiz e a linha de base. O backend de trace precisa ler
(memória ou JSONL); sem leitura, a rodada sai com 2 e explica.

**Rationale**: design.md ("subcomando `ai-core eval run`, registrado pela 011"); roda na imagem de instalação, que já
tem os packs (105).

**Alternatives**: um executável à parte (duplicaria a composição da 011).

### R26 — Portas, testes e fronteiras

**Decision**: `eval/api.py` (seam: `EvalHarness`, `GoldenSet`, `GoldenItem`, `Evidence`, `EvalReport`, `MetricValue`,
`Comparison`, `GoldenSetError`); `eval/domain/` (`golden.py` validação e conversão, `matching.py`, `metrics.py`,
`judging.py` agregação, `compare.py`) puro; `eval/ports.py` (`Judge`, `BaselineStore`, `GoldenSetSource`, `Clock`);
`eval/service.py`; `eval/adapters/` (YAML, JSON, juiz pelo Model Router, CLI). import-linter: `ai_core.eval` só importa
os `api.py` de 002, 003, 005, 006 e 009; camadas como nos outros módulos. Testes: domínio por tabela; o serviço com o
motor real no perfil `test` e um pack de teste com retriever, reranker e uma métrica de domínio; conformidade das portas
(memória × arquivo).

**Rationale**: princípio XIII, como os outros módulos.

**Alternatives**: nenhum.

### R27 — Release

**Decision**: ao fim, `contracts-v0.1.2` (contratos `0.1.2`) e `v0.3.0` (core; o `ai-generic` não muda), no
`agentic-app` (ADR-021). A 105 aponta para elas.

**Rationale**: a 105 precisa do harness e do protocolo de métrica numa referência estável.

**Alternatives**: commit (ADR-021 prevê tag).

## Fase 9 (2026-10-14): destinos do trace, uso e custo, Langfuse e conteúdo opcional

Insumos: ADR-033, ADR-034, a clarificação de 2026-10-13 (avaliação entra no uso, marcada), o desenho aprovado da console
(tela "Uso e custo", "Tabela de preços", "Observabilidade") e a skill `dataviz` (a paleta das séries é da 013).

### R28 — Fan-out de destinos no `TraceService`

**Decision**: `TraceService(primary: TraceExporter, destinations: Sequence[TraceDestination], reader, clock,
content: ContentPolicy)`. O `primary` é o backend consultável (memória ou JSONL) e continua recebendo cada registro na
hora (FR-012). Cada `TraceDestination` tem `accepts_content: bool`, `export(record)` não bloqueante e `stats()`
(enfileirados, descartados, último erro); falha de um destino é contada nele e nunca chega a quem emite nem aos outros.
O seam `TraceSink` não muda.

**Rationale**: ADR-034; o primário mantém a semântica da FR-012, e os destinos de banco ou rede só enfileiram.

**Alternatives considered**: tornar todos os destinos iguais ao primário (o Langfuse lento atrasaria a execução).

### R29 — Evento `ModelExchange` e política de conteúdo

**Decision**: `ModelExchange(request_id, role, provider, model, messages: tuple[ExchangeMessage, ...], output: str)` no
`TraceEvent` (ADR-034 — o único evento com texto além dos trechos entregues da FR-004), emitido pela 006 logo depois do
`ModelCall`. `ContentPolicy.capture` (efetivo de `TraceDestinations`) decide no `TraceService`: desligado → o evento é
descartado antes de virar registro; ligado → passa pela redação de credenciais, cada mensagem e a saída cortadas em
16 KiB com marca, e só vai a destinos com `accepts_content`. O primário nunca o recebe.

**Rationale**: o texto existe só onde foi pedido e só para quem aceita (ADR-034); a regra fica num lugar.

**Alternatives considered**: campo opcional no `ModelCall` (ADR-034 rejeitou).

### R30 — Destino de uso e o relatório

**Decision**: `UsageDestination` (projeção pura em `domain/usage.py`): `execution_started` abre a entrada da requisição
(Assistant, flow, início) num mapa com TTL de 1 h; `model_call` vira linha de `model_calls` com o Assistant da entrada
(sem entrada → sem Assistant); `execution_finished` fecha a execução. Buffer `deque(maxlen=10_000)`; `flush()` assíncrono
grava em lote pelo `UsageStore` — chamado por uma tarefa periódica de 2 s (montada pela 011) e no encerramento. A origem
(`production`/`evaluation`) é um parâmetro do destino, fixado pela 011 por processo (clarificação de 2026-10-13).
Consulta: `UsageStore.daily(start, end, tz, by, origin)` agrega por dia local (`date_trunc('day', at AT TIME ZONE tz)`),
e o serviço junta os preços (R31) para o custo.

**Rationale**: linhas brutas são pequenas no volume esperado (SC-008: 100 mil chamadas em 90 dias); o fuso é parâmetro
da consulta, então mudar o fuso não exige migração.

**Alternatives considered**: agregados diários pré-calculados (um preço lançado depois exigiria recalcular; o fuso
ficaria preso).

### R31 — Preços com vigência e custo na consulta

**Decision**: `PriceStore` com `prices(provider, model, usd_per_mtok_in, usd_per_mtok_out, effective_from date,
created_by, created_at)`; preço vigente num dia = o de maior `effective_from` ≤ o dia. Custo de um dia e modelo =
`in_tok × in / 1e6 + out_tok × out / 1e6`, em `Decimal` com 6 casas e arredondado só na apresentação. Modelo sem preço
vigente num dia → custo ausente naquele dia e a linha marcada "sem preço"; o total do período fica "incompleto". Ollama
sem preço é "sem preço" até alguém cadastrar zero.

**Rationale**: ADR-034 (custo é projeção, calculado na consulta); `Decimal` evita erro de ponto flutuante em somas
longas.

**Alternatives considered**: preço por provider sem modelo (OpenRouter tem preço por modelo).

### R32 — Langfuse por OpenTelemetry

**Decision**: `LangfuseTransport` em `adapters/langfuse.py` com `opentelemetry-sdk` e
`opentelemetry-exporter-otlp-proto-http` (confinados a `observability/adapters/` — o import-linter já proíbe OTel no
núcleo, R1): endpoint `{host}/api/public/otel/v1/traces`, cabeçalho `Authorization: Basic base64(public:secret)`,
`BatchSpanProcessor` (fila de 2 048, lote de 256, 5 s; descarta quando cheia). Mapeamento: `execution_started` abre o
span raiz (nome = Assistant; `langfuse.trace.name`, `langfuse.trace.metadata.flow`/`packs`), guardado por `request_id`
com TTL; `model_call` vira span filho com `start_time = at − duration_ms` e `end_time = at`,
`langfuse.observation.type = "generation"`, `gen_ai.request.model`, `gen_ai.usage.input_tokens`/`output_tokens`, nível
`ERROR` em falha; `model_exchange` preenche `langfuse.observation.input`/`output` do último span de geração da mesma
requisição; `tool_call` vira span `tool`; `controller_decision`, `coverage_gate`, `validation_run`, `retrieval` e
`execution_error` viram eventos do span raiz (mensagem redigida); `execution_finished` encerra o raiz. "Testar
conexão": `GET {host}/api/public/projects` com a mesma autenticação (200 → projeto; 401 → credencial recusada).
`reload()` ao gravar ajustes: novo provider/exportador; o antigo é esvaziado e desligado.

**Rationale**: o Langfuse recebe OTLP nativamente; o SDK de OTel dá lote, fila limitada e retentativa; ADR-013 e R1 já
deixavam o OTel como adapter. Os nomes de atributo seguem as convenções `gen_ai.*` e `langfuse.*` que o Langfuse mapeia
— **a conferir** contra uma instância real na tarefa de verificação (T070).

**Alternatives considered**: a API de ingestão própria do Langfuse com `httpx` (sem dependência nova, mas sem fila nem
lote prontos e marcada como legado); o SDK Python do Langfuse (puxa dependências e assume que controla o ciclo de vida
dos spans).

**Medição (T065, 2026-10-14)**: `emit` de 3 000 eventos com o exportador OTLP travado e o banco de uso lento — ~10 µs
por evento só com o primário, ~11,5 µs com o destino de uso, ~22,5 µs com uso e Langfuse. Nada espera rede nem banco,
mas o mapeamento para spans dobra o custo de CPU por evento: a SC-006 ao pé da letra ("primário sozinho + 10%") não se
cumpre com o Langfuse ligado. Em valor absoluto (~12 µs a mais por evento, dezenas de eventos por execução) é
desprezível diante de uma chamada de modelo. **Pendente do mantenedor**: reescrever a SC-006 como teto absoluto (o
teste usa 500 µs por evento) ou mover o mapeamento para a thread do exportador.

### R33 — Ajustes dos destinos, precedência e segredo

**Decision**: `DestinationSettingsStore` guarda `langfuse_enabled`, `langfuse_host`, `langfuse_public_key`,
`langfuse_secret_sealed` (selado pela porta `SecretCipher`, AES-GCM com subchave HKDF `ai-core/observability/v1` —
ADR-033), `capture_content`, `version`, `updated_by`, `updated_at`. Precedência pura em `domain/settings.py`:
`AI_CORE_LANGFUSE_HOST|PUBLIC_KEY|SECRET_KEY` (tudo ou nada: parcial é erro de configuração, nomeando a que falta) >
banco > padrão (desligado); `AI_CORE_LANGFUSE_CAPTURE_CONTENT` à parte. Campo da instalação → escrita recusada com
`InstallationDefined(field)`; segredo nunca devolvido (só `secret_set: bool` e a origem). Sem chave mestra → gravar o
segredo levanta `MasterKeyMissing`; o resto grava.

**Rationale**: decisão do mantenedor (com console, chaves pela console; sem, pela instalação), sem o core saber se há
console.

**Alternatives considered**: segredo em claro no banco (ADR-033 rejeitou).

### R34 — Retenção e saúde

**Decision**: `UsageStore.purge(before)` diário (tarefa da 011), com `AI_CORE_USAGE_RETENTION_DAYS` (padrão 400); preços
não expiram. Saúde: `TraceDestinations.health()` devolve, por destino, `ok | degraded` com descartes nas últimas 24 h e
último erro — a 011 vira os itens não críticos `trace:usage` e `trace:langfuse`.

**Rationale**: 400 dias cobrem comparação ano a ano; destino de observação nunca derruba a plataforma.

**Alternatives considered**: sem retenção (crescimento sem limite).

### R35 — Toque declarado na 006

**Decision**: em `llm/service.py`, o `TracedModel` monta o `ModelExchange` com as mensagens enviadas (papel e texto;
partes não textuais viram marcador) e a saída final — em streaming, a acumulada ao fim — e o emite depois do `ModelCall`.
Nada de cabeçalho nem credencial. Sem custo quando a captura está desligada além de montar a tupla (o `TraceService`
descarta).

**Rationale**: ADR-034; quem tem o texto é a 006.

**Alternatives considered**: a 009 pedir o texto à 006 (inverteria a seta).

### R36 — Testes da Fase 9

**Decision**: unidade (`usage.py`, preço vigente, fuso, precedência); conformidade (destinos: falha isolada, fila
cheia descarta e conta; conteúdo nunca no primário — SC-007; `UsageStore`/`PriceStore`/`DestinationSettingsStore`
memória × Postgres; `SecretCipher`; `LangfuseTransport` contra um coletor OTLP falso local); integração (SC-005: tokens
do relatório = soma das chamadas emitidas; SC-006: destino travado não atrasa `emit` — medido; SC-008: 100 mil
chamadas em 90 dias < 1 s no Postgres de teste). Marcas `us5`, `us6`, `us7`.

**Rationale**: os SC são mensuráveis por teste.

**Alternatives considered**: —

### R37 — Release

**Decision**: depois das passadas da Fase 9 (012, 003, 009+006, 008, 011), o core sobe para `0.6.0` — tag `v0.6.0`
**só com aprovação do mantenedor**; contratos não mudam.

**Rationale**: o padrão das fases anteriores.

**Alternatives considered**: —

### R38 — Encaixe na 011 (incremento 9.2, 2026-10-14)

**Decision**: duas mudanças de adapter, sem seam novo. (1) O exportador OTLP do `OtelLangfuseTransport` passa por um
invólucro (`_Watched`) que registra o resultado de cada exportação: a exportação roda na thread do
`BatchSpanProcessor`, e sem ele um Langfuse fora do ar nunca chegaria à saúde (011 US6 cenário 4); o último resultado
vale — o Langfuse que volta deixa de aparecer degradado. (2) `UsageDestination.flush(store=None)` aceita outro
`UsageStore` só para aquela gravação: a 011 passa o da sessão da linha de comando (`ai-core eval run`), em que o pool de
serviço não abre (011 R13).

**Rationale**: a saúde não pode dizer "ok" com o destino fora do ar; e o uso das rodadas de avaliação no `persistent`
não pode se perder no encerramento.

**Alternatives considered**: ler o log do OTel (frágil); uma tarefa periódica na linha de comando (o processo termina
antes).

---

## Passada de 2026-10-20: identidade Axon ([ADR-037](../../docs/adr/ADR-037-a-plataforma-se-chama-axon.md); US8)

Decisões pré-aprovadas pelo ADR-037 (nomes, corte seco, ordem das passadas); o que segue é como elas chegam aos destinos
do trace, sem re-pesquisa. Os R anteriores ficam como foram executados (ADR-037, item 6); os nomes antigos neles se leem
pela tabela do ADR-037.

### R39 — O serviço `axon` no Langfuse

- **Decision**: em `axon_ai/observability/adapters/langfuse.py`, `Resource.create({"service.name": "axon"})` e
  `provider.get_tracer("axon")`, como constante do módulo (`SERVICE_NAME: Final = "axon"`), para o recurso e o escopo do
  instrumentador dizerem o mesmo.
- **Rationale** (ADR-037, item 2: "`service.name` do OTel … → `axon`"): é o nome que o operador procura no Langfuse; na
  operação, o nome fica curto.
- **Alternatives**: `axon-ai` (o nome da distribuição Python, não do serviço); o nome da instalação (`AXON_DISPLAY_NAME`)
  como serviço — a instalação se distingue pelo projeto do Langfuse, e o nome do serviço identifica o software.

### R40 — O rótulo `axon-ai/observability/v1`

- **Decision**: `INFO: Final = b"axon-ai/observability/v1"` em `axon_ai/observability/adapters/cipher.py` (a docstring
  cita o rótulo novo). O formato do selo (`versão ‖ nonce ‖ texto cifrado + tag`, versão `1`) não muda; o `/v1` do rótulo
  continua: ele versiona a derivação, e o que muda é só o nome.
- **Rationale** (ADR-037, item 2: rótulos HKDF `axon-ai/…`; ADR-033): a subchave continua própria da 009 — a da
  identidade tem outro rótulo (`ai-core/identity/v1` até a passada da 012, `axon-ai/identity/v1` depois) —, e nenhuma
  das duas abre o selo da outra.
- **Alternatives**: `axon-ai/observability/v2` (o número versiona o esquema, que não mudou); congelar o rótulo antigo
  (o ADR-037 rejeita a transição com nome antigo congelado).

### R41 — Corte seco do segredo gravado

- **Decision**: nenhuma migração nem leitura com o rótulo antigo. O caminho que já existe trata o segredo antigo:
  `DestinationService._open` recebe `SealError`, guarda "o segredo gravado não abre com esta chave mestra" como erro do
  segredo, os ajustes efetivos ficam sem a credencial da console, e o item `langfuse` da saúde leva esse `last_error`.
  O admin grava o segredo de novo pela console (`set_langfuse`), e `_write` chama `start()`, que relê e reconfigura sem
  restart. O Langfuse da instalação (`AXON_LANGFUSE_*`) não passa pelo selo.
- **Rationale** (ADR-037, item 3): não há instalação com dado a preservar; o erro já é fechado e visível.
- **Alternatives**: migração que abre com o rótulo antigo e sela com o novo (exigiria manter o rótulo antigo no código,
  para um dado que só existe em desenvolvimento); tentar o rótulo antigo quando o novo falha (janela de compatibilidade
  sem fim definido).

### R42 — Testes, consumidores e documentos

- **Decision**: em `tests/observability/contract/test_langfuse_transport.py`, um caso `us8`: os spans exportados têm
  `resource.attributes["service.name"] == "axon"` e `instrumentation_scope.name == "axon"` (cen. 1). Em
  `tests/observability/contract/test_trace_destinations.py`, um caso `us8` com o harness de lá: um segredo selado com
  `AesGcmCipher(MASTER_KEY, info=b"ai-core/observability/v1")` gravado no armazenamento → depois de `start()`, o destino da
  console fica sem credencial e o item `langfuse` da saúde tem `last_error` com "não abre" (cen. 3); `set_langfuse` com o
  segredo de novo → o destino volta, sem erro (cen. 4); e um teste de unidade do rótulo (`INFO ==
  b"axon-ai/observability/v1"`). Consumidor: `tests/identity/contract/test_cipher.py` (a subchave da 009 não abre o selo
  da identidade) passa ao rótulo novo. Documentos vivos: `contracts/ports.md` e `design.md` da 009; o quickstart ganha a
  seção "Fase 9, incremento 9.5". Verificação: as suítes do workspace (com e sem `AXON_TEST_POSTGRES_DSN`, porque o
  armazenamento dos ajustes tem adapter Postgres); `git grep` de `ai-core/observability` e do `service.name` antigo; e
  nenhuma palavra `agentic` removida.
- **Rationale**: FR-021 e FR-022 precisam de verificador próprio; o resto é o comportamento que já tem teste (chave
  mestra errada).
- **Alternatives**: teste ponta a ponta com um Langfuse de verdade (já existe a integração opcional; o nome do serviço se
  prova no exportador em memória).

### R43 — Imagens no trace (ADR-044, itens 3, 8 e 11; FR-024)

- **Decision**: `AttachmentInfo(id, mime, size_bytes)` e `attachment_info(attachment)` em `api.py`; `ToolCall.attachments:
  tuple[AttachmentInfo, ...] = ()` (sempre no registro, vazio sem imagem); `DecisionAction` ganha `view_image`, e
  `ControllerDecision.images: tuple[str, ...] | None` — obrigatório (vazio vale) em `view_image` e ausente nas outras
  ações, então os registros das decisões de antes não mudam. O `model_exchange` não muda de forma: a 006 escreve a marca
  `[imagem <id>]` no `content` (006 R32). O serializador genérico de `domain/records.py` já cobre os campos novos; o
  Langfuse os leva como atributos, como os outros eventos do motor.
- **Rationale** (ADR-017: o trace cresce por eventos e campos aditivos; ADR-044: "trace e uso sem bytes"): o resumo é
  o mesmo para o trace e para a auditoria (004 R13), e mora aqui porque é o evento da 009 que o leva. `images` como
  campo próprio, e não em `tool`, mantém a regra "`tool` só na ação `tool`" e não confunde as métricas do harness, que
  contam decisões por ação.
- **Alternatives**: ids em `tool` separados por vírgula (misturaria duas coisas num campo que o harness e a 008 leem
  como nome de tool); evento novo `image_decision` (a decisão é do controller, e o evento dele já existe).

## Passada de 2026-11-03: impacto ambiental ([ADR-056](../../docs/adr/ADR-056-impacto-ambiental-estimado-pelo-ecologits.md); US9)

Decisões pré-aprovadas no ADR-056 e no [design.md](design.md) (seção "Impacto ambiental"); não se re-pesquisou a
escolha do EcoLogits. Os fatos da biblioteca foram conferidos num ambiente isolado com `ecologits==0.11.3` em
2026-11-03.

### R44 — O EcoLogits sem wrapper, atrás da porta `ImpactEstimator`

- **Decision**: `ImpactEstimator.estimate(provider, model, output_tokens, latency_s) -> ImpactEstimate | None` em
  `ports.py`; o adapter `EcologitsEstimator` (`adapters/ecologits.py`) chama
  `ecologits.tracers.utils.llm_impacts(provider, model_name, output_token_count, request_latency,
  electricity_mix_zone)`, a lista de modelos de `ecologits.model_repository.models.list_models()` e a versão de
  `ecologits.__version__`. `RangeValue` vira `(min, max)` e `float` vira `(x, x)`; com `errors`, devolve `None`; os
  `warnings` (códigos, como `model-arch-not-released`) vão para a estimativa. O logger `ecologits` é silenciado
  (`warning_once` imprime cada aviso no primeiro uso). Dependências `ecologits>=0.11.3,<0.12` e
  `rapidfuzz>=3.12,<4` no `packages/core/pyproject.toml`; o import-linter barra os dois fora de
  `axon_ai.observability.adapters`.
- **Rationale (ADR-056, itens 1 e 7)**: a função é pura (sem rede), aceita a zona por argumento e devolve os dois
  extremos; `ImpactsOutput` tem `energy`, `gwp`, `adpe`, `pe`, `wcf`, `usage` (as cinco) e `embodied` (GWP, ADPe e PE).
  Valores medidos: `openai/gpt-4.1-mini`, 500 tokens, 3 s → GWP 0,032–0,102 g, energia 0,081–0,260 Wh, WCF
  0,29–0,94 mL; `mistralai/zai-glm-5-3`, 500 tokens, 4 s → GWP 0,066 g, energia 1,27 Wh. Zona desconhecida →
  `errors=[ZoneNotRegisteredError]`; modelo desconhecido → `ModelNotRegisteredError`.
- **Alternatives**: os wrappers por SDK (`EcoLogits.init`) — instrumentam clientes de provedor e não conhecem o
  OpenRouter; a extra `litellm` — puxa o LiteLLM inteiro para usar uma função de casamento que se mostrou errada (R45).

### R45 — Resolução do modelo: normalização, exato, aproximado com família

- **Decision**: `domain/impact.py` resolve `(provider, model)` do Axon contra a lista `(provedor_ecologits, nome)`:
  1. `normalize(s)`: minúsculas; sem o sufixo `:<tag>` do Ollama (`qwen3:1.7b` → `qwen3`); `.`, `_` e espaços →
     `-`; hífens repetidos colapsam.
  2. consulta = o `model` do `ModelCall`; o fornecedor é a parte antes de `/` (se houver), senão o `provider` do Axon.
     Nome = a parte depois da última `/`. Candidatos exatos: `normalize(nome)` e `normalize(fornecedor sem hífens) +
     "-" + normalize(nome)` (`z-ai/glm-5.3` → `glm-5-3`, `zai-glm-5-3`).
  3. índice da base: `normalize(última parte do nome)` → lista de `(provedor, nome)`; exato com um só → `exact`; com
     vários, vence o provedor mapeado do fornecedor (`openai`, `anthropic`, `google`→`google_genai`, `mistralai`,
     `cohere`), senão a ordem fixa `openai, anthropic, google_genai, mistralai, cohere, huggingface_hub`.
  4. senão, `similarity(consulta, chave)` (injetada; o adapter passa `rapidfuzz.fuzz.ratio`) para cada candidato da
     consulta contra as chaves do índice; o melhor com nota ≥ 75 **e** cuja chave contém a **família** — o primeiro
     termo só de letras de `normalize(nome)` (`glm`, `llama`, `gpt`, `claude`) — → `approximate`, com a nota.
  5. senão, `None` (sem par).
  O adapter guarda o resultado num `dict` por `(provider, model)`.
- **Rationale (ADR-056, item 3)**: medido contra a base de 351 modelos: `z-ai/glm-5.3-flash` → `mistralai/zai-glm-5-3`
  (79, aproximado); `openai/gpt-4.1-mini`, `openai/gpt-4.1-nano`, `anthropic/claude-sonnet-4.5`,
  `google/gemini-2.5-flash`, `openai/gpt-5-mini` → exatos; `meta-llama/llama-3.3-70b-instruct` →
  `meta-llama/Meta-Llama-3.1-70B-Instruct` (88, aproximado, mesma família); `deepseek/deepseek-chat` (47),
  `moonshotai/kimi-k2` (49), `qwen3:1.7b` (29) → sem par; `mistralai/mistral-small-3.2-24b-instruct` dava 72 com um
  Llama — barrado pelo corte e pela família. O método do LiteLLM (`token_sort_ratio`, 51, sobre `provedor/modelo`) dá
  `z-ai/glm-5.3-flash` → `google_genai/gemini-2.5-flash` (55).
- **Alternatives**: corte 51 do LiteLLM (errado no modelo da instalação); `WRatio` (premia substring curta e casou
  `gpt-4.1` com `gpt-4.1-nano` em teste exploratório); cadastro manual (rejeitado pelo mantenedor).

### R46 — Estimar no `flush` e o marcador `none`

- **Decision**: `UsageDestination(…, estimator: ImpactEstimator | None)`. No `flush`, antes do `append`, cada
  `ModelCallRow` com `failed=False` e `output_tokens > 0` recebe `impact = estimator.estimate(provider, model,
  output_tokens, duration_ms / 1000)`; o resultado `None` vira o marcador `impact_match = "none"` (tentado, sem par); uma
  exceção deixa a linha sem nada (`impact_match` nulo) e soma em `impact_failed` (nas `DestinationStats` do destino
  de uso). Sem estimador (desligado), nada é tentado.
- **Rationale (ADR-056, item 2; FR-025)**: o `emit` continua O(1); o CPU da estimativa (microssegundos com o cache de
  resolução) corre na tarefa de 2 s. O marcador separa "tentado e sem par" de "nunca tentado", para o preenchimento
  (R50) não repetir as sem par a cada rodada.
- **Alternatives**: estimar no `export` (CPU no caminho de quem emite); tabela própria de impacto (join a cada
  consulta e duas escritas por chamada).

### R47 — Colunas na linha da chamada (migração `005_impacts.sql`)

- **Decision**: `ALTER TABLE observability.model_calls ADD COLUMN` `impact_model text`, `impact_match text CHECK
  (impact_match IN ('exact','approximate','none'))`, `impact_zone text`, `ecologits_version text`,
  `impact_warnings text[]` e 22 `double precision`: `energy_kwh_{min,max}`, `gwp_kgco2eq_{min,max}`,
  `adpe_kgsbeq_{min,max}`, `pe_mj_{min,max}`, `wcf_l_{min,max}`, `{gwp,adpe,pe}_{usage,embodied}_{min,max}`. Índice
  parcial `model_calls_unestimated ON (id) WHERE impact_match IS NULL AND NOT failed AND output_tokens > 0` para o
  preenchimento. `impact_model` guarda `provedor/nome` do EcoLogits.
- **Rationale (ADR-056, item 4; FR-027)**: mesma retenção e expurgo das linhas de uso, sem join. `double precision`
  basta: são estimativas com faixa de até 3×, e os valores vão de 1e-9 a 1e3.
- **Alternatives**: `numeric` (custo de agregação sem ganho de exatidão); JSON numa coluna (agregação lenta, sem
  `FILTER`).

### R48 — Grãos e o período anterior

- **Decision**: `ImpactGrain = Literal["day", "week", "month", "quarter", "semester"]`; `bucket_start(day, grain)`
  puro: semana ISO (segunda-feira), dia 1, primeiro dia do trimestre, 1º de janeiro ou 1º de julho. Os baldes vão do
  balde que contém `start` ao que contém `end`, cada um recortado ao período (`start`/`end` do balde no relatório). O
  SQL agrupa por `date_trunc('week'|'month'|'quarter', dia_local)` e o semestre por `make_date(extract(year), CASE WHEN
  extract(month) <= 6 THEN 1 ELSE 7 END, 1)`, com `dia_local = (at AT TIME ZONE tz)::date`. O período anterior tem o
  mesmo número de dias, imediatamente antes (a função `previous` do uso). Limites: `day` até 366 dias
  (`InvalidQuery(field="grain")`); os demais até a retenção — o `ImpactService` recorta `start` a `hoje − retenção` e
  devolve o aviso `clipped_start`.
- **Rationale (FR-028)**: o `date_trunc('week')` do Postgres é a semana ISO; o domínio repete a regra para a memória e
  para os testes.
- **Alternatives**: períodos de calendário fechados no anterior (o "mês anterior" muda de tamanho e quebra a
  comparação da faixa).

### R49 — Agregado, cobertura, respostas e árvores

- **Decision**: `UsageStore.impact(start, end, tz, grain, by, origin) -> ImpactAggregate`, com:
  `cells` por (balde, chave): `calls`, `eligible` (sem falha e com tokens de saída), `estimated`, `approximate`,
  `estimated_output_tokens` e a soma de cada uma das 22 colunas; `bucket_responses` por balde: requisições distintas
  e requisições distintas com alguma chamada estimada; `key_responses` por chave (o período inteiro); `key_models` por
  chave: o `impact_model` e o `impact_match` da chamada estimada mais recente; e os totais de respostas. O serviço
  monta o `ImpactReport` no domínio: média = (mín + máx) / 2 por métrica; intensidades sobre as **respostas estimadas**
  e os **tokens de saída estimados**; cobertura = `estimated / eligible`; árvores = GWP médio total (kg) ÷
  `tree_kg_co2e`. Números em `float` no seam; a 008 os escreve como texto decimal (008).
- **Rationale (FR-028, SC-010)**: dividir pelas respostas de todas as chamadas subestimaria a intensidade quando a
  cobertura é parcial. As requisições distintas exigem contagem própria, como o `UsageDay.requests` (ADR-036).
- **Alternatives**: `Decimal` (o custo usa, porque é dinheiro; aqui a faixa já domina o arredondamento).

### R50 — Preenchimento (`backfill`)

- **Decision**: `UsageStore.unestimated(limit) -> tuple[UnestimatedCall, ...]` (`id`, `provider`, `model`,
  `output_tokens`, `duration_ms`; as elegíveis com `impact_match IS NULL`, por `id`) e `UsageStore.set_impacts(
  Sequence[tuple[int, ImpactEstimate | None]])` (grava a estimativa, ou `none`, só onde `impact_match IS NULL`).
  `ImpactService.backfill(limit=1000, batch=500) -> BackfillResult(estimated, unmatched, failed)`; uma exceção do
  estimador conta em `failed` e deixa a linha nula, e o cursor `after` (o maior `id` visto) impede voltar a ela na
  mesma rodada.
- **Rationale (FR-029)**: idempotente e sem reescrever o que já foi estimado (ADR-056, consequências).

### R51 — Desligado, saúde e testes

- **Decision**: `ImpactService(*, store, clock, estimator, tree_kg_co2e, retention_days)` — sem estimador, está desligado;
  `report` devolve `ImpactReport(enabled=False, query=…)` sem consultar o armazenamento; `recent()` devolve a cobertura
  das últimas 24 h (UTC, grão `day`) para o item `impact` da saúde (011). Testes: unidade de `domain/impact.py`
  (normalização, os nomes do R45, grãos com semana ISO e semestre, agregação de referência, árvores, média);
  contrato do `EcologitsEstimator` contra o EcoLogits real (exato, aproximado, sem par, zona desconhecida → `None`,
  avisos); conformidade do `UsageStore.impact` memória × Postgres (fusos, grãos, origem, `FILTER`, respostas, período
  anterior; com `AXON_TEST_POSTGRES_DSN`); `flush` com estimador que levanta; `backfill` idempotente; desempenho de
  400 dias × 100 mil chamadas no Postgres (SC-011, marca `slow`).

### R52 — Desempenho do relatório (SC-011, achado na CI do release 0.7.0rc16)

- **Decision**: as respostas distintas (por balde, por chave e no período) agregam primeiro uma linha por requisição,
  por hash (`GROUP BY …, request_id` com `bool_or`), e só depois contam — o `count(DISTINCT …)` ordenava e era a maior
  parte do tempo. O teste de volume roda `ANALYZE` depois da carga em massa: sem estatísticas, o planejador escolhe
  agregar por ordenação, o que não é o estado de uma instalação em uso (o autovacuum mantém as estatísticas).
- **Rationale**: na CI, o relatório de 400 dias com 100 mil chamadas levou 1,015 s; localmente, de 0,56 s para
  0,29 s com as duas mudanças. `GROUPING SETS` com `count(DISTINCT …)` foi medido e ficou mais lento (0,64 s).


## Incremento 9.7: pseudônimo nos autores (2026-11-04; US10)

## R53 — `erase_subject(subject, *, pseudonym)` troca `created_by` e `updated_by` (ADR-059; FR-031, FR-032)

**Decision**: seam `ObservabilityErasure` no `api.py`:
`erase_subject(subject: str, *, pseudonym: str) -> ObservabilityErasureReport(prices: int, destination_settings: int)`,
cumprido por uma classe nova do `service.py`, `SubjectPseudonymizer(prices, settings)`, que a 011 monta com as portas
`price_store` e `destination_settings` que já monta. As portas ganham `PriceStore.pseudonymize(subject, pseudonym) -> int`
(`UPDATE … SET created_by = %s WHERE created_by = %s`) e `DestinationSettingsStore.pseudonymize(subject, pseudonym) ->
int` (`updated_by`, **sem** mexer em `version` nem `updated_at`). Erro de formato é o `InvalidField(field=…)` que a 009
já tem. Sem `actor`; sem migração.

**Rationale** (ADR-059 itens 1–3): são as duas únicas citações de um subject no schema `observability` — `model_calls`
e `executions` guardam o Assistant, nunca o Principal. A versão dos ajustes é o controle de concorrência da console
(409 quando muda): trocar o autor não é uma edição, e subir a versão faria falhar uma edição legítima aberta antes. O
`DestinationService` guarda em memória só a visão efetiva, que não tem autor, então não precisa recarregar.

**Alternatives considered**: um método em cada serviço existente (`UsageService` e `DestinationService`) — a 011 teria
de montar dois apagadores para uma 009 só, e o relatório sairia em dois; subir a versão dos ajustes (falharia a edição
aberta, sem motivo para quem edita); importar `SUBJECT_PATTERN` e `PSEUDONYM_PATTERN` do `api.py` da 003 — a 009 é
consumida por quase todos os módulos e nunca dependeu da 003; os dois formatos ficam em `domain/erasure.py`, como a 012
já repete o do pseudônimo (`identity/domain/accounts.py`).


## R54 — Uso por subject e por resposta (ADR-067; FR-033 a FR-036)

- **Decision**: o subject vem do `ExecutionStarted` (campo aditivo) e é copiado para a chamada pelo `UsageDestination`,
  como o Assistant. O uso de uma requisição sai do mesmo destino: ele guarda as chamadas de cada execução aberta, e
  `UsageService.take` as retira e aplica `period_cost` sobre o `aggregate` delas (`domain/usage.request_usage`). A
  tabela de preços só é lida quando sobra token sem custo informado (`needs_price`). O apagamento grava o lote do
  destino antes da troca, no servidor.
- **Rationale (ADR)**: ADR-067, itens 1 a 6. O fan-out do trace é síncrono, então, no `FinalEvent`, as chamadas já estão
  no destino. A mesma função de custo do relatório garante que resposta e relatório batam (SC-013).
- **Alternatives**: somar no motor ou ler o trace por requisição. Rejeitadas no ADR.
- **Notas**: o `api.py` só importa a stdlib básica (teste de contrato), então a forma do subject é conferida sem `re`.
  O arredondamento é o do relatório (meio-par, 6 casas) por grupo de modelo e dia.
- **Revisão do PR #28 (CodeRabbit)**: o `flush` do destino de uso passou a ser serializado por um `asyncio.Lock` (um
  segundo `flush` esperava nada e voltava antes de o lote em gravação chegar ao banco), o apagamento chama
  `UsageDestination.replace_subject` antes do `flush` (execuções abertas, lote e entradas de uso passam ao
  pseudônimo), a entrada de uso de uma execução terminada expira em 5 min e sai primeiro no teto, e o SC-013 ganhou a
  tolerância do arredondamento do relatório, em vez de prometer igualdade exata.
