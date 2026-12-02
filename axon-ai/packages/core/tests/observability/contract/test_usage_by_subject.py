"""ADR-067 — uso por quem pediu e por resposta (memória e Postgres): o relatório agrupa e filtra por subject, as linhas
de antes ficam numa linha sem subject, o uso de uma resposta sai pela regra de custo do relatório e o apagamento troca o
subject pelo pseudônimo sem mudar os números."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from conftest import Stores
from trace_testkit import finished, model_call, started

from axon_ai.observability.adapters.memory import FixedClock, InMemoryTraceBackend
from axon_ai.observability.adapters.usage import UsageDestination
from axon_ai.observability.api import InvalidQuery, RequestUsage, UsageQuery
from axon_ai.observability.service import SubjectPseudonymizer, TraceService, UsageService

pytestmark = pytest.mark.us5

AT = datetime(2026, 10, 10, 15, tzinfo=UTC)
DAY = date(2026, 10, 10)
PSEUDONYM = "deleted:0123456789abcdef"


def _platform(stores: Stores) -> tuple[TraceService, UsageDestination, UsageService]:
    destination = UsageDestination(store=stores.usage, origin="production", clock=FixedClock(AT))
    primary = InMemoryTraceBackend()
    trace = TraceService(exporter=primary, reader=primary, clock=FixedClock(AT), destinations=(destination,))
    usage = UsageService(store=stores.usage, prices=stores.prices, clock=FixedClock(AT), tallies=destination)
    return trace, destination, usage


def _run(trace: TraceService, request_id: str, subject: str | None, *calls: dict[str, object]) -> None:
    trace.emit(started(request_id=request_id, subject=subject))
    for call in calls:
        trace.emit(model_call(request_id=request_id, provider="openrouter", model="a", **call))
    trace.emit(finished(request_id=request_id))


def _query(**fields: object) -> UsageQuery:
    return UsageQuery(start=DAY, end=DAY, **fields)  # type: ignore[arg-type]


async def test_agrupa_e_filtra_por_subject_com_as_linhas_antigas_sem_subject(stores: Stores) -> None:
    trace, _, usage = _platform(stores)
    _run(trace, "r1", "user:ana", {"input_tokens": 100, "output_tokens": 10, "cost_usd": 0.001})
    _run(trace, "r2", "user:ana", {"input_tokens": 50, "output_tokens": 5, "cost_usd": 0.0005})
    _run(trace, "r3", "user:bia", {"input_tokens": 20, "output_tokens": 2, "cost_usd": 0.0002})
    _run(trace, "r4", None, {"input_tokens": 7, "output_tokens": 1, "cost_usd": 0.0001})  # antes do ADR-067
    await trace.flush()

    report = await usage.report(_query(by="subject"))
    rows = {row.key: row for row in report.totals}
    assert set(rows) == {"user:ana", "user:bia", None}
    assert (rows["user:ana"].requests, rows["user:ana"].input_tokens, rows["user:ana"].cost) == (
        2,
        150,
        Decimal("0.001500"),
    )
    assert rows[None].input_tokens == 7
    by_model = await usage.report(_query(by="model"))
    assert report.total_cost == by_model.total_cost == Decimal("0.001800")

    only_ana = await usage.report(_query(by="model", subject="user:ana"))
    ((key, row),) = ((row.key, row) for row in only_ana.totals)
    assert key == "openrouter/a" and row.requests == 2 and only_ana.total_cost == Decimal("0.001500")
    assert (await usage.report(_query(by="subject", subject="user:ninguem"))).totals == ()


def test_subject_fora_do_formato_e_recusado() -> None:
    for subject in ("ana", "user:", "grupo:x", "user:a b"):
        with pytest.raises(InvalidQuery) as error:
            _query(subject=subject)
        assert error.value.field == "subject"
    with pytest.raises(InvalidQuery):
        _query(by="pessoa")


async def test_uso_da_resposta_pelo_custo_informado_e_retirado_uma_vez(stores: Stores) -> None:
    trace, _, usage = _platform(stores)
    trace.emit(started(request_id="r1", subject="user:ana"))
    trace.emit(
        model_call(
            request_id="r1",
            role="controller",
            provider="openrouter",
            model="a",
            input_tokens=300,
            output_tokens=20,
            cost_usd=0.0004,
        )
    )
    trace.emit(
        model_call(
            request_id="r1", provider="openrouter", model="a", input_tokens=900, output_tokens=150, cost_usd=0.00123
        )
    )
    # a 008 pede o uso ao receber o evento final, antes do `execution_finished`
    taken = await usage.take("r1")
    assert taken == RequestUsage(calls=2, input_tokens=1200, output_tokens=170, cost=Decimal("0.001630"), priced=True)
    assert await usage.take("r1") is None
    assert await usage.take("desconhecida") is None


async def test_uso_da_resposta_pela_tabela_de_precos_e_sem_preco(stores: Stores) -> None:
    trace, _, usage = _platform(stores)
    trace.emit(started(request_id="sem-preco", subject="user:ana"))
    trace.emit(model_call(request_id="sem-preco", provider="ollama", model="b", input_tokens=10, output_tokens=5))
    assert await usage.take("sem-preco") == RequestUsage(
        calls=1, input_tokens=10, output_tokens=5, cost=None, priced=False
    )

    await usage.add_price(
        provider="ollama",
        model="b",
        usd_per_mtok_in=Decimal("2"),
        usd_per_mtok_out=Decimal("10"),
        effective_from=date(2026, 1, 1),
        actor="user:root",
    )
    trace.emit(started(request_id="com-preco", subject="user:ana"))
    trace.emit(
        model_call(request_id="com-preco", provider="ollama", model="b", input_tokens=1_000_000, output_tokens=100_000)
    )
    taken = await usage.take("com-preco")
    assert taken is not None and taken.cost == Decimal("3.000000") and taken.priced


async def test_apagamento_troca_o_subject_e_mantem_os_numeros(stores: Stores) -> None:
    trace, _, usage = _platform(stores)
    _run(trace, "r1", "user:ana", {"input_tokens": 100, "output_tokens": 10, "cost_usd": 0.001})
    _run(trace, "r2", "user:bia", {"input_tokens": 20, "output_tokens": 2, "cost_usd": 0.0002})
    await trace.flush()

    eraser = SubjectPseudonymizer(prices=stores.prices, settings=stores.settings, usage=stores.usage)
    report = await eraser.erase_subject("user:ana", pseudonym=PSEUDONYM)
    assert report.usage_rows == 2  # a chamada e a execução
    rows = {row.key: row.input_tokens for row in (await usage.report(_query(by="subject"))).totals}
    assert rows == {PSEUDONYM: 100, "user:bia": 20}
    assert (await eraser.erase_subject("user:ana", pseudonym=PSEUDONYM)).usage_rows == 0


async def test_filtra_pelo_namespace_de_uma_chave_delegada(stores: Stores) -> None:
    """ADR-068: `subject_prefix` deixa só os subjects que começam com ele, sem curinga, e soma ao `subject`."""
    trace, _, usage = _platform(stores)
    _run(trace, "r1", "user:gris/p1", {"input_tokens": 10, "output_tokens": 1, "cost_usd": 0.001})
    _run(trace, "r2", "user:gris/p2", {"input_tokens": 20, "output_tokens": 2, "cost_usd": 0.002})
    _run(trace, "r3", "user:grisalho/p1", {"input_tokens": 40, "output_tokens": 4, "cost_usd": 0.004})
    _run(trace, "r4", "user:g_is/p1", {"input_tokens": 80, "output_tokens": 8, "cost_usd": 0.008})
    _run(trace, "r5", "svc:gris", {"input_tokens": 160, "output_tokens": 16, "cost_usd": 0.016})
    _run(trace, "r6", None, {"input_tokens": 7, "output_tokens": 1, "cost_usd": 0.0001})
    await trace.flush()

    report = await usage.report(_query(by="subject", subject_prefix="user:gris/"))
    assert {row.key for row in report.totals} == {"user:gris/p1", "user:gris/p2"}
    assert report.total_cost == Decimal("0.003000")
    # `_` não é curinga: `user:g_is/` não alcança `user:gris/…`.
    assert {row.key for row in (await usage.report(_query(by="subject", subject_prefix="user:g_is/"))).totals} == {
        "user:g_is/p1"
    }

    one = await usage.report(_query(by="subject", subject="user:gris/p2", subject_prefix="user:gris/"))
    assert [row.key for row in one.totals] == ["user:gris/p2"]
    outside = await usage.report(_query(by="subject", subject="user:grisalho/p1", subject_prefix="user:gris/"))
    assert outside.totals == ()


def test_prefixo_fora_do_formato_e_recusado() -> None:
    for prefix in ("gris/", "user:", "user:a b/"):
        with pytest.raises(InvalidQuery) as error:
            _query(subject_prefix=prefix)
        assert error.value.field == "subject"
