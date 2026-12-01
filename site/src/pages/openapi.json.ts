// O documento OpenAPI publicado junto com o site (ADR-066), para importar em clientes e geradores.
import { doc } from "../lib/openapi";

export function GET(): Response {
  return new Response(JSON.stringify(doc, null, 2), { headers: { "Content-Type": "application/json" } });
}
