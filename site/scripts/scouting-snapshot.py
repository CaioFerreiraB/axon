"""Retrato do pack de escotismo para a página "por dentro" do site.

O `axon-scouting` é privado e a CI do site não o lê: este script roda na máquina de quem tem o submódulo e grava
`src/data/scouting.json`, versionado. Só estrutura e contagens (taxonomia, papéis, tipos de nó e de aresta, e o
subgrafo do exemplo da Diretoria Regional); nenhum texto de documento, nenhum nome de pessoa.

    python3 scripts/scouting-snapshot.py ../axon-scouting
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(sys.argv[1] if len(sys.argv) > 1 else "../axon-scouting").resolve()
OUT = Path(__file__).resolve().parent.parent / "src" / "data" / "scouting.json"
INDEX = ROOT / "src" / "axon_scouting" / "data" / "index"

roles_src = (ROOT / "src" / "axon_scouting" / "rag" / "graph" / "api.py").read_text(encoding="utf-8")
roles_block = roles_src.split("ROLES: Final[Mapping[str, Role]] = {", 1)[1].split("}", 1)[0]
ROLES = dict(re.findall(r'"([a-z_]+)": "([a-z]+)"', roles_block))

taxonomy = yaml.safe_load((ROOT / "corpus" / "taxonomia.yaml").read_text(encoding="utf-8"))

records_docs = [json.loads(line) for line in (INDEX / "documents.jsonl").open(encoding="utf-8")]
documents = [r["fields"] for r in records_docs]
chunks = sum(1 for _ in (INDEX / "chunks.jsonl").open(encoding="utf-8"))
docs_by_type = Counter(d["document_type"] for d in documents)
docs_by_category = Counter(d["category"] for d in documents)
docs_by_scope = Counter(d["scope"] for d in documents)
current = sum(1 for d in documents if d["status"] == "vigente")


def taxonomy_id(tipo: str) -> str:
    import unicodedata

    plain = unicodedata.normalize("NFKD", tipo).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", plain.replace(".", "")).strip("_")


entries = [
    {
        "categoria": e["categoria"],
        "subcategoria": e.get("subcategoria"),
        "nivel": e.get("nivel"),
        "tipo": e["tipo"],
        "id": taxonomy_id(e["tipo"]),
        "pasta": e["pasta"],
    }
    for e in taxonomy["entries"]
]

kinds: Counter[str] = Counter()
entities: Counter[str] = Counter()
edges: Counter[str] = Counter()
modes: Counter[str] = Counter()
origins: Counter[str] = Counter()
events: Counter[str] = Counter()
dates: list[str] = []
records = {"entity": {}, "version": {}, "unit": {}}
edge_list = []
for line in (INDEX / "graph.jsonl").open(encoding="utf-8"):
    r = json.loads(line)
    kinds[r["kind"]] += 1
    if r["kind"] == "entity":
        entities[r["id"].split(":")[0]] += 1
        records["entity"][r["id"]] = r
    elif r["kind"] == "edge":
        edges[r["type"]] += 1
        origins[r.get("origin", "")] += 1
        if r.get("mode"):
            modes[r["mode"]] += 1
        edge_list.append(r)
    elif r["kind"] == "event":
        events[r["type"]] += 1
        if r.get("date"):
            dates.append(r["date"])
    elif r["kind"] == "version":
        records["version"][r["doc_key"]] = r
    elif r["kind"] == "unit":
        records["unit"][r["unit_id"]] = r

# O exemplo: a vizinhança da Diretoria Regional (a pergunta do ADR-063).
FOCUS = {
    "inst:omme",
    "inst:ueb",
    "inst:regiao_sp",
    "inst:ge_inah",
    "orgao:dr_sp",
    "orgao:ar_sp",
    "orgao:cfr_sp",
    "tipo_orgao:diretoria_regional",
    "tipo_orgao:assembleia_regional",
    "tipo_orgao:comissao_fiscal_regional",
    "tipo_inst:regiao",
}
sample_edges = [
    e
    for e in edge_list
    if (e["from"] in FOCUS and e["to"] in FOCUS)
    or (e["type"] == "SOBRE" and e["to"] == "tipo_orgao:diretoria_regional")
]
sample_units = {e["from"] for e in sample_edges if e["from"] in records["unit"]}
sample_versions = {records["unit"][u]["doc_key"] for u in sample_units}
de_events = Counter(e["to"] for e in edge_list if e["type"] == "DE")
emitted = Counter(e["to"] for e in edge_list if e["type"] == "EMITIDO_POR")
sample = {
    "entities": [
        {"id": i, "name": records["entity"][i]["name"], "events": de_events[i], "emitted": emitted[i]}
        for i in sorted(FOCUS)
        if i in records["entity"]
    ],
    "units": [
        {"id": u, "title": records["unit"][u].get("title"), "doc_key": records["unit"][u]["doc_key"]}
        for u in sorted(sample_units)
    ],
    "versions": [
        {"doc_key": v, "type": records["version"][v].get("type"), "status": records["version"][v].get("status")}
        for v in sorted(sample_versions)
    ],
    "edges": [{"type": e["type"], "from": e["from"], "to": e["to"], "mode": e.get("mode")} for e in sample_edges],
}

# Os documentos de cada folha da taxonomia: a pasta do arquivo (sem o espelho `ocr/`), o título, a data e a vigência.
def folder_of(source_file: str) -> str:
    folder = source_file.rsplit("/", 1)[0]
    return folder[4:] if folder.startswith("ocr/") else folder


leaf_docs = sorted(
    (
        {
            "t": r["fields"]["document_title"],
            "d": r["fields"].get("effective_date") or r["fields"].get("publication_date"),
            "s": r["fields"]["status"],
            "f": folder_of(r["source_file"]),
        }
        for r in records_docs
    ),
    key=lambda d: (d["f"], d["d"] or "", d["t"]),
)
unmatched = sorted({d["f"] for d in leaf_docs if not any(d["f"] == e["pasta"] or d["f"].startswith(e["pasta"] + "/") for e in entries)})
if unmatched:
    raise SystemExit(f"pastas sem entrada na taxonomia: {unmatched}")

snapshot = {
    "built_from": json.loads((INDEX / "manifest.json").read_text(encoding="utf-8"))["build"],
    "corpus": {
        "documents": len(documents),
        "current": current,
        "chunks": chunks,
        "by_type": dict(docs_by_type.most_common()),
        "by_category": dict(docs_by_category.most_common()),
        "by_scope": dict(docs_by_scope.most_common()),
    },
    "roles": ROLES,
    "taxonomy": entries,
    "documents": leaf_docs,
    "graph": {
        "records": dict(kinds),
        "entities": dict(entities.most_common()),
        "edges": dict(edges.most_common()),
        "modes": dict(modes),
        "origins": dict(origins),
        "events": dict(events),
        "events_from": min(dates),
        "events_to": max(dates),
    },
    "sample": sample,
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"{OUT}: {len(documents)} documentos, {chunks} trechos, {kinds['edge']} arestas")
