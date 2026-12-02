# ADR-068 — Um sistema integrado emite as chaves das pessoas num namespace próprio, com o escopo `keys`

- **Status:** Aceita · 2026-12-01. O mantenedor aprovou na integração com o Gris, que autentica as pessoas por conta
  própria e precisa de uma chave por pessoa sem receber a administração.
- **Specs afetadas:**
  - [003-core-assistants-access](../../specs/003-core-assistants-access/spec.md): o escopo `keys`, a emissão e a gestão
    delegadas no seam *API Key Admin* (US16), o subject OIDC sem `/` e a migração `007`.
  - [008-core-http-api](../../specs/008-core-http-api/spec.md): `keys` nas rotas de chaves e de uso de `/admin/v1`
    (US15) e o relatório de uso restrito ao namespace.
  - [009-core-observability-evaluation](../../specs/009-core-observability-evaluation/spec.md): o filtro
    `subject_prefix` do *Usage Report*.
  - [011-core-bootstrap](../../specs/011-core-bootstrap/spec.md): `axon keys create --scope keys` e a credencial
    `TEST_KEYS_API_KEY` do perfil `test`.
  - [013-core-admin-console](../../specs/013-core-admin-console/spec.md): o escopo na criação da chave e os grupos
    repassáveis.
- **Refina:** o ADR-057 (um quarto escopo, que entra sem o grupo de administração como o `users`) e o ADR-067 (o uso por
  subject, lido por quem não administra).

## Contexto

O Gris é um sistema com autenticação própria que leva o Axon às pessoas dele. Cada pessoa deveria conversar com a própria
chave, para que o Axon separe as conversas, aplique o limite de requisições por pessoa e registre o uso dela (ADR-067).
Mudar a autenticação do Gris para o OIDC do Axon está fora de questão.

Hoje, emitir chave e ler o relatório de uso exigem o escopo `admin`, que só a CLI concede e só junto com o grupo de
administração (ADR-057, item 3). Com ele, o Gris sobreporia Assistants, trocaria o Langfuse, revogaria qualquer chave e
poderia emitir chaves de qualquer `user:` com qualquer grupo: passaria a ser o administrador da instalação. A alternativa
sem mudança, uma chave só para todo mundo, empurra para o Gris a separação das conversas, o limite por pessoa e o uso por
pessoa.

## Decisão

1. **Quarto escopo, `keys`.** `Scope = Literal["inference", "users", "admin", "keys"]`; o acréscimo é aditivo (o ADR-057
   previu crescer o `Literal`). `keys` só vale em chave de sistema `svc:<s>`: em `user:` a emissão recusa com
   `RequestRejected(field="scopes")`. Pode ser concedido pela administração (`POST /admin/v1/keys`, console) e pela CLI,
   como o `users`.
2. **Namespace pelo subject.** A chave delegada `svc:<s>` emite só subjects `user:<s>/<id>`, com `<id>` em
   `[A-Za-z0-9][A-Za-z0-9._@+-]{0,127}`. O `/` não aparece em nenhum nome de conta da 012 (`USERNAME_PATTERN`) nem em
   nome de sistema (`NAME_PATTERN`), e o subject OIDC que o contenha passa a ser recusado: só a chave delegada chega a
   esse namespace, e ela não alcança conversas, Assistants `~` nem servidores `~` de nenhuma pessoa da instalação. Recomenda-se
   um `<id>` opaco, nunca o e-mail, porque ele aparece no uso e no trace.
3. **O que a chave emitida leva.** Só `{inference}` (outro escopo é 422 em `scopes`) e grupos contidos nos grupos da
   própria chave delegada, nunca o de administração (422 em `groups`). Os grupos da chave do sistema são, portanto, os
   que ele pode repassar; o Assistant que o sistema usa libera esse grupo na ACL.
4. **Gestão restrita ao namespace e ao teto.** A chave delegada lista, revoga e rotaciona só as chaves cujo subject
   começa com `user:<s>/` **e** que cabem no teto do item 3 (só `inference`, grupos que ela tem, nunca o de
   administração). A de fora responde `NotFound`, como a inexistente. Uma chave mais poderosa que o operador emita no
   namespace fica fora do alcance dela: a rotação nunca lhe entrega um segredo acima do que ela poderia emitir. A posse vem do prefixo, sem coluna nova: trocar a
   chave do sistema por outra `svc:<s>` mantém a gestão.
5. **Uso restrito ao namespace.** `GET /admin/v1/usage` aceita a chave delegada, e a 008 força
   `subject_prefix = "user:<s>/"` no `UsageQuery`. O filtro `subject=` continua valendo dentro do prefixo; fora dele, o
   relatório sai vazio. A comparação é pelo começo do texto, sem `LIKE`.
6. **Entrada pela regra do ADR-057.** As rotas `GET/POST /admin/v1/keys`, `DELETE /admin/v1/keys/{id}`,
   `POST /admin/v1/keys/{id}/rotate` e `GET /admin/v1/usage` declaram `{keys, admin}`. A chave `keys` entra sem o grupo de
   administração, como a `users` nas rotas de contas, e não alcança nenhuma outra rota (404 de rota inexistente). As
   rotas de chaves da superfície privada (`/private/v1/admin/keys`) continuam só `admin`.

## Alternativas rejeitadas

*Dar `admin` ao sistema.* Resolve a emissão, mas entrega a instalação inteira e permite emitir chave em nome de qualquer
pessoa, com qualquer grupo.

*Emitir para contas existentes da 012, fora do grupo de administração.* Ligaria a chave à conta, e o apagamento em
cascata alcançaria os dados. O mantenedor preferiu o namespace: o sistema não precisa criar contas no Axon, e a chave
delegada não alcança os dados de quem usa a plataforma por outro caminho.

*Um cabeçalho "em nome de" (`x-axon-on-behalf-of`) sobre uma chave só.* Mantém uma credencial, mas faz da chave do
sistema uma credencial de todas as pessoas, e o limite por pessoa e o isolamento das conversas dependeriam de um
cabeçalho que o próprio sistema escreve.

*Uma coluna `issued_by` na chave.* O prefixo já diz quem emitiu, e a coluna amarraria a gestão a uma chave em vez de ao
sistema.

*Emissão delegada só pela CLI.* O operador teria de entrar no servidor para integrar um sistema; o poder do `keys` é menor
que o do `users`, que a console já concede.

## Consequências

- O seam *API Key Admin* muda de comportamento para um ator novo (a chave delegada) e o seam *Authenticator* recusa
  subject OIDC com `/`. `delegated_prefix(principal)` é função pura do `api.py` da 003, usada pela 008.
- O *Usage Report* da 009 ganha `UsageQuery.subject_prefix`, aditivo.
- O schema `assistants` ganha a migração `007`, que troca a restrição dos escopos.
- **O apagamento em cascata não alcança subjects delegados** (não há conta). O sistema revoga a chave da pessoa e, para
  não deixar conversas no Axon, manda `x-axon-store: false`. Ficam as linhas de uso, com o `<id>` opaco. Apagar os dados
  de um subject delegado pela API fica para outro ADR, se houver pedido.
- A console oferece "Emitir chaves delegadas" na criação da chave e, com ele marcado, o campo "Grupos repassáveis".
