/**
 * Calls the AI model for the editor Hephaestus - through the API's model gateway (POST /api/hephaestus/llm), never
 * the provider directly: the API keeps the key, checks the person and the workspace's token limits, audits the call
 * and counts its tokens (platform gap 4). Errors become plain messages.
 *
 * - "Too many requests" (429) with a short wait (<= 12 s): waits once and tries again automatically.
 * - Every other error: a friendly sentence for the chat. The provider's raw text (organisation IDs,
 *   upgrade links, quota numbers) is only written to the server log, never shown to users.
 */

const API_URL = (process.env.INTERNAL_API_URL ?? process.env.API_PROXY_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const GATEWAY_URL = `${API_URL}/api/hephaestus/llm`;

/** Who is asking: their own login (cookie / bearer) and the workflow they are editing (decides the workspace). */
export type Caller = { cookie: string; authorization?: string | null; graphId?: string | number | null };
const MAX_AUTO_WAIT_SECONDS = 12;

/** Seconds the provider asks us to wait: Retry-After header, or "try again in 8.75s" in the message. */
function waitSeconds(response: Response, message: string): number | null {
  const header = Number(response.headers.get("retry-after"));
  if (Number.isFinite(header) && header > 0) return header;
  const match = /try again in ([\d.]+)\s*(ms|s)/i.exec(message);
  if (!match) return null;
  return match[2].toLowerCase() === "ms" ? Number(match[1]) / 1000 : Number(match[1]);
}

async function readError(response: Response): Promise<string> {
  const body = (await response.clone().json().catch(() => null)) as { error?: { message?: string } } | null;
  return body?.error?.message ?? "";
}

/** Free AI plans limit each MODEL per day: when one is used up, the next one is tried (GROQ_FALLBACK_MODELS). */
const FALLBACK_MODELS = (process.env.GROQ_FALLBACK_MODELS ?? "openai/gpt-oss-20b,qwen/qwen3.8-27b")
  .split(",").map((m) => m.trim()).filter(Boolean);

function isDailyLimit(message: string): boolean {
  const lower = message.toLowerCase();
  return lower.includes("per day") || lower.includes("(tpd)") || lower.includes("(rpd)");
}

/** POSTs to Groq; retries once after a short rate-limit wait, and moves to a fallback model when today's limit of
 * the current one is used up. Returns the final Response (ok or not). */
export async function callProvider(caller: Caller, payload: unknown, timeoutMs = 45000): Promise<Response> {
  const send = (body: unknown) => fetch(GATEWAY_URL, {
    method: "POST",
    headers: { cookie: caller.cookie, ...(caller.authorization ? { authorization: caller.authorization } : {}),
               "Content-Type": "application/json" },
    body: JSON.stringify({ payload: body, graph_id: caller.graphId ?? null }),
    signal: AbortSignal.timeout(timeoutMs),
  });
  let body = payload as Record<string, unknown>;
  const models = FALLBACK_MODELS.filter((m) => m !== body.model);
  let response = await send(body);
  while (response.status === 429) {
    const message = await readError(response);
    if (isDailyLimit(message)) {
      const next = models.shift();
      if (!next) return response;
      body = { ...body, model: next };
      response = await send(body);
      continue;
    }
    const wait = waitSeconds(response, message);
    if (wait === null || wait > MAX_AUTO_WAIT_SECONDS) return response;
    await new Promise((resolve) => setTimeout(resolve, Math.ceil(wait * 1000) + 300));
    return send(body);
  }
  return response;
}

/** A failed provider response -> {message for the chat, HTTP status}. Logs the raw details server-side. */
export async function friendlyProviderError(response: Response, model: string): Promise<{ error: string; status: number }> {
  const raw = await readError(response);
  console.error("AI provider request failed:", response.status, raw);
  const lower = raw.toLowerCase();
  if (response.status === 429) {
    const wait = waitSeconds(response, raw);
    const daily = lower.includes("per day") || lower.includes("(tpd)") || lower.includes("(rpd)");
    return {
      error: daily
        ? "The AI assistant has used up today's free allowance. It will work again later, or the admin can upgrade the AI plan."
        : `The AI assistant is busy right now (too many requests this minute). Please wait ${wait ? Math.ceil(wait) + " seconds" : "a moment"} and send again.`,
      status: 429,
    };
  }
  if (response.status === 401 || response.status === 403) {
    return { error: "The AI assistant's key is not valid. Ask the admin to check GROQ_API_KEY.", status: 502 };
  }
  if (lower.includes("model") && (lower.includes("does not exist") || lower.includes("do not have access") || lower.includes("decommissioned"))) {
    return { error: `The AI model "${model}" is not available. Ask the admin to set GROQ_MODEL to an active model.`, status: 502 };
  }
  if (response.status === 413 || lower.includes("context") || lower.includes("too large")) {
    return { error: "This conversation got too long for the AI. Start a new chat or shorten your message.", status: 413 };
  }
  if (response.status >= 500) {
    return { error: "The AI service is having trouble right now. Please try again in a minute.", status: 502 };
  }
  return { error: "The AI assistant couldn't answer that. Please try again.", status: 502 };
}
