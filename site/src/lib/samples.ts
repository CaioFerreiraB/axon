// Exemplos de código gerados a partir do método, do caminho e do corpo de exemplo. As rotas compatíveis com a OpenAI
// (`x-axon-sdk: openai` no documento) ganham o SDK oficial; as demais, httpx e fetch.

export interface Sample {
  label: string;
  lang: string;
  code: string;
}

export const BASE_URL = "http://localhost:8000";

interface ChatOptions {
  question: string;
  stream?: boolean;
  model?: string;
  prefix?: "/v1" | "/private/v1";
}

/** Uma conversa pelo chat completions, nos três clientes. */
export function chatSamples({ question, stream = true, model = "geral", prefix = "/v1" }: ChatOptions): Sample[] {
  const q = JSON.stringify(question);
  const key = prefix === "/v1" ? "$AXON_TOKEN" : "$AXON_API_KEY";
  const envKey = prefix === "/v1" ? "AXON_TOKEN" : "AXON_API_KEY";
  const curlBody = JSON.stringify({ model, stream, messages: [{ role: "user", content: question }] });
  return [
    {
      label: "Python",
      lang: "python",
      code: `from openai import OpenAI
import os

client = OpenAI(base_url="${BASE_URL}${prefix}", api_key=os.environ["${envKey}"])

${
  stream
    ? `stream = client.chat.completions.create(
    model="${model}",
    messages=[{"role": "user", "content": ${q}}],
    stream=True,
)
for chunk in stream:
    print(chunk.choices[0].delta.content or "", end="")`
    : `answer = client.chat.completions.create(
    model="${model}",
    messages=[{"role": "user", "content": ${q}}],
)
print(answer.choices[0].message.content)`
}`,
    },
    {
      label: "JavaScript",
      lang: "js",
      code: `import OpenAI from "openai";

const client = new OpenAI({ baseURL: "${BASE_URL}${prefix}", apiKey: process.env.${envKey} });

${
  stream
    ? `const stream = await client.chat.completions.create({
  model: "${model}",
  messages: [{ role: "user", content: ${q} }],
  stream: true,
});
for await (const chunk of stream) {
  process.stdout.write(chunk.choices[0]?.delta?.content ?? "");
}`
    : `const answer = await client.chat.completions.create({
  model: "${model}",
  messages: [{ role: "user", content: ${q} }],
});
console.log(answer.choices[0].message.content);`
}`,
    },
    {
      label: "curl",
      lang: "bash",
      code: `curl ${stream ? "-N " : ""}${BASE_URL}${prefix}/chat/completions \\
  -H "Authorization: Bearer ${key}" \\
  -H "Content-Type: application/json" \\
  -d '${curlBody.replace(/'/g, "'\\''")}'`,
    },
  ];
}

interface OperationOptions {
  method: string;
  path: string;
  body?: unknown;
  /** O esquema de autenticação: o token OIDC na pública, a chave nas outras. */
  surface: "public" | "private" | "admin";
  sdk?: string;
  question?: string;
}

/** Os exemplos de uma operação da referência. */
export function operationSamples({ method, path, body, surface, sdk, question }: OperationOptions): Sample[] {
  if (sdk === "openai" && path.endsWith("/chat/completions")) {
    return chatSamples({
      question: question ?? "Quanto é 18% de 2.450?",
      stream: true,
      prefix: path.startsWith("/private") ? "/private/v1" : "/v1",
    });
  }
  const envKey = surface === "public" ? "AXON_TOKEN" : "AXON_API_KEY";
  const url = `${BASE_URL}${path}`;
  const hasBody = body !== undefined && method !== "GET" && method !== "DELETE";
  const json = hasBody ? JSON.stringify(body, null, 2) : "";
  const pyJson = hasBody ? toPython(body, 1) : "";
  if (sdk === "openai" && path.endsWith("/models")) {
    const prefix = path.replace(/\/models$/, "");
    return [
      {
        label: "Python",
        lang: "python",
        code: `from openai import OpenAI
import os

client = OpenAI(base_url="${BASE_URL}${prefix}", api_key=os.environ["${envKey}"])

for model in client.models.list():
    print(model.id)`,
      },
      {
        label: "JavaScript",
        lang: "js",
        code: `import OpenAI from "openai";

const client = new OpenAI({ baseURL: "${BASE_URL}${prefix}", apiKey: process.env.${envKey} });

for await (const model of client.models.list()) {
  console.log(model.id);
}`,
      },
      {
        label: "curl",
        lang: "bash",
        code: `curl ${url} \\\n  -H "Authorization: Bearer $${envKey}"`,
      },
    ];
  }
  const m = method.toLowerCase();
  return [
    {
      label: "Python",
      lang: "python",
      code: `import httpx
import os

response = httpx.${m}(
    "${url}",
    headers={"Authorization": f"Bearer {os.environ['${envKey}']}"},${hasBody ? `\n    json=${pyJson},` : ""}
)
response.raise_for_status()
print(response.${method === "DELETE" ? "status_code" : "json()"})`,
    },
    {
      label: "JavaScript",
      lang: "js",
      code: `const response = await fetch("${url}", {
  method: "${method}",
  headers: {
    Authorization: \`Bearer \${process.env.${envKey}}\`,${hasBody ? `\n    "Content-Type": "application/json",` : ""}
  },${hasBody ? `\n  body: JSON.stringify(${indent(json, 2)}),` : ""}
});
${method === "DELETE" ? "console.log(response.status);" : "console.log(await response.json());"}`,
    },
    {
      label: "curl",
      lang: "bash",
      code: `curl${method === "GET" ? "" : ` -X ${method}`} ${url} \\
  -H "Authorization: Bearer $${envKey}"${
    hasBody ? ` \\\n  -H "Content-Type: application/json" \\\n  -d '${JSON.stringify(body).replace(/'/g, "'\\''")}'` : ""
  }`,
    },
  ];
}

function indent(text: string, spaces: number): string {
  return text.replace(/\n/g, `\n${" ".repeat(spaces)}`);
}

function toPython(value: unknown, depth: number): string {
  const pad = "    ".repeat(depth);
  const inner = "    ".repeat(depth + 1);
  if (value === null) return "None";
  if (value === true) return "True";
  if (value === false) return "False";
  if (typeof value === "string") return JSON.stringify(value);
  if (typeof value === "number") return String(value);
  if (Array.isArray(value)) {
    if (value.every((v) => typeof v !== "object" || v === null)) {
      return `[${value.map((v) => toPython(v, depth)).join(", ")}]`;
    }
    return `[\n${value.map((v) => `${inner}${toPython(v, depth + 1)}`).join(",\n")},\n${pad}]`;
  }
  const entries = Object.entries(value as Record<string, unknown>);
  if (entries.length === 0) return "{}";
  return `{\n${entries.map(([k, v]) => `${inner}${JSON.stringify(k)}: ${toPython(v, depth + 1)}`).join(",\n")},\n${pad}}`;
}
