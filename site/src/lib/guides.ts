// Os guias da referência da API, antes das rotas: o caminho de cada um em cada idioma e o título.
import type { Lang } from "../i18n/ui";

export type GuideId = "auth" | "calls" | "threads";

export const GUIDES: Record<GuideId, Record<Lang, { slug: string; title: string; description: string }>> = {
  auth: {
    pt: { slug: "autenticacao", title: "Autenticação", description: "Como pessoas e sistemas se identificam, as três superfícies e os escopos de chave." },
    en: { slug: "authentication", title: "Authentication", description: "How people and systems identify themselves, the three surfaces and key scopes." },
  },
  calls: {
    pt: { slug: "chamadas", title: "Uma chamada de chat", description: "O caminho de um pedido, do cabeçalho ao último chunk, e o que pode dar errado em cada etapa." },
    en: { slug: "calls", title: "A chat call", description: "The path of a request, from the header to the last chunk, and what can go wrong at each step." },
  },
  threads: {
    pt: { slug: "conversas", title: "Conversas e threads", description: "Como continuar uma conversa, recuperar as mensagens já enviadas e não gravar nada." },
    en: { slug: "threads", title: "Conversations and threads", description: "How to continue a conversation, retrieve messages already sent and store nothing." },
  },
};

export const GUIDE_ORDER: GuideId[] = ["auth", "calls", "threads"];
