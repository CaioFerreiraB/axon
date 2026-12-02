"""ADR-068 ponta a ponta, no perfil `test` e sem rede: a chave de integração (`svc:integra`, só `keys`) emite a chave de
uma pessoa em `user:integra/<id>`, essa chave conversa com um Assistant liberado ao grupo `integra`, e a integração lê
só o uso do namespace dela, gerencia só as chaves dele e não alcança mais nada da administração."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest
from bootstrap_testkit import ASSISTANT, MODEL, PUBLICO, USER_ASSISTANTS_E_ADMIN, MemoryConfig, write_config
from fastapi.testclient import TestClient

from axon_ai.bootstrap.profiles import TEST_API_KEY, TEST_KEYS_API_KEY, TEST_KEYS_GROUP
from axon_ai.bootstrap.wiring import platform
from axon_ai.llm.adapters.fake import ScriptedProvider

pytestmark = pytest.mark.us15

COST = 0.0005
INTEGRADO: Final = "integrado"
ASSISTANTS: Final = f"""
assistants:
  {ASSISTANT}:{PUBLICO}
    flow: chat
    packs: [generic]
    models:
      generation: ollama/{MODEL}
      allow: ["ollama/*"]
  {INTEGRADO}:
    visibility: private
    auth:
      schemes: [api_key]
      allow: ["group:{TEST_KEYS_GROUP}"]
    flow: chat
    packs: [generic]
    models:
      generation: ollama/{MODEL}
      allow: ["ollama/*"]
{USER_ASSISTANTS_E_ADMIN}"""


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _ask(client: TestClient, key: str) -> dict[str, object]:
    question = {"model": INTEGRADO, "messages": [{"role": "user", "content": "qual é a capital?"}]}
    answer = client.post("/private/v1/chat/completions", headers=_bearer(key), json=question)
    assert answer.status_code == 200, answer.text
    usage = answer.json()["x_axon"]["usage"]
    assert isinstance(usage, dict)
    return usage


def test_a_integracao_emite_conversa_le_o_uso_e_gerencia_so_o_namespace(tmp_path: Path) -> None:
    provider = ScriptedProvider(name="ollama", content="Brasília", cost=COST, reports_cost=True)
    config = MemoryConfig(write_config(tmp_path, assistants=ASSISTANTS))
    plataforma = platform(config=config, overrides={"providers": {"ollama": provider}})
    assert plataforma.ok, plataforma.report.render()
    integra, admin = _bearer(TEST_KEYS_API_KEY), _bearer(TEST_API_KEY)

    with TestClient(plataforma.app) as client:
        issued = client.post(
            "/admin/v1/keys",
            headers=integra,
            json={"subject": "user:integra/p1", "groups": [TEST_KEYS_GROUP], "label": "pessoa 1"},
        )
        assert issued.status_code == 201, issued.text
        pessoa = issued.json()
        assert (pessoa["subject"], pessoa["scopes"], pessoa["groups"]) == (
            "user:integra/p1",
            ["inference"],
            [TEST_KEYS_GROUP],
        )

        # A chave da pessoa conversa; a da integração, sem `inference`, não.
        usage = _ask(client, pessoa["key"])
        assert Decimal(str(usage["cost"])) > 0
        sem_inferencia = client.post(
            "/private/v1/chat/completions",
            headers=integra,
            json={"model": INTEGRADO, "messages": [{"role": "user", "content": "oi"}]},
        )
        assert sem_inferencia.status_code in (403, 404)

        # Uma conversa fora do namespace, pela chave do admin, não aparece no uso da integração.
        outra = client.post("/admin/v1/keys", headers=admin, json={"subject": "user:ana"})
        assert outra.status_code == 201, outra.text
        client.post(
            "/private/v1/chat/completions",
            headers=_bearer(outra.json()["key"]),
            json={"model": ASSISTANT, "messages": [{"role": "user", "content": "oi"}]},
        )
        client.portal.call(plataforma.trace.flush)  # type: ignore[union-attr]

        report = client.get("/admin/v1/usage", headers=integra, params={"by": "subject"})
        assert report.status_code == 200, report.text
        rows = {row["key"]: row for row in report.json()["totals"]}
        assert set(rows) == {"user:integra/p1"}
        assert Decimal(rows["user:integra/p1"]["cost"]) == Decimal(str(usage["cost"]))
        admin_rows = client.get("/admin/v1/usage", headers=admin, params={"by": "subject"}).json()["totals"]
        assert {row["key"] for row in admin_rows} >= {"user:integra/p1", "user:ana"}

        # Gestão: só as chaves do namespace.
        listed = client.get("/admin/v1/keys", headers=integra).json()["data"]
        assert [key["key_id"] for key in listed] == [pessoa["key_id"]]
        alheia = outra.json()["key_id"]
        assert client.delete(f"/admin/v1/keys/{alheia}", headers=integra).status_code == 404
        assert client.post(f"/admin/v1/keys/{alheia}/rotate", headers=integra).status_code == 404

        # Emissões fora das regras: 422 nomeando o campo.
        for body, param in (
            ({"subject": "user:ana"}, "subject"),
            ({"subject": "user:integra/p2", "scopes": ["users"]}, "scopes"),
            ({"subject": "user:integra/p2", "groups": ["chefia"]}, "groups"),
        ):
            refused = client.post("/admin/v1/keys", headers=integra, json=body)
            assert refused.status_code == 422, refused.text
            assert refused.json()["error"]["param"] == param

        # O resto da administração não existe para ela.
        for method, path in (
            ("GET", "/admin/v1/prices"),
            ("GET", "/admin/v1/assistants"),
            ("GET", "/admin/v1/users"),
            ("GET", "/admin/v1/impact"),
            ("GET", "/private/v1/admin/keys"),
        ):
            assert client.request(method, path, headers=integra).status_code == 404, path

        rotated = client.post(f"/admin/v1/keys/{pessoa['key_id']}/rotate", headers=integra)
        assert rotated.status_code == 200, rotated.text
        revoked = client.delete(f"/admin/v1/keys/{pessoa['key_id']}", headers=integra)
        assert revoked.status_code == 200 and revoked.json()["revoked_at"] is not None
        sem_chave = client.post(
            "/private/v1/chat/completions",
            headers=_bearer(rotated.json()["key"]),
            json={"model": INTEGRADO, "messages": [{"role": "user", "content": "oi"}]},
        )
        assert sem_chave.status_code == 401
