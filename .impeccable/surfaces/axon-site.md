---
version: 1
slug: "axon-site"
primary_target: "site"
related_targets: ["brand-kit"]
---

# Site público — superfície

Escopo: o site estático em `site/` (Astro, GitHub Pages): home, tutoriais, referência da API e agents, em pt-BR
(padrão) e inglês. Modos: a home é Persuade; tutoriais e referência da API são Read; agents é Persuade com seletor.
Público: quem avalia uma plataforma de agentes para instalar (técnicos, desktop primeiro, celular legível) e quem já
instalou e consulta a API. Tarefa: entender o que o Axon faz e chegar ao primeiro Assistant; achar uma rota da API em
segundos. A home fala só da plataforma, nunca de um pack de domínio.

## Direction contract

THESIS: O caminho do sinal — uma requisição atravessa a plataforma como um impulso num axônio; recusa o site de SaaS
genérico de cartões com ícone e o gradiente decorativo.

OWN-WORLD: Dois temas, o padrão pelo sistema e um botão que grava a escolha (pedido do mantenedor, 2026-12-01): a noite
(#0B0F19 com tinta clara, destaque de texto #93B4FB) e a névoa (branco e #F8FAFC com tinta #111827, destaque #1D4ED8,
símbolo no degradê de axon-symbol-light). Nos dois, o fio azul da marca (#3882F6) é o sinal e o violeta (#8B5CF6) só
ferramentas e agents. Mona Sans (largura variável) para tudo, JetBrains Mono
só para código, rotas, YAML e valores. Fios de 1px, nós arredondados, pulsos que percorrem o grafo.

STORY: Da ideia à execução: o pedido entra pela API, o Assistant decide o flow, ferramentas e modelos respondem por
papel, tudo fica no trace; a configuração viva mostra o YAML virando plataforma, e a console escolhe dentro do que o
deploy permite.

FIRST VIEWPORT: Navegação (lockup, links, PT/EN, GitHub); à esquerda "Da ideia à execução." com os dois CTAs; à direita
o cartão do `POST /v1/chat/completions` e o grafo do sinal com o pulso animado até o stream SSE e o trace.

CHROME: busca (Pagefind, índice por idioma; "/" ou Ctrl/⌘+K) e botão de tema na navegação; no celular, o idioma vai
para o menu.

SEQUENCE: camadas (Assistants, Flows, Ferramentas, Modelos, Observação) → diagrama de arquitetura em blocos (controller,
packs, gateway) → configuração viva (`assistants.yaml` comentado, mapa de zonas) → console (lista de capacidades e a
tela Uso e custo inclinada, claro/escuro) → início rápido → rodapé.

FORM: direção escolhida pelo mantenedor entre três mockups (2026-12-01): "O caminho do sinal", versão 1 com o diagrama
em blocos; comp em `.impeccable/mocks/site/caminho-do-sinal.dc.html`. seed: none (direção fixada pelo usuário)

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
