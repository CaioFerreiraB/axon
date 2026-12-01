// Site público do Axon (GitHub Pages; ADR-066 para a referência da API).
import mdx from "@astrojs/mdx";
import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://caioferreirab.github.io",
  base: "/axon",
  trailingSlash: "always",
  integrations: [mdx()],
  markdown: {
    shikiConfig: { themes: { light: "github-light-high-contrast", dark: "github-dark-dimmed" }, wrap: false },
  },
  build: { format: "directory" },
});
