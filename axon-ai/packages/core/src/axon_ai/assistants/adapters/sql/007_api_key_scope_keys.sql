-- Escopo `keys` das chaves delegadas (spec 003 US15, ADR-068): o conjunto fechado ganha `keys`. A restrição da 006 não
-- tem nome declarado; o Postgres a chama `api_keys_scopes_check`, e esta a troca pela mesma, com o escopo novo.
ALTER TABLE assistants.api_keys DROP CONSTRAINT api_keys_scopes_check;
ALTER TABLE assistants.api_keys
    ADD CONSTRAINT api_keys_scopes_check
    CHECK (scopes <@ '{inference,users,admin,keys}'::text[] AND cardinality(scopes) > 0);
