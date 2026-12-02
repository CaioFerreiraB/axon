"""Adapters em memória do trace (spec 009): backend de teste e relógio fixo.

Todo porta secundária tem adapter em memória (princípio XIII); estes também servem ao perfil de teste da 011 (US3).
"""

from __future__ import annotations

import dataclasses
from collections import defaultdict
from collections.abc import Collection, Sequence
from datetime import date, datetime

from axon_ai.observability.api import (
    ConnectionCheck,
    ImpactGrain,
    Price,
    TraceRecord,
    UsageGrouping,
    UsageOrigin,
)
from axon_ai.observability.domain.impact import aggregate_impact
from axon_ai.observability.domain.usage import aggregate
from axon_ai.observability.domain.usage_records import IMPACT_COLUMNS, eligible
from axon_ai.observability.ports import (
    DestinationSettings,
    DestinationStats,
    ExecutionRow,
    ImpactAggregate,
    ImpactEstimate,
    LangfuseCredentials,
    ModelCallRow,
    UnestimatedCall,
    UsageAggregate,
)


class InMemoryTraceBackend:
    """Escreve e lê em memória, preservando a ordem de emissão por requisição."""

    def __init__(self) -> None:
        self._records: defaultdict[str, list[TraceRecord]] = defaultdict(list)

    def export(self, record: TraceRecord) -> None:
        self._records[record.request_id].append(record)

    def read(self, request_id: str) -> tuple[TraceRecord, ...]:
        return tuple(self._records.get(request_id, ()))


class FixedClock:
    """Relógio fixo: torna o trace determinístico em teste e permite fixar a data no perfil de teste (011 US3)."""

    def __init__(self, instant: datetime) -> None:
        if instant.tzinfo is None or instant.utcoffset() is None:
            raise ValueError("instant precisa ter timezone")
        self._instant = instant

    def now(self) -> datetime:
        return self._instant


# --- Fase 9 (contracts/ports.md, "Fase 9") ----------------------------------------------------------------------------


class RecordingDestination:
    """Destino que só guarda o que recebe — para provar o fan-out e onde o conteúdo vai (SC-007)."""

    def __init__(self, name: str = "gravador", *, accepts_content: bool = False) -> None:
        self._name = name
        self._accepts_content = accepts_content
        self.records: list[TraceRecord] = []
        self.flushes = 0

    @property
    def name(self) -> str:
        return self._name

    @property
    def accepts_content(self) -> bool:
        return self._accepts_content

    def export(self, record: TraceRecord) -> None:
        self.records.append(record)

    async def flush(self) -> None:
        self.flushes += 1

    def stats(self) -> DestinationStats:
        return DestinationStats(queued=0)


class FailingDestination(RecordingDestination):
    """Destino que levanta em todo `export`: a falha precisa ficar nele (R28)."""

    def export(self, record: TraceRecord) -> None:
        raise ConnectionError("destino fora do ar")


class InMemoryUsageStore:
    """Linhas em listas, com a mesma agregação do SQL (`domain/usage.py`)."""

    def __init__(self) -> None:
        self.calls: list[ModelCallRow] = []
        self.executions: dict[str, ExecutionRow] = {}

    async def append(self, calls: Sequence[ModelCallRow], executions: Sequence[ExecutionRow]) -> None:
        self.calls.extend(calls)
        for row in executions:
            self.executions[row.request_id] = row

    async def daily(
        self,
        *,
        start: datetime,
        end: datetime,
        tz: str,
        by: UsageGrouping,
        origin: UsageOrigin,
        subject: str | None = None,
        subject_prefix: str | None = None,
    ) -> UsageAggregate:
        return aggregate(
            self.calls,
            start=start,
            end=end,
            tz=tz,
            by=by,
            origin=origin,
            subject=subject,
            subject_prefix=subject_prefix,
        )

    async def pseudonymize_subject(self, subject: str, pseudonym: str) -> int:
        changed = 0
        for index, row in enumerate(self.calls):
            if row.subject == subject:
                self.calls[index] = dataclasses.replace(row, subject=pseudonym)
                changed += 1
        for request_id, execution in self.executions.items():
            if execution.subject == subject:
                self.executions[request_id] = dataclasses.replace(execution, subject=pseudonym)
                changed += 1
        return changed

    async def impact(
        self, *, start: datetime, end: datetime, tz: str, grain: ImpactGrain, by: UsageGrouping, origin: UsageOrigin
    ) -> ImpactAggregate:
        return aggregate_impact(self.calls, start=start, end=end, tz=tz, grain=grain, by=by, origin=origin)

    async def unestimated(self, limit: int, *, after: int = -1) -> tuple[UnestimatedCall, ...]:
        """O `id` é a posição na lista — a ordem de gravação, como o `bigserial` do Postgres."""
        found = (
            UnestimatedCall(
                id=index,
                provider=row.provider,
                model=row.model,
                output_tokens=row.output_tokens,
                duration_ms=row.duration_ms,
            )
            for index, row in enumerate(self.calls)
            if index > after and eligible(row) and not row.impact_tried
        )
        return tuple(call for _, call in zip(range(limit), found, strict=False))

    async def set_impacts(self, items: Sequence[tuple[int, ImpactEstimate | None]]) -> None:
        for index, estimate in items:
            if 0 <= index < len(self.calls) and not self.calls[index].impact_tried:
                self.calls[index] = dataclasses.replace(self.calls[index], impact=estimate, impact_tried=True)

    async def purge(self, *, before: datetime) -> int:
        kept = [row for row in self.calls if row.at >= before]
        removed = len(self.calls) - len(kept)
        self.calls = kept
        old = [key for key, row in self.executions.items() if row.started_at < before]
        for key in old:
            del self.executions[key]
        return removed + len(old)


class InMemoryPriceStore:
    def __init__(self) -> None:
        self._prices: dict[tuple[str, str, date], Price] = {}

    async def all(self) -> Sequence[Price]:
        return sorted(self._prices.values(), key=lambda p: (p.provider, p.model, p.effective_from))

    async def add(self, price: Price) -> Price:
        self._prices[(price.provider, price.model, price.effective_from)] = price
        return price

    async def pseudonymize(self, subject: str, pseudonym: str) -> int:
        keys = [key for key, price in self._prices.items() if price.created_by == subject]
        for key in keys:
            self._prices[key] = dataclasses.replace(self._prices[key], created_by=pseudonym)
        return len(keys)


class InMemoryDestinationSettingsStore:
    def __init__(self) -> None:
        self._settings = DestinationSettings()

    async def get(self) -> DestinationSettings:
        return self._settings

    async def put(self, settings: DestinationSettings, *, expected_version: int) -> bool:
        if self._settings.version != expected_version:
            return False
        self._settings = settings
        return True

    async def pseudonymize(self, subject: str, pseudonym: str) -> int:
        if self._settings.updated_by != subject:
            return 0
        self._settings = dataclasses.replace(self._settings, updated_by=pseudonym)
        return 1


class RecordingLangfuseTransport:
    """Transporte do Langfuse que só guarda o que receberia, com a resposta do "testar conexão" programável."""

    def __init__(self, *, check: ConnectionCheck | None = None) -> None:
        self.sent: list[TraceRecord] = []
        self.credentials: LangfuseCredentials | None = None
        self.reconfigured = 0
        self.checked: list[LangfuseCredentials] = []
        self._check = check or ConnectionCheck(ok=True, detail="projeto de teste")

    def send(self, record: TraceRecord) -> None:
        if self.credentials is not None:
            self.sent.append(record)

    async def check(self, credentials: LangfuseCredentials) -> ConnectionCheck:
        self.checked.append(credentials)
        return self._check

    def reconfigure(self, credentials: LangfuseCredentials | None) -> None:
        self.reconfigured += 1
        self.credentials = credentials

    async def flush(self) -> None:
        return None

    def shutdown(self) -> None:
        self.credentials = None


class FixedImpactEstimator:
    """Estimador de teste (contracts/ports.md): o mesmo impacto pequeno para todo modelo, salvo os de `unknown` (sem
    par); com `raises`, levanta em toda estimativa."""

    def __init__(self, *, version: str = "teste", unknown: Collection[str] = (), raises: bool = False) -> None:
        self._version = version
        self._unknown = frozenset(unknown)
        self._raises = raises
        self.calls: list[tuple[str, str, int, float]] = []

    @property
    def version(self) -> str:
        return self._version

    def estimate(self, provider: str, model: str, output_tokens: int, latency_s: float) -> ImpactEstimate | None:
        self.calls.append((provider, model, output_tokens, latency_s))
        if self._raises:
            raise RuntimeError("estimador de teste fora do ar")
        if model in self._unknown:
            return None
        values = {column: output_tokens * 1e-9 * (2.0 if column.endswith("_max") else 1.0) for column in IMPACT_COLUMNS}
        return ImpactEstimate(model=f"teste/{model}", match="exact", zone="USA", version=self._version, values=values)
