"""ADR-067 — o uso de uma requisição (puro) e as chamadas guardadas pelo destino de uso: subject copiado da execução,
retirada única, expiração com a execução e teto de entradas."""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from trace_testkit import finished, model_call, started

from axon_ai.observability.adapters.memory import FixedClock, InMemoryUsageStore
from axon_ai.observability.adapters.usage import UsageDestination
from axon_ai.observability.api import Price, RequestUsage
from axon_ai.observability.domain.records import to_record
from axon_ai.observability.domain.usage import key_of, needs_price, request_usage
from axon_ai.observability.domain.usage_records import ModelCallRow

pytestmark = pytest.mark.us5

AT = datetime(2026, 10, 10, 15, tzinfo=UTC)


def _row(**fields: object) -> ModelCallRow:
    values: dict[str, object] = {
        "request_id": "r1",
        "at": AT,
        "origin": "production",
        "assistant": "geral",
        "provider": "openrouter",
        "model": "a",
        "role": "generation",
        "input_tokens": 100,
        "output_tokens": 10,
        "duration_ms": 1.0,
    }
    return ModelCallRow(**(values | fields))  # type: ignore[arg-type]


def _price(provider: str = "ollama", model: str = "b") -> Price:
    return Price(
        provider=provider,
        model=model,
        usd_per_mtok_in=Decimal("1"),
        usd_per_mtok_out=Decimal("4"),
        effective_from=date(2026, 1, 1),
        created_by="user:root",
        created_at=AT,
    )


def test_key_por_subject() -> None:
    assert key_of(_row(subject="user:ana"), "subject") == "user:ana"
    assert key_of(_row(), "subject") is None
    assert key_of(_row(subject="user:ana"), "assistant") == "geral"


def test_uso_soma_o_informado_e_a_tabela() -> None:
    calls = [
        _row(reported_cost=Decimal("0.0001")),
        _row(provider="ollama", model="b", input_tokens=1_000_000, output_tokens=250_000),
    ]
    assert needs_price(calls)
    assert request_usage(calls, [_price()], tz="UTC") == RequestUsage(
        calls=2, input_tokens=1_000_100, output_tokens=250_010, cost=Decimal("2.000100"), priced=True
    )


def test_uso_sem_preco_fica_parcial_ou_nulo() -> None:
    informed = _row(reported_cost=Decimal("0.0001"))
    unpriced = _row(provider="ollama", model="b")
    assert not needs_price([informed])
    partial = request_usage([informed, unpriced], [], tz="UTC")
    assert partial is not None and partial.cost == Decimal("0.000100") and not partial.priced
    nothing = request_usage([unpriced], [], tz="UTC")
    assert nothing is not None and nothing.cost is None and not nothing.priced
    assert request_usage([], [], tz="UTC") is None


def test_chamada_que_falhou_sem_tokens_nao_pede_preco() -> None:
    usage = request_usage([_row(input_tokens=0, output_tokens=0, failed=True)], [], tz="UTC")
    assert usage == RequestUsage(calls=1, input_tokens=0, output_tokens=0, cost=Decimal("0.000000"), priced=True)


def _destination(buffer: int = 100) -> UsageDestination:
    return UsageDestination(store=InMemoryUsageStore(), origin="production", clock=FixedClock(AT), buffer=buffer)


def test_destino_copia_o_subject_e_guarda_as_chamadas_ate_a_retirada() -> None:
    destination = _destination()
    destination.export(to_record(started(request_id="r1", subject="user:ana"), AT))
    destination.export(to_record(model_call(request_id="r1"), AT))
    destination.export(to_record(model_call(request_id="r1"), AT))
    destination.export(to_record(model_call(request_id="sem-execucao"), AT))
    calls = destination.take_calls("r1")
    assert calls is not None and len(calls) == 2 and {call.subject for call in calls} == {"user:ana"}
    assert destination.take_calls("r1") is None
    assert destination.take_calls("sem-execucao") is None


def test_destino_expira_e_tem_teto() -> None:
    destination = _destination(buffer=2)
    for request_id in ("a", "b", "c"):
        destination.export(to_record(started(request_id=request_id), AT))
    assert destination.take_calls("a") is None  # a mais antiga saiu pelo teto
    assert destination.take_calls("b") == ()
    destination.export(to_record(model_call(request_id="z"), AT + timedelta(hours=2)))
    assert destination.take_calls("c") is None  # expirou com a execução


def test_execucao_terminada_sai_primeiro_no_teto_e_expira_em_minutos() -> None:
    destination = _destination(buffer=2)
    destination.export(to_record(started(request_id="aberta"), AT))
    destination.export(to_record(started(request_id="terminada"), AT))
    destination.export(to_record(finished(request_id="terminada"), AT))
    destination.export(to_record(started(request_id="nova"), AT))
    assert destination.take_calls("terminada") is None  # saiu a terminada, não a aberta mais antiga
    assert destination.take_calls("aberta") == ()
    destination.export(to_record(finished(request_id="nova"), AT))
    destination.export(to_record(model_call(request_id="outra"), AT + timedelta(minutes=6)))
    assert destination.take_calls("nova") is None  # terminada há mais de 5 min


def test_apagamento_troca_o_subject_da_execucao_aberta_e_do_lote() -> None:
    """ADR-067, item 6: a chamada que chega depois do apagamento já sai com o pseudônimo."""
    destination = _destination()
    destination.export(to_record(started(request_id="r1", subject="user:ana"), AT))
    destination.export(to_record(model_call(request_id="r1"), AT))
    assert destination.replace_subject("user:ana", "deleted:0123456789abcdef") == 2  # a execução e a chamada no lote
    destination.export(to_record(model_call(request_id="r1"), AT))
    destination.export(to_record(finished(request_id="r1"), AT))
    calls = destination.take_calls("r1")
    assert calls is not None and {call.subject for call in calls} == {"deleted:0123456789abcdef"}
    store = destination._store
    asyncio.run(destination.flush())
    assert {row.subject for row in store.calls} == {"deleted:0123456789abcdef"}  # type: ignore[attr-defined]
    assert {row.subject for row in store.executions.values()} == {"deleted:0123456789abcdef"}  # type: ignore[attr-defined]


def test_flush_espera_a_gravacao_em_curso() -> None:
    """Um `flush` chamado durante outro só volta depois que o lote em gravação foi gravado (ADR-067, item 6)."""

    class SlowStore(InMemoryUsageStore):
        def __init__(self) -> None:
            super().__init__()
            self.release = asyncio.Event()

        async def append(self, calls: Any, executions: Any) -> None:
            await self.release.wait()
            await super().append(calls, executions)

    async def scenario() -> None:
        store = SlowStore()
        destination = UsageDestination(store=store, origin="production", clock=FixedClock(AT))
        destination.export(to_record(started(request_id="r1", subject="user:ana"), AT))
        first = asyncio.create_task(destination.flush())
        await asyncio.sleep(0)
        second = asyncio.create_task(destination.flush())
        await asyncio.sleep(0.01)
        assert not second.done()
        store.release.set()
        await asyncio.gather(first, second)
        assert store.executions

    asyncio.run(scenario())
