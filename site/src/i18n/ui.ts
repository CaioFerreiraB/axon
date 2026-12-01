// Idiomas e caminhos do site. O pt-BR é o padrão, sem prefixo; o inglês fica em /en/. Cada página informa a sua irmã no
// outro idioma, para o seletor PT/EN levar ao mesmo lugar.

export type Lang = "pt" | "en";
export const LANGS: readonly Lang[] = ["pt", "en"];

export type Section = "home" | "tutorials" | "docs" | "agents";

const SECTIONS: Record<Section, Record<Lang, string>> = {
  home: { pt: "", en: "en/" },
  tutorials: { pt: "tutoriais/", en: "en/tutorials/" },
  docs: { pt: "docs/", en: "en/docs/" },
  agents: { pt: "agents/", en: "en/agents/" },
};

/** O caminho absoluto (com o `base` do GitHub Pages) de uma seção, com um resto opcional (`"chat/"`). */
export function href(lang: Lang, section: Section, rest = ""): string {
  const base = import.meta.env.BASE_URL.replace(/\/?$/, "/");
  return `${base}${SECTIONS[section][lang]}${rest}`;
}

/** Um arquivo do diretório `public/`. */
export function asset(path: string): string {
  return `${import.meta.env.BASE_URL.replace(/\/?$/, "/")}${path.replace(/^\//, "")}`;
}

export const REPO = "https://github.com/CaioFerreiraB/axon";
export const DEPLOY_REPO = "https://github.com/CaioFerreiraB/axon-deploy";

export const ui = {
  pt: {
    htmlLang: "pt-BR",
    skip: "Pular para o conteúdo",
    navLabel: "Principal",
    nav: { home: "Plataforma", tutorials: "Tutoriais", docs: "Docs da API", agents: "Agents" },
    langLabel: "Idioma",
    homeLabel: "Axon, início",
    github: "GitHub",
    search: "Buscar",
    searchLabel: "Buscar no site",
    searchPlaceholder: "Buscar rotas, tutoriais, conceitos…",
    searchClose: "Fechar a busca",
    searchUnavailable: "A busca existe no site publicado: o índice é gerado na build (npm run build).",
    theme: "Tema",
    themeLight: "Usar o tema claro",
    themeDark: "Usar o tema escuro",
    footer: {
      tagline: "Projete, conecte e execute sistemas agênticos.",
      license: "Código aberto sob a licença MIT.",
      product: "Produto",
      resources: "Recursos",
      repo: "Repositório",
      deploy: "Modelo de instalação",
      changelog: "Decisões (ADRs)",
    },
    copy: "Copiar",
    copied: "Copiado",
    onThisPage: "Nesta página",
  },
  en: {
    htmlLang: "en",
    skip: "Skip to content",
    navLabel: "Main",
    nav: { home: "Platform", tutorials: "Tutorials", docs: "API docs", agents: "Agents" },
    langLabel: "Language",
    homeLabel: "Axon, home",
    github: "GitHub",
    search: "Search",
    searchLabel: "Search the site",
    searchPlaceholder: "Search routes, tutorials, concepts…",
    searchClose: "Close search",
    searchUnavailable: "Search works on the published site: the index is built with npm run build.",
    theme: "Theme",
    themeLight: "Use the light theme",
    themeDark: "Use the dark theme",
    footer: {
      tagline: "Design, connect and run agentic systems.",
      license: "Open source under the MIT license.",
      product: "Product",
      resources: "Resources",
      repo: "Repository",
      deploy: "Installation template",
      changelog: "Decisions (ADRs)",
    },
    copy: "Copy",
    copied: "Copied",
    onThisPage: "On this page",
  },
} as const;

export type Ui = (typeof ui)[Lang];
