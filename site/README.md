# Site público do Axon

Site estático (Astro) publicado no GitHub Pages em <https://caioferreirab.github.io/axon/>: a home da plataforma, os
tutoriais, a referência da API e a página dos agents, em pt-BR (padrão) e inglês.

A referência da API é gerada do documento OpenAPI da spec 008 ([ADR-066](../docs/adr/ADR-066-documento-openapi-escrito-a-mao.md)):
`npm run openapi` roda `axon openapi` no workspace `axon-ai/` e grava `src/data/openapi.json`, que fica fora do git. A
CI do site (`.github/workflows/site.yml`) faz o mesmo a cada push na `main` que toca a API ou o site.

```bash
source ~/.nvm/nvm.sh && nvm use   # Node 24
npm ci
npm run openapi                   # precisa do uv e do workspace axon-ai
npm run dev                       # http://localhost:4321/axon/
npm run build                     # dist/, com o índice da busca (Pagefind)
npm run check-links               # todo link interno existe
```

A direção visual é "O caminho do sinal" (`.impeccable/surfaces/axon-site.md`), com o comp aprovado em
`.impeccable/mocks/site/caminho-do-sinal.dc.html`.

A página "O pack de escotismo, por dentro" (`/agents/escotismo/`) lê `src/data/scouting.json`, um retrato versionado do
pack privado `axon-scouting` (taxonomia, papéis, contagens do grafo e o subgrafo do exemplo; nenhum texto de documento).
A CI não lê o pack, então o retrato é regenerado à mão quando o pack muda, na máquina de quem tem o submódulo:

```bash
uv run --no-project --with pyyaml python scripts/scouting-snapshot.py ../axon-scouting
```

