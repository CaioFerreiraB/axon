"""US16 — chaves delegadas (ADR-068): a chave `svc:<s>` com `keys` emite e gerencia chaves de inferência em
`user:<s>/<id>`, com grupos que ela tem; o OIDC não chega a esse namespace."""

from __future__ import annotations

import pytest
from assistants_testkit import T0, access_service, claims

from axon_ai.assistants.api import (
    ApiKeyInfo,
    Conflict,
    NotFound,
    Principal,
    RequestRejected,
    delegated_prefix,
)
from axon_ai.assistants.domain.access import OidcClaims, principal_from_claims
from axon_ai.assistants.domain.delegation import check_delegated_issue, owns

pytestmark = pytest.mark.us16

ADMIN_GROUP = "operadores"
GRIS = Principal(
    subject="svc:gris", scheme="api_key", groups=frozenset({"gris", "leitores"}), scopes=frozenset({"keys"})
)
OUTRO = Principal(subject="svc:outro", scheme="api_key", groups=frozenset({"gris"}), scopes=frozenset({"keys"}))
ADMIN = Principal(
    subject="svc:ops", scheme="api_key", groups=frozenset({ADMIN_GROUP}), scopes=frozenset({"admin", "inference"})
)


# --- política pura ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("principal", "expected"),
    [
        (GRIS, "user:gris/"),
        (Principal(subject="svc:gris", scheme="api_key", scopes=frozenset({"inference"})), None),
        (Principal(subject="user:ana", scheme="api_key", scopes=frozenset({"keys"})), None),
        (Principal(subject="user:ana", scheme="oidc"), None),
    ],
)
def test_delegated_prefix(principal: Principal, expected: str | None) -> None:
    assert delegated_prefix(principal) == expected


def test_emissao_valida() -> None:
    check_delegated_issue(
        GRIS, subject="user:gris/p-1", groups=frozenset({"gris"}), scopes=None, admin_group=ADMIN_GROUP
    )
    check_delegated_issue(
        GRIS, subject="user:gris/ana.b@x+1", groups=frozenset(), scopes=["inference"], admin_group=ADMIN_GROUP
    )


@pytest.mark.parametrize(
    ("subject", "groups", "scopes", "field"),
    [
        ("user:ana", (), None, "subject"),
        ("user:outro/p1", (), None, "subject"),
        ("svc:gris/p1", (), None, "subject"),
        ("user:gris/", (), None, "subject"),
        ("user:gris/-p1", (), None, "subject"),
        ("user:gris/a/b", (), None, "subject"),
        ("user:gris/p1", (), ["users"], "scopes"),
        ("user:gris/p1", (), ["inference", "keys"], "scopes"),
        ("user:gris/p1", ("chefia",), None, "groups"),
        ("user:gris/p1", (ADMIN_GROUP,), None, "groups"),
    ],
)
def test_emissao_recusada(subject: str, groups: tuple[str, ...], scopes: list[str] | None, field: str) -> None:
    with pytest.raises(RequestRejected) as error:
        check_delegated_issue(GRIS, subject=subject, groups=frozenset(groups), scopes=scopes, admin_group=ADMIN_GROUP)
    assert error.value.field == field


def test_posse_pelo_prefixo_e_pelo_teto() -> None:
    def info(subject: str, *, groups: tuple[str, ...] = (), scopes: tuple[str, ...] = ("inference",)) -> ApiKeyInfo:
        return ApiKeyInfo(
            key_id="0" * 16,
            subject=subject,
            groups=frozenset(groups),
            created_at=T0,
            scopes=frozenset(scopes),  # type: ignore[arg-type]
        )

    def owned(actor: Principal, key: ApiKeyInfo) -> bool:
        return owns(actor, key, admin_group=ADMIN_GROUP)

    assert owned(GRIS, info("user:gris/p1"))
    assert owned(GRIS, info("user:gris/p1", groups=("gris",)))
    assert not owned(GRIS, info("user:gris"))
    assert not owned(GRIS, info("user:grisalho/p1"))
    assert not owned(OUTRO, info("user:gris/p1"))
    assert not owned(ADMIN, info("user:gris/p1"))
    # Acima do teto da emissão delegada, mesmo no namespace (revisão do PR #29).
    assert not owned(GRIS, info("user:gris/p1", scopes=("inference", "users")))
    assert not owned(GRIS, info("user:gris/p1", scopes=("keys",)))
    assert not owned(GRIS, info("user:gris/p1", groups=("chefia",)))
    gris_admin = Principal(
        subject="svc:gris", scheme="api_key", groups=frozenset({"gris", ADMIN_GROUP}), scopes=frozenset({"keys"})
    )
    assert not owns(gris_admin, info("user:gris/p1", groups=(ADMIN_GROUP,)), admin_group=ADMIN_GROUP)


def test_oidc_com_barra_no_subject_e_recusado() -> None:
    assert principal_from_claims(claims("gris/p1"), now=T0, config=OidcClaims()) is None
    assert principal_from_claims(claims("ana"), now=T0, config=OidcClaims()) is not None


# --- serviço ---------------------------------------------------------------------------------------------------------


async def test_a_delegada_emite_lista_rotaciona_e_revoga_so_o_namespace() -> None:
    service = access_service(admin_group=ADMIN_GROUP)
    alheia = await service.issue(actor=ADMIN, subject="user:ana")
    de_outro = await service.issue(actor=OUTRO, subject="user:outro/p1")
    issued = await service.issue(actor=GRIS, subject="user:gris/p1", groups=["group:gris"], label="p1")
    assert issued.info.scopes == frozenset({"inference"})
    assert issued.info.groups == frozenset({"gris"})

    assert [info.key_id for info in await service.keys(actor=GRIS)] == [issued.info.key_id]
    assert {info.key_id for info in await service.keys(actor=ADMIN)} == {
        alheia.info.key_id,
        de_outro.info.key_id,
        issued.info.key_id,
    }

    rotated = await service.rotate(actor=GRIS, key_id=issued.info.key_id)
    assert rotated.plaintext != issued.plaintext
    revoked = await service.revoke(actor=GRIS, key_id=issued.info.key_id)
    assert revoked.revoked_at is not None
    with pytest.raises(Conflict):
        await service.rotate(actor=GRIS, key_id=issued.info.key_id)

    for key_id in (alheia.info.key_id, de_outro.info.key_id, "f" * 16):
        with pytest.raises(NotFound):
            await service.revoke(actor=GRIS, key_id=key_id)
        with pytest.raises(NotFound):
            await service.rotate(actor=GRIS, key_id=key_id)


async def test_a_delegada_nao_alcanca_chave_mais_poderosa_no_namespace() -> None:
    """O operador emite no namespace uma chave acima do teto: a delegada não a lista, não a revoga e não recebe o
    segredo dela numa rotação."""
    service = access_service(admin_group=ADMIN_GROUP)
    for kwargs in (
        {"scopes": ["inference", "users"]},
        {"groups": [ADMIN_GROUP], "scopes": ["inference", "admin"]},
        {"groups": ["chefia"]},
    ):
        forte = await service.issue_as_operator(subject="user:gris/p9", **kwargs)
        assert await service.keys(actor=GRIS) == []
        with pytest.raises(NotFound):
            await service.rotate(actor=GRIS, key_id=forte.info.key_id)
        with pytest.raises(NotFound):
            await service.revoke(actor=GRIS, key_id=forte.info.key_id)
        assert (await service.keys(actor=ADMIN))[-1].active


async def test_a_delegada_nao_emite_fora_das_regras() -> None:
    service = access_service(admin_group=ADMIN_GROUP)
    for kwargs in (
        {"subject": "user:ana"},
        {"subject": "user:gris/p1", "scopes": ["keys"]},
        {"subject": "user:gris/p1", "groups": ["chefia"]},
    ):
        with pytest.raises(RequestRejected):
            await service.issue(actor=GRIS, **kwargs)
    assert await service.keys(actor=GRIS) == []


async def test_keys_em_chave_de_usuario_nao_alcanca_nada() -> None:
    service = access_service(admin_group=ADMIN_GROUP)
    usuario = Principal(subject="user:ana", scheme="api_key", scopes=frozenset({"keys"}))
    with pytest.raises(NotFound):
        await service.keys(actor=usuario)
    with pytest.raises(NotFound):
        await service.issue(actor=usuario, subject="user:ana/p1")


async def test_o_admin_concede_keys_so_a_sistema() -> None:
    service = access_service(admin_group=ADMIN_GROUP)
    issued = await service.issue(actor=ADMIN, subject="svc:gris", groups=["gris"], scopes=["keys"])
    assert issued.info.scopes == frozenset({"keys"})
    with pytest.raises(RequestRejected) as error:
        await service.issue(actor=ADMIN, subject="user:ana", scopes=["keys"])
    assert error.value.field == "scopes"
    principal = await service.authenticate(surface="private", credential=issued.plaintext)
    assert principal is not None and delegated_prefix(principal) == "user:gris/"
