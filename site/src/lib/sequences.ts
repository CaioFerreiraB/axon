// As sequências dos guias: login de pessoa (OIDC com PKCE), chave de sistema, uma chamada de chat e uma conversa
// continuada. Os nomes de rota e de cabeçalho são os da API (spec 008) e do provedor de identidade (spec 012).
import type { Lang } from "../i18n/ui";

interface Participant {
  id: string;
  label: string;
  sub?: string;
}
interface Step {
  from: string;
  to?: string;
  label: string;
  kind?: "call" | "reply" | "self" | "note";
  tone?: "signal" | "tool" | "muted";
}
export interface SequenceData {
  label: string;
  participants: Participant[];
  steps: Step[];
}

export function oidcSequence(lang: Lang): SequenceData {
  const pt = lang === "pt";
  return {
    label: pt
      ? "Login de uma pessoa: o Open WebUI manda o navegador ao provedor de identidade do Axon com PKCE, a pessoa entra, o Open WebUI troca o código por um token e o repassa à API a cada mensagem, que o verifica pelo JWKS."
      : "A person's login: Open WebUI sends the browser to Axon's identity provider with PKCE, the person signs in, Open WebUI exchanges the code for a token and forwards it to the API with each message, which checks it against the JWKS.",
    participants: [
      { id: "p", label: pt ? "Pessoa" : "Person", sub: pt ? "navegador" : "browser" },
      { id: "w", label: "Open WebUI", sub: pt ? "ou a console" : "or the console" },
      { id: "i", label: pt ? "Identidade" : "Identity", sub: "/oauth2" },
      { id: "a", label: "API", sub: "/v1" },
    ],
    steps: [
      { from: "p", to: "w", label: pt ? "abre o chat" : "opens the chat" },
      { from: "w", to: "i", label: "GET /oauth2/authorize · PKCE" },
      { from: "i", to: "p", label: pt ? "página de login" : "login page", kind: "reply" },
      { from: "p", to: "i", label: pt ? "usuário e senha, ou Google" : "username and password, or Google" },
      { from: "i", to: "w", label: pt ? "código de autorização" : "authorization code", kind: "reply" },
      { from: "w", to: "i", label: "POST /oauth2/token · verifier" },
      { from: "i", to: "w", label: pt ? "access token (aud axon) e renovação" : "access token (aud axon) and refresh", kind: "reply" },
      { from: "w", to: "a", label: "POST /v1/chat/completions · Bearer" },
      { from: "a", label: pt ? "assinatura pelo JWKS, sem rede" : "signature via JWKS, no network", kind: "self", tone: "muted" },
      { from: "a", to: "w", label: pt ? "resposta, ou 404 se não é dele" : "answer, or 404 if not theirs", kind: "reply" },
    ],
  };
}

export function apiKeySequence(lang: Lang): SequenceData {
  const pt = lang === "pt";
  return {
    label: pt
      ? "Chave de um sistema: o operador emite a chave pela CLI ou pela console, a chave em claro aparece uma vez, o sistema a manda na superfície privada e a API confere o hash, o escopo e a lista de acesso do Assistant."
      : "A system's key: the operator issues the key through the CLI or the console, the plain key shows once, the system sends it to the private surface and the API checks the hash, the scope and the Assistant's access list.",
    participants: [
      { id: "o", label: pt ? "Operador" : "Operator", sub: pt ? "CLI ou console" : "CLI or console" },
      { id: "k", label: pt ? "Chaves" : "Keys", sub: pt ? "só o hash" : "hash only" },
      { id: "s", label: pt ? "Sistema" : "System", sub: "SDK" },
      { id: "a", label: "API", sub: "/private/v1" },
    ],
    steps: [
      { from: "o", to: "k", label: "axon keys create --subject svc:app" },
      { from: "k", to: "o", label: pt ? "axn_<id>_<segredo>, uma vez" : "axn_<id>_<secret>, once", kind: "reply" },
      { from: "o", to: "s", label: pt ? "entrega a chave (ambiente)" : "hands over the key (env)", kind: "note" },
      { from: "s", to: "a", label: "POST /private/v1/chat/completions · Bearer axn_…" },
      { from: "a", label: pt ? "hash, escopo inference, ACL" : "hash, inference scope, ACL", kind: "self", tone: "muted" },
      { from: "a", to: "s", label: pt ? "200, ou 401 / 404" : "200, or 401 / 404", kind: "reply" },
    ],
  };
}

export function chatSequence(lang: Lang): SequenceData {
  const pt = lang === "pt";
  return {
    label: pt
      ? "Uma chamada de chat: a API autentica e valida, pede o grant ao módulo de Assistants, espera uma vaga na fila, entrega a execução ao motor, que chama modelos e ferramentas, e devolve cada pedaço como chunk SSE até data: [DONE]."
      : "A chat call: the API authenticates and validates, asks the Assistants module for the grant, waits for a queue slot, hands the execution to the engine, which calls models and tools, and returns each piece as an SSE chunk until data: [DONE].",
    participants: [
      { id: "c", label: pt ? "Cliente" : "Client", sub: "SDK · Open WebUI" },
      { id: "h", label: "API HTTP", sub: "/chat/completions" },
      { id: "g", label: "Assistants", sub: "grant" },
      { id: "q", label: pt ? "Fila" : "Queue", sub: pt ? "vagas" : "slots" },
      { id: "e", label: pt ? "Motor" : "Engine", sub: "flow" },
      { id: "m", label: pt ? "Modelos e tools" : "Models and tools", sub: pt ? "roteador · gateway" : "router · gateway" },
    ],
    steps: [
      { from: "c", to: "h", label: "POST · Bearer · stream: true" },
      { from: "h", label: pt ? "credencial (401) e corpo (400)" : "credential (401) and body (400)", kind: "self", tone: "muted" },
      { from: "h", to: "g", label: pt ? "resolve o Assistant" : "resolve the Assistant" },
      { from: "g", to: "h", label: pt ? "grant, ou 404 / 424 / 429" : "grant, or 404 / 424 / 429", kind: "reply" },
      { from: "h", to: "q", label: pt ? "pede uma vaga" : "asks for a slot" },
      { from: "q", to: "h", label: pt ? "vaga, ou 503 + Retry-After" : "slot, or 503 + Retry-After", kind: "reply" },
      { from: "h", to: "e", label: "run(grant, request)" },
      { from: "e", to: "m", label: pt ? "controller, tools, geração" : "controller, tools, generation", tone: "tool" },
      { from: "m", to: "e", label: pt ? "tokens e resultados" : "tokens and results", kind: "reply", tone: "tool" },
      { from: "e", to: "h", label: pt ? "progresso e tokens" : "progress and tokens", kind: "reply" },
      { from: "h", to: "c", label: pt ? "chunks SSE … data: [DONE]" : "SSE chunks … data: [DONE]", kind: "reply" },
      { from: "h", to: "e", label: pt ? "cada etapa vira evento do trace (req_…)" : "every step becomes a trace event (req_…)", kind: "note" },
    ],
  };
}

export function threadSequence(lang: Lang): SequenceData {
  const pt = lang === "pt";
  return {
    label: pt
      ? "Uma conversa no servidor: a primeira mensagem cria a conversa e devolve o id; as seguintes mandam o id e só a mensagem nova, e a API junta o histórico; a listagem e a leitura devolvem as mensagens guardadas."
      : "A server-side conversation: the first message creates the conversation and returns the id; the next ones send the id and only the new message, and the API joins the history; listing and reading return the stored messages.",
    participants: [
      { id: "c", label: pt ? "Cliente" : "Client" },
      { id: "h", label: "API", sub: "/v1 · /private/v1" },
      { id: "s", label: pt ? "Conversas" : "Conversations", sub: pt ? "do dono" : "the owner's" },
    ],
    steps: [
      { from: "c", to: "h", label: pt ? "POST /chat/completions (sem id)" : "POST /chat/completions (no id)" },
      { from: "h", to: "s", label: pt ? "cria conv_7f2…" : "creates conv_7f2…" },
      { from: "h", to: "c", label: "X-Conversation-Id · x_axon.conversation_id", kind: "reply" },
      { from: "h", to: "s", label: pt ? "grava pergunta e resposta" : "stores question and answer", tone: "muted" },
      { from: "c", to: "h", label: pt ? "POST + conversation_id + só a nova" : "POST + conversation_id + only the new one" },
      { from: "h", to: "s", label: pt ? "lê o histórico" : "reads the history" },
      { from: "s", to: "h", label: pt ? "mensagens anteriores" : "earlier messages", kind: "reply" },
      { from: "h", to: "c", label: pt ? "resposta com o contexto" : "answer with the context", kind: "reply" },
      { from: "c", to: "h", label: "GET /conversations/conv_7f2…" },
      { from: "h", to: "c", label: pt ? "mensagens, citações e imagens" : "messages, citations and images", kind: "reply" },
    ],
  };
}
