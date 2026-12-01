"""ADR-067 ponta a ponta, no perfil `test` e sem rede: duas chaves `user:` conversam, uma sem streaming e outra com.
Cada resposta traz o próprio uso em `x_axon.usage`, com o custo que o provider simulado informa, e o relatório da
administração por subject soma o mesmo que as respostas; `subject=` isola uma pessoa."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

from bootstrap_testkit import ASSISTANT, MemoryConfig, write_config
from fastapi.testclient import TestClient

from axon_ai.bootstrap.profiles import TEST_API_KEY
from axon_ai.bootstrap.wiring import platform
from axon_ai.llm.adapters.fake import ScriptedProvider

COST = 0.0005
QUESTION = {"model": ASSISTANT, "messages": [{"role": "user", "content": "qual é a capital?"}]}


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _key(client: TestClient, subject: str) -> str:
    issued = client.post("/admin/v1/keys", headers=_bearer(TEST_API_KEY), json={"subject": subject})
    assert issued.status_code == 201, issued.text
    return str(issued.json()["key"])


def _last_chunk(text: str) -> dict[str, Any]:
    chunks = [json.loads(line[6:]) for line in text.splitlines() if line.startswith("data: {")]
    return next(chunk for chunk in reversed(chunks) if chunk.get("choices") and chunk["choices"][0]["finish_reason"])


def test_uso_por_resposta_e_por_subject(tmp_path: Path) -> None:
    provider = ScriptedProvider(
        name="ollama", content="Brasília", deltas=("Bras", "ília"), cost=COST, reports_cost=True
    )
    plataforma = platform(config=MemoryConfig(write_config(tmp_path)), overrides={"providers": {"ollama": provider}})
    assert plataforma.ok, plataforma.report.render()

    with TestClient(plataforma.app) as client:
        ana, bia = _key(client, "user:ana"), _key(client, "user:bia")

        complete = client.post("/private/v1/chat/completions", headers=_bearer(ana), json=QUESTION)
        assert complete.status_code == 200, complete.text
        body = complete.json()
        usage = body["x_axon"]["usage"]
        assert usage["currency"] == "USD" and usage["priced"] is True and usage["calls"] >= 1
        assert Decimal(usage["cost"]) == Decimal(str(COST)) * usage["calls"]
        assert body["usage"] == {
            "prompt_tokens": usage["input_tokens"],
            "completion_tokens": usage["output_tokens"],
            "total_tokens": usage["input_tokens"] + usage["output_tokens"],
        }

        streamed = client.post("/private/v1/chat/completions", headers=_bearer(bia), json=QUESTION | {"stream": True})
        assert streamed.status_code == 200, streamed.text
        streamed_usage = _last_chunk(streamed.text)["x_axon"]["usage"]
        assert streamed_usage["priced"] is True and Decimal(streamed_usage["cost"]) > 0

        client.portal.call(plataforma.trace.flush)  # type: ignore[union-attr]
        admin = _bearer(TEST_API_KEY)
        report = client.get("/admin/v1/usage", headers=admin, params={"by": "subject"}).json()
        rows = {row["key"]: row for row in report["totals"]}
        assert report["query"]["by"] == "subject"
        for subject, answered in (("user:ana", usage), ("user:bia", streamed_usage)):
            row = rows[subject]
            assert (row["input_tokens"], row["output_tokens"]) == (answered["input_tokens"], answered["output_tokens"])
            assert Decimal(row["cost"]) == Decimal(answered["cost"])

        only_ana = client.get("/admin/v1/usage", headers=admin, params={"subject": "user:ana"}).json()
        assert only_ana["query"]["subject"] == "user:ana"
        assert Decimal(only_ana["total_cost"]) == Decimal(usage["cost"])

        invalid = client.get("/admin/v1/usage", headers=admin, params={"subject": "ana"})
        assert invalid.status_code == 422 and invalid.json()["error"]["param"] == "subject"
