# ADR-067 — O uso registra quem pediu, e cada resposta traz o próprio uso em tokens e custo

- **Status:** Aceita · 2026-12-01. O mantenedor aprovou na passada que leva o Axon a outro sistema (o Gris), que controla
  gasto por usuário.
- **Specs afetadas:**
  - [009-core-observability-evaluation](../../specs/009-core-observability-evaluation/spec.md): o subject no
    `execution_started` e nas linhas de uso, o agrupamento e o filtro por subject e o seam *Request Usage* (US10).
  - [005-core-execution-engine](../../specs/005-core-execution-engine/spec.md): o motor emite o subject do grant.
  - [008-core-http-api](../../specs/008-core-http-api/spec.md): `x_axon.usage`, o `usage` da OpenAI, `by=subject` e
    `subject=` em `/admin/v1/usage`.
  - [011-core-bootstrap](../../specs/011-core-bootstrap/spec.md): liga o seam à API e o pseudônimo ao apagamento.
  - [013-admin-console](../../specs/013-admin-console/spec.md): o agrupamento "Por usuário" em Uso e custo.
- **Resolve:** o que o ADR-040 deixou "para outro ADR" — o subject no trace e no uso. "Expiração" e "último uso" de
  chave continuam fora.
- **Refina:** o ADR-034 (o uso guarda quem pediu), o ADR-035 (o custo informado também vale por resposta) e o ADR-059
  (o pseudônimo também alcança as linhas de uso).

## Contexto

Um sistema que usa o Axon como provedor precisa saber quanto cada usuário gastou, para aplicar um orçamento mensal
total ou por pessoa. Hoje ele não consegue:

- a resposta não diz quantos tokens nem quanto custou;
- o relatório `GET /admin/v1/usage` agrupa só por modelo ou por Assistant;
- `observability.model_calls` e `observability.executions` não guardam quem pediu.

O `Principal` está no grant que o motor recebe (`ExecutionGrant.principal`), mas não chega ao trace. As chamadas de
modelo chegam ao destino de uso da 009 pelo trace, com o `request_id`, e o fan-out do trace é síncrono.

## Decisão

1. **O subject entra no trace.** `ExecutionStarted` ganha `subject: str | None = None`, um campo aditivo. A 005 o
   preenche com `grant.principal.subject` (`user:<id>` ou `svc:<id>`), e o eval grava `svc:eval` pelo mesmo caminho.
2. **O uso guarda quem pediu.** O destino de uso copia o subject da execução aberta para cada chamada, como já faz
   com o Assistant. A migração `006_subject.sql` acrescenta a coluna `subject` a `model_calls` e `executions`, com o
   índice `(subject, at)`.
3. **O relatório agrupa e filtra por subject.** O `UsageQuery` ganha `by="subject"` e o filtro `subject`, que vale em
   qualquer agrupamento. Um subject fora de `user:<id>`/`svc:<id>` é `InvalidQuery(field="subject")`. As chamadas
   gravadas antes desta mudança formam a linha `key: null` ("não registrado"), e os totais batem com os de
   `by=model`. O impacto ambiental segue só por modelo ou por Assistant.
4. **Cada resposta traz o próprio uso.** A 009 expõe o seam *Request Usage*:
   `RequestUsageSeam.take(request_id) -> RequestUsage | None`, consumido pela 008.
   - O destino de uso guarda as chamadas de cada execução aberta, e `take` as retira (uma segunda chamada devolve
     `None`).
   - O custo segue a regra do relatório: o informado pelo provider vale como veio (ADR-035), e só os tokens sem custo
     informado passam pela tabela de preços do dia local, no fuso do uso. A tabela só é lida quando sobra token sem
     custo informado.
   - `cost` nulo quando nenhuma parte teve custo. `priced` falso quando alguma parte ficou sem custo, e aí `cost` é
     parcial.
   - Sem `take`, a entrada expira com a execução (`EXECUTION_TTL`, 1 h), e o número de entradas tem o teto do buffer.
     Isso cobre o eval e as conexões que caem.
   - O fan-out é síncrono, então, quando a 008 recebe o `FinalEvent`, todas as chamadas da execução já foram somadas.
5. **A 008 devolve o uso em dois formatos.**
   - `x_axon.usage`, na resposta sem streaming, no último chunk do streaming e no 502:
     `{"input_tokens", "output_tokens", "calls", "cost", "currency": "USD", "priced"}`, com o custo em texto decimal,
     como em `/admin/v1/usage`.
   - O `usage` da OpenAI (`prompt_tokens`, `completion_tokens`, `total_tokens`), só na resposta sem streaming. No
     streaming, a OpenAI só o manda com `stream_options.include_usage`, que a API não implementa.
   - Uma falha em `take` não derruba a resposta: ela sai sem `usage`.
6. **O apagamento troca o subject pelo pseudônimo** (ADR-058, ADR-059). `ObservabilityErasure.erase_subject` também
   troca o subject das linhas de uso pelo pseudônimo e conta essas linhas em `usage_rows`. Nenhuma linha é apagada, e
   os números ficam. No servidor, o lote do destino de uso é gravado antes da troca.
7. **A console** ganha a terceira opção do agrupamento, "Por usuário" (`por=subject` na URL). O `user:` some do rótulo,
   o `svc:` fica, e a chave nula aparece como "não registrado".

## Alternativas rejeitadas

- **O motor somar o uso e levá-lo no `FinalEvent`.** As chamadas de modelo saem da 006 direto para o trace. O motor
  teria de interceptar cada resposta em todos os nós, e o custo pela tabela de preços, que é da 009, iria parar na 005.
- **A 008 ler o trace da requisição pela consulta da 009.** A consulta depende do backend (memória ou JSONL) e não
  existe com todos. E ela não sabe o preço.
- **O `usage` da OpenAI também no streaming, sempre.** Clientes que seguem a OpenAI só esperam o chunk de uso quando o
  pediram. O `x_axon.usage` do último chunk já atende quem precisa.

## Consequências

- Os números do Gris e os do Axon batem: ele soma `x_axon.usage` por usuário e confere com
  `GET /admin/v1/usage?by=subject` (ou `?subject=user:<id>`).
- O trace primário (memória ou JSONL) e o Langfuse passam a receber o subject no `execution_started`. O apagamento não
  alcança o que já saiu do processo, como já valia (ADR-058).
- Quando a conta é apagada pela linha de comando com o servidor no ar, o buffer do servidor não é alcançável. Uma
  chamada feita nos últimos 2 s antes do apagamento pode ser gravada com o subject antigo. O apagamento pela console
  ou pela API, que roda no servidor, grava o lote antes de trocar.
- Contratos (`axon-ai-contracts`) e packs não mudam.
