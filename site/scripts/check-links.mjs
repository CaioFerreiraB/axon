// Confere os links internos do site gerado: todo href para /axon/... precisa existir em dist/, e toda âncora (#id) na
// mesma página ou noutra precisa existir no destino. Sai com 1 nomeando os quebrados.
import { readdirSync, readFileSync, statSync, existsSync } from "node:fs";
import { join } from "node:path";

const DIST = new URL("../dist/", import.meta.url).pathname;
const BASE = "/axon/";
const pages = [];
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) walk(path);
    else if (name.endsWith(".html")) pages.push(path);
  }
};
walk(DIST);

const ids = new Map();
const idsOf = (file) => {
  if (!ids.has(file)) ids.set(file, new Set([...readFileSync(file, "utf8").matchAll(/\sid="([^"]+)"/g)].map((m) => m[1])));
  return ids.get(file);
};
const target = (url) => {
  const rel = url.slice(BASE.length);
  const candidates = [join(DIST, rel), join(DIST, rel, "index.html")];
  return candidates.find((c) => existsSync(c) && statSync(c).isFile());
};

const broken = [];
for (const page of pages) {
  const html = readFileSync(page, "utf8");
  for (const [, href] of html.matchAll(/\shref="([^"]+)"/g)) {
    if (/^(https?:|mailto:|tel:)/.test(href)) continue;
    let [path, hash] = href.split("#");
    let file = page;
    if (path) {
      const absolute = path.startsWith("/") ? path : new URL(path, `http://x${BASE}${page.slice(DIST.length).replace(/index\.html$/, "")}`).pathname;
      if (!absolute.startsWith(BASE)) {
        broken.push(`${page.slice(DIST.length)} → ${href} (fora do base)`);
        continue;
      }
      file = target(absolute);
      if (!file) {
        broken.push(`${page.slice(DIST.length)} → ${href}`);
        continue;
      }
    }
    if (hash && file.endsWith(".html") && !idsOf(file).has(decodeURIComponent(hash))) {
      broken.push(`${page.slice(DIST.length)} → ${href} (âncora)`);
    }
  }
}
console.log(`${pages.length} páginas, ${broken.length} links quebrados`);
for (const b of [...new Set(broken)]) console.log(`  ${b}`);
process.exit(broken.length ? 1 : 0);
