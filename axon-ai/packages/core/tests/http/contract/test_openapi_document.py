"""O documento OpenAPI da 008 confere com a app montada (ADR-066; FR-055, research R73).

O documento é escrito à mão em `http/adapters/openapi/`; esta suíte é o que o mantém verdadeiro. Uma rota nova sem
documento, um caminho documentado que não existe, um escopo diferente do declarado na rota, ou um texto sem a versão em
inglês do site falham aqui, não no site.
"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from openapi_spec_validator import validate
from scopes_kit import mounted_routes, scopes_kit

from axon_ai.http.adapters.openapi import SURFACES, openapi_document

PREFIXES = tuple(SURFACES)
METHODS = frozenset({"get", "put", "post", "delete", "patch"})


@pytest.fixture(scope="module")
def app() -> Any:
    return scopes_kit().platform.app


@pytest.fixture(scope="module")
def document() -> dict[str, Any]:
    return openapi_document()


def _operations(document: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (method.upper(), path): operation
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in METHODS
    }


def test_o_documento_e_um_openapi_valido(document: dict[str, Any]) -> None:
    validate(document)
    assert document["openapi"].startswith("3.1")
    assert document["info"]["title"] == "Axon"


def test_cada_rota_montada_esta_documentada_e_vice_versa(app: Any, document: dict[str, Any]) -> None:
    mounted = {(route.method, route.path) for route in mounted_routes(app, *PREFIXES)}
    documented = set(_operations(document))
    assert sorted(mounted - documented) == [], "rotas sem documento"
    assert sorted(documented - mounted) == [], "documento sem rota"


def test_os_escopos_documentados_sao_os_da_rota(app: Any, document: dict[str, Any]) -> None:
    operations = _operations(document)
    differ: dict[str, tuple[list[str], list[str]]] = {}
    for route in mounted_routes(app, *PREFIXES):
        operation = operations.get((route.method, route.path))
        declared = sorted(route.scopes or ())
        if operation is not None and declared != operation.get("x-axon-scopes", []):
            differ[f"{route.method} {route.path}"] = (declared, operation.get("x-axon-scopes", []))
    assert differ == {}


def test_cada_operacao_tem_id_unico_superficie_e_seguranca(document: dict[str, Any]) -> None:
    operations = _operations(document)
    ids = [operation["operationId"] for operation in operations.values()]
    assert len(ids) == len(set(ids))
    for (_method, path), operation in operations.items():
        prefix = next(p for p in PREFIXES if path.startswith(p + "/"))
        assert operation["x-axon-surface"] == SURFACES[prefix]
        assert operation["security"]
        assert operation["tags"]
        assert operation["summary"] and operation["x-en-summary"]


def _untranslated(node: Any, where: str = "#") -> list[str]:
    missing: list[str] = []
    if isinstance(node, dict):
        for key, companions in (("description", ("x-en", "x-en-description")), ("summary", ("x-en-summary",))):
            if isinstance(node.get(key), str) and not any(c in node for c in companions):
                missing.append(f"{where}/{key}")
        for key, value in node.items():
            if key in {"properties", "paths", "schemas", "parameters", "responses", "headers", "content"} or not (
                key.startswith("x-") or key in {"description", "summary", "example", "examples"}
            ):
                missing += _untranslated(value, f"{where}/{key}")
    elif isinstance(node, list):
        for index, value in enumerate(node):
            missing += _untranslated(value, f"{where}/{index}")
    return missing


def test_todo_texto_tem_a_versao_em_ingles(document: dict[str, Any]) -> None:
    """O site é bilíngue: a referência em inglês lê `x-en`, `x-en-summary` e `x-en-description`."""
    assert _untranslated(document) == []


def test_a_app_serve_o_documento(app: Any, document: dict[str, Any]) -> None:
    served = TestClient(app).get("/openapi.json")
    assert served.status_code == 200
    assert served.json() == document


def test_cada_marca_tem_titulo_nos_dois_idiomas(document: dict[str, Any]) -> None:
    """O site usa o título curto na navegação e a descrição como subtítulo."""
    used = {operation["tags"][0] for operation in _operations(document).values()}
    declared = {tag["name"]: tag for tag in document["tags"]}
    assert used <= set(declared)
    assert [name for name, tag in declared.items() if not (tag.get("x-title") and tag.get("x-en-title"))] == []
