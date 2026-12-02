"""Chaves delegadas (ADR-068): a chave `svc:<s>` com o escopo `keys` emite e gerencia chaves de inferência no namespace
`user:<s>/<id>`, com grupos que ela mesma tem. Política pura; o serviço decide quando ela vale (ator que não
administra)."""

from __future__ import annotations

from collections.abc import Collection

from axon_ai.assistants.api import (
    DEFAULT_SCOPES,
    DELEGATED_ID_PATTERN,
    ApiKeyInfo,
    Principal,
    RequestRejected,
    delegated_prefix,
)


def check_delegated_issue(
    actor: Principal,
    *,
    subject: str,
    groups: frozenset[str],
    scopes: Collection[str] | None,
    admin_group: str | None,
) -> None:
    """A emissão que a chave delegada pode fazer, senão `RequestRejected` nomeando o campo. `groups` sem o prefixo
    `group:`, como a chave os guarda. Pressupõe `delegated_prefix(actor)` não nulo."""
    prefix = delegated_prefix(actor)
    if prefix is None:  # pragma: no cover - o serviço só chega aqui com o prefixo
        raise RequestRejected("esta chave não emite chaves", field="subject")
    if not subject.startswith(prefix) or not DELEGATED_ID_PATTERN.fullmatch(subject.removeprefix(prefix)):
        raise RequestRejected(
            f"subject precisa ser '{prefix}<id>', com <id> em {DELEGATED_ID_PATTERN.pattern}: {subject!r}",
            field="subject",
        )
    if scopes is not None and frozenset(scope.strip() for scope in scopes) != DEFAULT_SCOPES:
        raise RequestRejected("a chave delegada só tem o escopo inference", field="scopes")
    if admin_group is not None and admin_group in groups:
        raise RequestRejected("o grupo de administração só é concedido pela linha de comando", field="groups")
    foreign = sorted(groups - actor.groups)
    if foreign:
        raise RequestRejected(
            f"a chave delegada só leva grupos da chave que a emite: {', '.join(foreign)}", field="groups"
        )


def owns(actor: Principal, info: ApiKeyInfo, *, admin_group: str | None) -> bool:
    """A chave é da chave delegada `actor`: está no namespace dela **e** dentro do teto da emissão delegada — só
    `inference`, grupos que `actor` tem, nunca o de administração. Uma chave mais poderosa que o operador emita no
    namespace (pela CLI ou pela administração) fica fora do alcance dela: nem a lista, nem a revoga, nem recebe o
    segredo dela numa rotação."""
    prefix = delegated_prefix(actor)
    if prefix is None or not info.subject.startswith(prefix):
        return False
    if info.scopes != DEFAULT_SCOPES or not info.groups <= actor.groups:
        return False
    return admin_group is None or admin_group not in info.groups
