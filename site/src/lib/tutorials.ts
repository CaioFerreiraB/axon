// Os tutoriais de um idioma, em ordem. O id do glob é `<idioma>/<nome>`.
import { getCollection } from "astro:content";
import type { Lang } from "../i18n/ui";

export async function tutorials(lang: Lang) {
  const all = await getCollection("tutorials");
  return all
    .filter((entry: { id: string }) => entry.id.startsWith(`${lang}/`))
    .sort(
      (a: { data: { order: number; kind: string } }, b: { data: { order: number; kind: string } }) =>
        (a.data.kind === b.data.kind ? 0 : a.data.kind === "concept" ? -1 : 1) || a.data.order - b.data.order,
    );
}

export function slug(id: string): string {
  return id.split("/").pop() ?? id;
}
