-- Quem pediu (ADR-067): o subject do Principal da execução, copiado para cada chamada. Nulo nas linhas de antes desta
-- migração — no relatório por subject, elas formam a linha "não registrado". O apagamento de uma conta troca o valor
-- pelo pseudônimo (ADR-058/059); os números ficam.
ALTER TABLE observability.model_calls ADD COLUMN subject text;
ALTER TABLE observability.executions ADD COLUMN subject text;
CREATE INDEX model_calls_subject_at ON observability.model_calls (subject, at);
