// Os tutoriais, um MDX por idioma em content/tutorials/<pt|en>/. `pair` é o nome do mesmo tutorial no outro idioma.
import { defineCollection } from "astro:content";
import { glob } from "astro/loaders";
import { z } from "astro/zod";

const tutorials = defineCollection({
  loader: glob({ pattern: "**/*.mdx", base: "./src/content/tutorials" }),
  schema: z.object({
    title: z.string(),
    description: z.string(),
    order: z.number(),
    minutes: z.number(),
    pair: z.string(),
    icon: z.enum(["terminal", "file", "message", "plug", "package", "layout", "users", "bot", "activity", "server", "lock"]),
    /** `concept` explica uma ideia; `guide` faz uma tarefa. A lista mostra os conceitos primeiro. */
    kind: z.enum(["concept", "guide"]).default("guide"),
  }),
});

export const collections = { tutorials };
