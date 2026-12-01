"""O documento OpenAPI da 008 (ADR-066): escrito à mão em `openapi/`, juntado aqui e servido em `/openapi.json`.

`document.yaml` é a base (informação, marcas, componentes comuns). Cada outro arquivo é um fragmento com os prefixos em
que as rotas dele são montadas: o carregador repete cada caminho em cada prefixo, com um `operationId` por superfície, o
esquema de autenticação da superfície (`SCHEMES_OF_SURFACE` da 003) e `x-axon-surface`. A conformidade com a app montada
é de `tests/http/contract/test_openapi_document.py`.
"""

from __future__ import annotations

import copy
import importlib.metadata
from importlib.resources import files
from typing import Any, Final

import yaml

FRAGMENTS: Final = ("inference", "user", "operation", "mcp", "admin")
"""A ordem dos caminhos no documento: a referência do site segue esta ordem."""

SURFACES: Final = {"/v1": "public", "/private/v1": "private", "/admin/v1": "admin"}
"""Prefixo → superfície."""

SECURITY: Final[dict[str, list[dict[str, list[str]]]]] = {
    "public": [{"oidc": []}],
    "private": [{"apiKey": []}],
    "admin": [{"oidc": []}, {"apiKey": []}],
}
"""A pública aceita só OIDC; a privada, só chave; a de administração, os dois (003 `SCHEMES_OF_SURFACE`, ADR-031)."""

METHODS: Final = frozenset({"get", "put", "post", "delete", "patch", "head", "options", "trace"})


class OpenApiFragmentError(ValueError):
    """Um fragmento malformado ou que repete um caminho ou componente: erro de quem escreveu o documento."""


def openapi_document(version: str | None = None) -> dict[str, Any]:
    """O documento inteiro, novo a cada chamada. `version` padrão: a da distribuição `axon-ai` instalada."""
    document = _read("document")
    document["info"]["version"] = version or _core_version()
    paths: dict[str, Any] = {}
    components: dict[str, dict[str, Any]] = document.setdefault("components", {})
    for name in FRAGMENTS:
        fragment = _read(name)
        prefixes = fragment.get("prefixes")
        if not prefixes or any(prefix not in SURFACES for prefix in prefixes):
            raise OpenApiFragmentError(f"{name}.yaml: prefixes precisa listar superfícies de {sorted(SURFACES)}")
        for position, prefix in enumerate(prefixes):
            surface = SURFACES[prefix]
            for path, item in fragment.get("paths", {}).items():
                full = prefix + path
                if full in paths:
                    raise OpenApiFragmentError(f"{name}.yaml: caminho repetido {full}")
                paths[full] = _surface_item(item, surface=surface, suffix="" if position == 0 else surface)
        for kind, entries in fragment.get("components", {}).items():
            section = components.setdefault(kind, {})
            for key, value in entries.items():
                if key in section:
                    raise OpenApiFragmentError(f"{name}.yaml: componente repetido {kind}/{key}")
                section[key] = value
    document["paths"] = paths
    return document


def _surface_item(item: dict[str, Any], *, surface: str, suffix: str) -> dict[str, Any]:
    copied = copy.deepcopy(item)
    for method, operation in copied.items():
        if method not in METHODS:
            continue
        if suffix:
            operation["operationId"] = operation["operationId"] + suffix.capitalize()
        operation["x-axon-surface"] = surface
        operation.setdefault("security", copy.deepcopy(SECURITY[surface]))
    return copied


def _read(name: str) -> dict[str, Any]:
    text = files("axon_ai.http.adapters").joinpath("openapi", f"{name}.yaml").read_text(encoding="utf-8")
    loaded = yaml.safe_load(text)
    if not isinstance(loaded, dict):
        raise OpenApiFragmentError(f"{name}.yaml não é um mapa")
    return loaded


def _core_version() -> str:
    try:
        return importlib.metadata.version("axon-ai")
    except importlib.metadata.PackageNotFoundError:  # pragma: no cover - só fora de uma instalação
        return "0.0.0"
