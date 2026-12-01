// Leitura do documento OpenAPI da 008 (ADR-066) para a referência do site. O documento é gerado na build por
// `axon openapi` (npm run openapi; na CI, o workflow do site) e não é versionado.
import raw from "../data/openapi.json";
import type { Lang } from "../i18n/ui";

type Json = Record<string, any>;
export const doc = raw as Json;

export const METHODS = ["get", "post", "put", "patch", "delete"] as const;

export interface Operation {
  id: string;
  method: string;
  path: string;
  surface: "public" | "private" | "admin";
  tag: string;
  op: Json;
}

/** Uma operação como aparece no site: as rotas idênticas em mais de uma superfície ficam juntas. */
export interface Entry {
  id: string;
  tag: string;
  method: string;
  op: Json;
  routes: Operation[];
}

export interface TagInfo {
  name: string;
  slug: string;
  group: string;
  tag: Json;
  entries: Entry[];
}

const SURFACE_SUFFIX = /(Private|Admin)$/;

export function operations(): Operation[] {
  const found: Operation[] = [];
  for (const [path, item] of Object.entries(doc.paths as Json)) {
    for (const method of METHODS) {
      const op = (item as Json)[method];
      if (!op) continue;
      const merged = { ...op, parameters: [...((item as Json).parameters ?? []), ...(op.parameters ?? [])] };
      found.push({ id: op.operationId, method: method.toUpperCase(), path, surface: op["x-axon-surface"], tag: op.tags[0], op: merged });
    }
  }
  return found;
}

export function tags(): TagInfo[] {
  const ops = operations();
  const groups = (doc["x-tagGroups"] ?? []) as Json[];
  return (doc.tags as Json[]).map((tag) => {
    const entries: Entry[] = [];
    for (const operation of ops.filter((o) => o.tag === tag.name)) {
      const base = operation.id.replace(SURFACE_SUFFIX, "");
      const existing = entries.find((e) => e.id === base);
      if (existing) existing.routes.push(operation);
      else entries.push({ id: base, tag: tag.name, method: operation.method, op: operation.op, routes: [operation] });
    }
    const group = groups.find((g) => (g.tags as string[]).includes(tag.name));
    return { name: tag.name, slug: tag.name, group: group?.name ?? "", tag, entries };
  });
}

export function groupLabel(name: string, lang: Lang): string {
  const group = ((doc["x-tagGroups"] ?? []) as Json[]).find((g) => g.name === name);
  return lang === "en" ? (group?.["x-en"] ?? name) : name;
}

/** O título curto de um grupo de rotas. */
export function tagTitle(tag: Json, lang: Lang): string {
  return (lang === "en" ? tag["x-en-title"] : tag["x-title"]) ?? tag.name;
}

/** O texto no idioma da página: `x-en*` no inglês, o principal no pt-BR. */
export function text(node: Json | undefined, key: "description" | "summary", lang: Lang): string {
  if (!node) return "";
  if (lang === "en") {
    const en = key === "summary" ? node["x-en-summary"] : (node["x-en-description"] ?? node["x-en"]);
    if (typeof en === "string") return en;
  }
  return typeof node[key] === "string" ? node[key] : "";
}

/** Segue um `$ref` interno (`#/components/...`). */
export function resolve(node: Json | undefined): Json | undefined {
  let current = node;
  const seen = new Set<string>();
  while (current && typeof current.$ref === "string") {
    if (seen.has(current.$ref)) break;
    seen.add(current.$ref);
    current = current.$ref
      .slice(2)
      .split("/")
      .reduce((acc: Json | undefined, key: string) => acc?.[key], doc);
  }
  return current;
}

export function refName(node: Json | undefined): string | undefined {
  return typeof node?.$ref === "string" ? node.$ref.split("/").pop() : undefined;
}

/** Um exemplo plausível a partir do esquema, quando o documento não traz um. */
export function exampleOf(schema: Json | undefined, depth = 0): unknown {
  const s = resolve(schema);
  if (!s || depth > 6) return null;
  if (s.example !== undefined) return s.example;
  if (s.const !== undefined) return s.const;
  if (s.default !== undefined) return s.default;
  if (s.enum) return s.enum[0];
  if (s.allOf) return Object.assign({}, ...s.allOf.map((part: Json) => exampleOf(part, depth + 1) ?? {}));
  if (s.oneOf) return exampleOf(s.oneOf[0], depth + 1);
  const type = Array.isArray(s.type) ? s.type.find((t: string) => t !== "null") : s.type;
  if (type === "object" || s.properties) {
    const out: Json = {};
    for (const [key, value] of Object.entries((s.properties ?? {}) as Json)) out[key] = exampleOf(value, depth + 1);
    return out;
  }
  if (type === "array") return [exampleOf(s.items, depth + 1)].filter((v) => v !== null);
  if (type === "integer") return 0;
  if (type === "number") return 0;
  if (type === "boolean") return false;
  if (s.format === "date-time") return "2026-11-30T12:00:00Z";
  if (s.format === "date") return "2026-11-30";
  if (type === "string") return "string";
  return null;
}

export function requestBody(op: Json): { schema?: Json; example?: unknown } | undefined {
  const body = resolve(op.requestBody);
  const media = body?.content?.["application/json"];
  if (!media) return undefined;
  return { schema: media.schema, example: media.example ?? exampleOf(media.schema) };
}

export function slugOf(entry: Entry): string {
  return entry.id.replace(/([a-z])([A-Z])/g, "$1-$2").toLowerCase();
}

/** Markdown mínimo das descrições: parágrafos, listas, `código` e **negrito**. */
export function markdown(source: string): string {
  const escape = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const inline = (s: string) =>
    escape(s)
      .replace(/`([^`]+)`/g, "<code>$1</code>")
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  return source
    .trim()
    .split(/\n\s*\n/)
    .map((block) => {
      const lines = block.split("\n");
      if (lines.every((l) => /^\s*- /.test(l) || /^\s{2,}\S/.test(l))) {
        const items: string[] = [];
        for (const line of lines) {
          if (/^\s*- /.test(line)) items.push(line.replace(/^\s*- /, ""));
          else items[items.length - 1] += ` ${line.trim()}`;
        }
        return `<ul>${items.map((i) => `<li>${inline(i)}</li>`).join("")}</ul>`;
      }
      return `<p>${inline(lines.join(" "))}</p>`;
    })
    .join("");
}
