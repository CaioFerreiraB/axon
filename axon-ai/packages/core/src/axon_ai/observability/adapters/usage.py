"""`UsageDestination`: o trace vira linhas de uso, gravadas em lote fora do caminho de quem emite (ADR-034; R30).

`export` só projeta e enfileira (buffer limitado: cheio, a linha mais antiga sai e é contada). `flush` — chamado por uma
tarefa periódica da 011 e no encerramento — grava o lote pelo `UsageStore`; falha de gravação é contada aqui e nunca
chega a quem emite. A origem (`production` ou `evaluation`) é do processo: a 011 a fixa (clarificação de 2026-10-13).

Com um estimador de impacto (ADR-056; research R46), o `flush` estima cada chamada elegível antes de gravar: sem par,
a linha leva a marca de tentada; uma estimativa que levanta é contada, e a linha grava sem impacto.

Pelo ADR-067, o destino também guarda as chamadas de cada execução aberta até a 008 pedir o uso da resposta
(`take_calls`). O fan-out do trace é síncrono: quando o evento final chega à 008, as chamadas já passaram por aqui.
Sem pedido, a entrada de uma execução terminada expira em `FINISHED_TALLY_TTL` (a 008 a pede logo depois do evento
final), e a de uma aberta, com a execução (`EXECUTION_TTL`). No teto de entradas, sai primeiro a terminada mais antiga;
só sem nenhuma terminada sai uma aberta, com aviso no log.

O apagamento de uma conta (ADR-058/059) troca o subject também aqui (`replace_subject`): nas execuções abertas, no
lote ainda não gravado e nas entradas de uso. `flush` é serializado: quem o chama espera o lote em gravação terminar.
"""

from __future__ import annotations

import asyncio
import dataclasses
import logging
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Final

from axon_ai.observability.api import TraceRecord
from axon_ai.observability.domain.usage import EXECUTION_TTL, call_row, execution_finished, execution_started
from axon_ai.observability.domain.usage_records import eligible
from axon_ai.observability.ports import (
    Clock,
    DestinationStats,
    ExecutionRow,
    ImpactEstimator,
    ModelCallRow,
    Origin,
    UsageStore,
)

logger: Final = logging.getLogger("axon_ai.observability")

BUFFER: Final = 10_000
FINISHED_TALLY_TTL: Final = timedelta(minutes=5)
"""Por quanto tempo as chamadas de uma execução terminada esperam o pedido da 008 (ADR-067)."""


@dataclass(slots=True)
class _Tally:
    started_at: datetime
    calls: list[ModelCallRow] = field(default_factory=list)
    finished_at: datetime | None = None


class UsageDestination:
    def __init__(
        self,
        *,
        store: UsageStore,
        origin: Origin,
        clock: Clock,
        buffer: int = BUFFER,
        estimator: ImpactEstimator | None = None,
    ) -> None:
        self._store = store
        self._estimator = estimator
        self._impact_failed = 0
        self._origin: Origin = origin
        self._clock = clock
        self._buffer: deque[ModelCallRow | ExecutionRow] = deque(maxlen=buffer)
        self._open: dict[str, ExecutionRow] = {}
        self._tallies: dict[str, _Tally] = {}
        self._tally_limit = buffer
        self._flushing = asyncio.Lock()
        self._dropped_at: deque[datetime] = deque(maxlen=1_000)
        self._dropped = 0
        self._last_error: str | None = None
        self._last_sent_at: datetime | None = None

    @property
    def name(self) -> str:
        return "usage"

    @property
    def accepts_content(self) -> bool:
        return False

    def export(self, record: TraceRecord) -> None:
        if record.type == "execution_started":
            row = execution_started(record, origin=self._origin)
            self._open[record.request_id] = row
            self._open_tally(record.request_id, record.at)
            self._push(row)
        elif record.type == "model_call":
            opened = self._open.get(record.request_id)
            call = call_row(
                record,
                assistant=opened.assistant if opened else None,
                subject=opened.subject if opened else None,
                origin=self._origin,
            )
            tally = self._tallies.get(record.request_id)
            if tally is not None:
                tally.calls.append(call)
            self._push(call)
        elif record.type == "execution_finished":
            opened = self._open.pop(record.request_id, None)
            if opened is not None:
                self._push(execution_finished(opened, record))
            finished = self._tallies.get(record.request_id)
            if finished is not None:
                finished.finished_at = record.at
        self._expire(record.at)

    def _push(self, row: ModelCallRow | ExecutionRow) -> None:
        if len(self._buffer) == self._buffer.maxlen:
            self._dropped += 1
            self._dropped_at.append(self._clock.now())
        self._buffer.append(row)

    def _expire(self, now: datetime) -> None:
        """Execução aberta há mais de 1 h não espera mais as chamadas dela (R30), nem o pedido do uso (ADR-067)."""
        stale = [rid for rid, row in self._open.items() if now - row.started_at > EXECUTION_TTL]
        for rid in stale:
            del self._open[rid]
        for rid in [rid for rid, tally in self._tallies.items() if _expired(tally, now)]:
            del self._tallies[rid]

    def _open_tally(self, request_id: str, at: datetime) -> None:
        while len(self._tallies) >= self._tally_limit:
            finished = next((rid for rid, tally in self._tallies.items() if tally.finished_at is not None), None)
            if finished is None:
                finished = next(iter(self._tallies))
                logger.warning(
                    "uso: teto de %s execuções abertas; a mais antiga fica sem uso na resposta", len(self._tallies)
                )
            del self._tallies[finished]
        self._tallies[request_id] = _Tally(started_at=at)

    def take_calls(self, request_id: str) -> tuple[ModelCallRow, ...] | None:
        """As chamadas da execução, retiradas (ADR-067). `None` se a execução não abriu aqui ou já expirou."""
        tally = self._tallies.pop(request_id, None)
        return None if tally is None else tuple(tally.calls)

    def replace_subject(self, subject: str, pseudonym: str) -> int:
        """Troca o subject pelo pseudônimo no que ainda está na memória (ADR-067, item 6): execuções abertas, o lote não
        gravado e as entradas de uso. Uma chamada que chega depois sai já com o pseudônimo. Devolve quantas linhas do
        lote mudaram."""
        for rid, row in self._open.items():
            if row.subject == subject:
                self._open[rid] = dataclasses.replace(row, subject=pseudonym)
        changed = 0
        for index, buffered in enumerate(self._buffer):
            if buffered.subject == subject:
                self._buffer[index] = dataclasses.replace(buffered, subject=pseudonym)
                changed += 1
        for tally in self._tallies.values():
            tally.calls = [
                dataclasses.replace(call, subject=pseudonym) if call.subject == subject else call
                for call in tally.calls
            ]
        return changed

    async def flush(self, store: UsageStore | None = None) -> None:
        """Grava o lote. `store` troca o armazenamento só desta gravação: a 011 passa o da sessão da linha de comando,
        em que o pool de serviço não abre (R13 da 011). Serializado: quem chama durante uma gravação espera ela
        terminar, e só então grava o que sobrou — o apagamento conta com isso (ADR-067, item 6)."""
        async with self._flushing:
            await self._flush(store)

    async def _flush(self, store: UsageStore | None) -> None:
        if not self._buffer:
            return
        batch = list(self._buffer)
        self._buffer.clear()
        calls = [self._estimate(row) for row in batch if isinstance(row, ModelCallRow)]
        executions = [row for row in batch if isinstance(row, ExecutionRow)]
        try:
            await (store or self._store).append(calls, executions)
        except Exception as error:
            self._dropped += len(batch)
            self._dropped_at.extend([self._clock.now()] * min(len(batch), 1_000))
            self._last_error = f"{type(error).__name__}: {error}"[:300]
            logger.warning("uso: %s linhas descartadas (%s)", len(batch), type(error).__name__)
            return
        self._last_sent_at = self._clock.now()

    def _estimate(self, row: ModelCallRow) -> ModelCallRow:
        if self._estimator is None or not eligible(row):
            return row
        try:
            impact = self._estimator.estimate(row.provider, row.model, row.output_tokens, row.duration_ms / 1000)
        except Exception as error:
            self._impact_failed += 1
            logger.warning("impacto: estimativa falhou para %s/%s (%s)", row.provider, row.model, type(error).__name__)
            return row
        return dataclasses.replace(row, impact=impact, impact_tried=True)

    def stats(self) -> DestinationStats:
        return DestinationStats(
            impact_failed=self._impact_failed,
            queued=len(self._buffer),
            dropped=self._dropped,
            dropped_at=tuple(self._dropped_at),
            last_error=self._last_error,
            last_sent_at=self._last_sent_at,
        )


def _expired(tally: _Tally, now: datetime) -> bool:
    if tally.finished_at is not None:
        return now - tally.finished_at > FINISHED_TALLY_TTL
    return now - tally.started_at > EXECUTION_TTL
