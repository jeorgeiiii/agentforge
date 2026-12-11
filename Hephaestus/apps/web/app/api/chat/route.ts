import { appendFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";
import { saveChatMessage } from "@/lib/api";
import { checkRateLimit } from "@/lib/rate-limiter";
import { buildSystemPrompt, keyedIntegrations } from "./hephaestus-knowledge";
import { dropUnconnected, fixAgentOutputRefs, fixIntegrationOutputRefs, keepOneEntry, namedExits, withHonestResearch, withReadableAnswer } from "@/lib/graph-repair";
import { callProvider, friendlyProviderError } from "./provider";
import { hasKeyFor, loadConnectedServices, loadDataContext, testDatabaseNodes } from "./data-context";
import { guardPrivacyClaims } from "./privacy-guard";

const API_URL = (process.env.INTERNAL_API_URL ?? process.env.API_PROXY_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

/** The assistant spends the company's AI key: only a signed-in person who may build (editor or owner role in a
 * workspace) may use it - the same rule as the API's own assistant. Returns the user id, or null. */
async function signedInBuilder(request: Request): Promise<number | null> {
  const headers: Record<string, string> = { cookie: request.headers.get("cookie") ?? "" };
  const authorization = request.headers.get("authorization");
  if (authorization) headers.authorization = authorization;
  try {
    const me = await fetch(`${API_URL}/api/auth/me`, { headers, cache: "no-store", signal: AbortSignal.timeout(10000) });
    if (!me.ok) return null;
    const user = (await me.json()) as { id?: number };
    const workspaces = await fetch(`${API_URL}/api/workspaces`, { headers, cache: "no-store", signal: AbortSignal.timeout(10000) });
    if (!workspaces.ok) return null;
    const list = (await workspaces.json()) as { role?: string }[];
    return typeof user.id === "number" && list.some((w) => w.role === "editor" || w.role === "owner") ? user.id : null;
  } catch {
    return null;
  }
}

/** AI never writes database queries: query steps the assistant drafted are removed (with their lines) and the
 * person is told to use a Business objects block, or to write the query themselves. */
function withoutAiSql<T extends { explanation: string; nodes: { id: string; type: string; config: Record<string, unknown> }[];
                                        edges: { source: string; target: string }[] } | null>(graph: T): T {
  if (!graph) return graph;
  const isQuery = (n: { type: string; config: Record<string, unknown> }) => n.type === "database"
    && (((n.config.action as string | undefined) ?? "query") === "query" || Boolean(n.config.sql));
  const removed = graph.nodes.filter(isQuery);
  if (!removed.length) return graph;
  const gone = new Set(removed.map((n) => n.id));
  return {
    ...graph,
    nodes: graph.nodes.filter((n) => !gone.has(n.id)),
    edges: graph.edges.filter((e) => !gone.has(e.source) && !gone.has(e.target)),
    explanation: `${graph.explanation}

⛔ Removed ${removed.length} database query step${removed.length === 1 ? "" : "s"}: `
      + "the assistant never writes database queries. Use a Business objects block to read company data, or write "
      + "the query yourself in a Company database block.",
  };
}

/** The privacy check on the explanation people read (masking claims -> privacy notice). */
function guardGraph<T extends { explanation: string } | null>(graph: T): T {
  return graph ? { ...graph, explanation: guardPrivacyClaims(graph.explanation) } : graph;
}

const LOOP_MESSAGE = "The assistant got stuck repeating itself, so I stopped it. Please try again, or ask for a "
  + "smaller workflow (fewer blocks) in one message.";
const CUT_OFF_MESSAGE = "The workflow was too long and got cut off before it was complete, so nothing was added to "
  + "the canvas. Ask for a smaller workflow, or build it in two steps (e.g. first the trigger and the AI Agent, then the rest).";
const BROKEN_GRAPH_MESSAGE = "The assistant answered with a workflow that could not be read, so nothing was added to "
  + "the canvas. Please send your message again.";

/** True when the end of the text keeps repeating (a model stuck in a loop). Cheap enough to check on every chunk. */
function isLooping(text: string): boolean {
  if (text.length < 1200) return false;
  const tail = text.slice(-60);
  if (!tail.trim()) return false;
  const window = text.slice(-4000);
  let count = 0;
  for (let at = window.indexOf(tail); at !== -1; at = window.indexOf(tail, at + 1)) {
    if (++count >= 5) return true;
  }
  return false;
}

/** A reply that tried to be a workflow (JSON with "nodes"), whether or not it parsed. */
function looksLikeWorkflowJson(text: string): boolean {
  const start = text.trim().replace(/^```(?:json)?\s*/i, "");
  return start.startsWith("{") && /"nodes"\s*:/.test(text);
}

/** The model's reply -> a graph object, if it contains one (plain JSON or a ```json block). */
function parseGraphText(content: string): unknown {
  try {
    const trimmed = content.trim();
    return JSON.parse(trimmed.startsWith("```") ? trimmed.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "") : trimmed);
  } catch {
    const match = content.match(/```(?:json)?\s*([\s\S]*?)\s*```/);
    if (!match) return null;
    try { return JSON.parse(match[1].trim()); } catch { return null; }
  }
}

type ChatMessage = {
  role: "user" | "assistant";
  content: string;
};

// The system prompt (product facts + live block list) is built in ./hephaestus-knowledge.ts

const DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b";

function isChatMessage(value: unknown): value is ChatMessage {
  if (!value || typeof value !== "object") return false;
  const message = value as Record<string, unknown>;
  return (
    (message.role === "user" || message.role === "assistant") &&
    typeof message.content === "string" &&
    message.content.length > 0 &&
    message.content.length <= 10000
  );
}

function getChatHistory(value: unknown): ChatMessage[] | null {
  if (value === undefined) return [];
  if (!Array.isArray(value)) return null;

  return value
    .slice(-8) // recent turns only: everything is resent with each message (provider tokens-per-minute limits)
    .filter(isChatMessage)
    .map(({ role, content }) => ({ role, content: content.length > 1500 ? content.slice(0, 1500) + " …" : content }));
}

function normalizeAgentGraph(value: unknown): {
  explanation: string;
  nodes: { id: string; type: string; label: string; config: Record<string, unknown> }[];
  edges: { source: string; target: string }[];
} | null {
  if (!value || typeof value !== "object") return null;
  const graph = value as Record<string, unknown>;
  if (!Array.isArray(graph.nodes) || graph.nodes.length < 2) return null;

  const ids = new Set<string>();
  const nodes: {
    id: string;
    type: string;
    label: string;
    config: Record<string, unknown>;
  }[] = [];
  for (const item of graph.nodes) {
    if (!item || typeof item !== "object") return null;
    const node = item as Record<string, unknown>;
    if (
      typeof node.id !== "string" ||
      !node.id ||
      ids.has(node.id) ||
      typeof node.type !== "string" ||
      typeof node.label !== "string"
    ) {
      return null;
    }
    ids.add(node.id);
    nodes.push({
      id: node.id,
      type: node.type,
      label: node.label,
      config:
        node.config && typeof node.config === "object" && !Array.isArray(node.config)
          ? node.config as Record<string, unknown>
          : {},
    });
  }

  const edges = Array.isArray(graph.edges)
    ? graph.edges.flatMap((item) => {
        if (!item || typeof item !== "object") return [];
        const edge = item as Record<string, unknown>;
        if (
          typeof edge.source !== "string" ||
          typeof edge.target !== "string" ||
          !ids.has(edge.source) ||
          !ids.has(edge.target)
        ) {
          return [];
        }
        // keep which output a line leaves from (Approval "approved", IF "true" ...) - without it saving fails
        const handle = edge.sourceHandle ?? edge.source_handle;
        return [{ source: edge.source, target: edge.target,
                  ...(typeof handle === "string" && handle && handle !== "main" ? { sourceHandle: handle } : {}) }];
      })
    : [];
  const connectedEdges: { source: string; target: string; sourceHandle?: string }[] = edges.length > 0
    ? edges
    : nodes.slice(1).map((node, index) => ({
        source: nodes[index].id,
        target: node.id,
      }));
  // a workflow begins one way: Start + a Schedule/Chat/Webhook trigger -> only the trigger (and its lines) stay
  const refs = fixIntegrationOutputRefs(withReadableAnswer(withHonestResearch(fixAgentOutputRefs(nodes).nodes)));   // .json.results -> .data; agent .json.report -> .text
  const entry = keepOneEntry(refs.nodes, connectedEdges);
  const fixed = { ...entry, edges: namedExits(entry.nodes, entry.edges).edges };   // Approval/IF lines get an exit
  const explanation = typeof graph.explanation === "string" && graph.explanation.trim()
    ? graph.explanation
    : "Here is a workflow based on your request.";

  return {
    explanation: fixed.note ? `${explanation}\n\n_${fixed.note}_` : explanation,
    nodes: fixed.nodes,
    edges: fixed.edges,
  };
}

export async function POST(request: Request) {
  // Enforce sliding window rate limiting (20 requests per minute)
  const forwarded = request.headers.get("x-forwarded-for");
  const clientIp = forwarded ? forwarded.split(",")[0].trim() : "127.0.0.1";
  const rateLimitResult = checkRateLimit(`chat:${clientIp}`, 20, 60 * 1000);

  if (!rateLimitResult.allowed) {
    return NextResponse.json(
      {
        error: `Rate limit exceeded: maximum 20 requests per minute. Please retry in ${rateLimitResult.retryAfterSeconds}s.`,
      },
      {
        status: 429,
        headers: {
          "Retry-After": String(rateLimitResult.retryAfterSeconds),
          "X-RateLimit-Limit": "20",
          "X-RateLimit-Remaining": "0",
        },
      }
    );
  }

  const userId = await signedInBuilder(request);
  if (userId === null) {
    return NextResponse.json({ error: "Please sign in with an account that can build workflows to use the assistant." },
                             { status: 401 });
  }
  const userLimit = checkRateLimit(`chat-user:${userId}`, 20, 60 * 1000);  // per person too, not only per IP
  if (!userLimit.allowed) {
    return NextResponse.json({ error: `Rate limit exceeded. Please retry in ${userLimit.retryAfterSeconds}s.` },
                             { status: 429, headers: { "Retry-After": String(userLimit.retryAfterSeconds) } });
  }

  // the AI key lives in the API (model gateway): this server never holds it

  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json({ error: "Request body must be valid JSON." }, { status: 400 });
  }

  if (!body || typeof body !== "object") {
    return NextResponse.json({ error: "Request body must be a JSON object." }, { status: 400 });
  }

  const { prompt, context, sessionId, stream: wantsStreamParam } = body as {
    prompt?: unknown;
    sessionId?: string;
    stream?: boolean;
    context?: { history?: unknown; currentGraph?: unknown };
  };
  if (typeof prompt !== "string" || !prompt.trim() || prompt.length > 10000) {
    return NextResponse.json({ error: "Prompt must contain 1–10,000 characters." }, { status: 400 });
  }

  // Persist user message to PostgreSQL chat_messages table
  if (typeof sessionId === "string" && sessionId) {
    saveChatMessage(sessionId, { role: "user", content: prompt }).catch((err) =>
      console.warn("Could not persist user message to Postgres:", err)
    );
  }

  const history = getChatHistory(context?.history);
  if (!history) {
    return NextResponse.json({ error: "Chat history must be a list of messages." }, { status: 400 });
  }

  const messages = history;
  if (messages.at(-1)?.role === "user" && messages.at(-1)?.content === prompt) {
    messages.pop();
  }

  const acceptHeader = request.headers.get("accept") || "";
  const isStreaming = wantsStreamParam === true || acceptHeader.includes("text/event-stream");

  try {
    const model = process.env.GROQ_MODEL || DEFAULT_GROQ_MODEL;

    // Append canvas context if available so AI can manipulate existing nodes & edges
    let systemInstruction = await buildSystemPrompt();
    if (context?.currentGraph && typeof context.currentGraph === "object") {
      try {
        const graphSummary = JSON.stringify(context.currentGraph, null, 2);
        systemInstruction += `\n\nCURRENT CANVAS STATE:\n${graphSummary}\n\nWhen asked to add, delete, connect, or edit nodes, manipulate this current canvas state and return the complete updated graph.`;
      } catch {
        // ignore serialization error
      }
    }
    // real tables/columns of the workspace's connected databases (only the ones that match the question)
    const cookie = request.headers.get("cookie") ?? "";
    // the person's own login goes to the API's model gateway; the workflow they edit decides the workspace whose
    // token limits apply (platform gaps 4 + 5)
    const caller = { cookie, authorization: request.headers.get("authorization"), graphId: sessionId ?? null };
    const [dataContext, connected] = await Promise.all([
      loadDataContext(cookie, sessionId, prompt, context?.currentGraph),
      loadConnectedServices(cookie, sessionId),
    ]);
    if (dataContext) systemInstruction += `\n\n${dataContext}`;
    if (connected.text) systemInstruction += `\n\n${connected.text}`;
    const keyed = await keyedIntegrations();
    /** Blocks for services with no saved key can't save or run: take them out, join the gap, say what to connect. */
    function withoutUnconnected<G extends { explanation: string; nodes: { id: string; type: string; label?: string;
        config: Record<string, unknown> }[]; edges: { source: string; target: string; sourceHandle?: string }[] } | null>(g: G): G {
      if (!g || connected.names === null) return g;
      const names = connected.names;
      const out = dropUnconnected(g.nodes, g.edges,
        (n) => (keyed[n.type] && !hasKeyFor(n.type, keyed[n.type], names) ? keyed[n.type] : null));
      // a Template that loops ({% for %}) right after an AI Agent always fails: the agent answers in text
      const agentIds = new Set(out.nodes.filter((n) => n.type === "agent").map((n) => n.id));
      const afterAgent = new Set(out.edges.filter((e) => agentIds.has(e.source)).map((e) => e.target));
      const loops = dropUnconnected(out.nodes, out.edges, (n) => (n.type === "template" && afterAgent.has(n.id)
        && /\{%\s*for\b/.test(String(n.config.template ?? "")) ? "loop" : null));
      // Draft messages writes to PEOPLE (email, WhatsApp, SMS, letter): a "LinkedIn"/"social" draft can't save -
      // posts are written by the AI Agent as text
      const posts = dropUnconnected(loops.nodes, loops.edges, (n) => (n.type === "draft_message"
        && !["email", "whatsapp", "sms", "letter"].includes(String(n.config.channel ?? "").toLowerCase())
          ? String(n.label || "post drafts") : null));
      const loopNote = (loops.services.length ? "\n\n_I left out a step that re-formatted the AI's answer as a list - "
        + "the AI Agent writes the finished text (tables included) itself._" : "")
        + (posts.services.length ? `\n\n_${posts.services.join(", ")}: social posts are written by the AI Agent as `
          + "text for you to post, so that separate step was left out._" : "");
      loops.nodes = posts.nodes; loops.edges = posts.edges;
      if (!out.services.length) return loopNote ? { ...g, nodes: loops.nodes, edges: loops.edges,
        explanation: g.explanation + loopNote } : g;
      return { ...g, nodes: loops.nodes, edges: loops.edges,
        explanation: `${g.explanation}\n\n_${out.services.join(" and ")} ${out.services.length > 1 ? "are" : "is"} not `
          + "connected yet, so I left that step out. Connect it on the Integrations page (top menu), then ask me to "
          + `add it._${loopNote}` };
    }

    /** The model's workflow JSON did not parse: ask it once to return the same workflow as valid JSON. Returns the
     *  corrected text, or "" when that did not work (the person is then asked to send the message again). */
    async function fixBrokenJson(broken: string): Promise<string> {
      let problem = "it is not valid JSON";
      try {
        JSON.parse(broken.trim().replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, ""));
      } catch (error) {
        if (error instanceof Error) problem = error.message.slice(0, 200);
      }
      const reply = await callProvider(caller, {
        ...requestPayload, stream: false,
        messages: [{ role: "system", content: "You fix JSON syntax. Reply with ONLY the corrected JSON object - same "
                     + "content, no comments, no code fences, written compactly." },
                   { role: "user", content: `This workflow JSON does not parse (${problem}). Fix only the syntax:\n${broken.slice(0, 12000)}` }],
      }).catch(() => null);
      if (!reply?.ok) return "";
      const body = (await reply.json().catch(() => null)) as { choices?: { message?: { content?: string } }[] } | null;
      return body?.choices?.[0]?.message?.content ?? "";
    }

    /** Test-run the Hephaestus's database queries; if one fails, ask the model once to fix it. */
    async function checkGraph(rawContent: string, drafted: ReturnType<typeof normalizeAgentGraph>) {
      let graph = withoutUnconnected(withoutAiSql(drafted));   // AI never writes queries - checked before anything is tested or shown
      if (!graph) return graph;
      let problems = await testDatabaseNodes(cookie, graph);
      if (!problems.length) {
        return graph.nodes.some((n) => n.type === "database")
          ? { ...graph, explanation: `${graph.explanation}\n\n✅ Database query tested - it runs.` } : graph;
      }
      const repair = await callProvider(caller, {
        ...requestPayload, stream: false,
        messages: [...requestPayload.messages, { role: "assistant", content: rawContent },
          { role: "user", content: `These Company database queries failed when tested on the real database:\n- ${problems.join("\n- ")}\n` +
            "Fix them using ONLY the real tables and columns listed in COMPANY DATABASES, and return the complete JSON again." }],
      }).catch(() => null);
      const repairBody = repair?.ok
        ? ((await repair.json().catch(() => null)) as { choices?: { message?: { content?: string } }[] } | null) : null;
      const repairedText = repairBody?.choices?.[0]?.message?.content ?? "";
      const repaired = withoutAiSql(repairedText ? normalizeAgentGraph(parseGraphText(repairedText)) : null);
      if (repaired) {
        problems = await testDatabaseNodes(cookie, repaired);
        if (!problems.length) {
          return { ...repaired, explanation: `${repaired.explanation}\n\n✅ Database query tested (fixed once automatically) - it runs.` };
        }
        graph = repaired;
      }
      return { ...graph, explanation: `${graph.explanation}\n\n⚠ The database query still fails: ${problems.join("; ")}. Tell me what you want and I will fix it.` };
    }

    const requestPayload = {
      model,
      messages: [
        { role: "system", content: systemInstruction },
        ...messages,
        { role: "user", content: prompt },
      ],
      temperature: 0.3,
      // cap the answer: providers count the requested maximum against the per-minute token allowance. 3000, not
      // 2000: a plain-words brief ("I'm a marketer ...") becomes a long agent task and was cut off (24 Nov)
      max_tokens: 3000,
      // gpt-oss models think before answering and that thinking counts against max_tokens: drafting a workflow
      // needs little of it, the JSON needs the room
      ...(/gpt-oss/i.test(model) ? { reasoning_effort: "low" } : {}),
    };

    if (isStreaming) {
      const groqResponse = await callProvider(caller, { ...requestPayload, stream: true });

      if (!groqResponse.ok) {
        const { error, status } = await friendlyProviderError(groqResponse, model);
        return NextResponse.json({ error }, { status });
      }

      const encoder = new TextEncoder();
      const decoder = new TextDecoder("utf-8");

      const sseStream = new ReadableStream({
        async start(controller) {
          if (!groqResponse.body) {
            controller.enqueue(
              encoder.encode(`data: ${JSON.stringify({ type: "error", error: "The AI assistant did not answer. Please try again." })}\n\n`)
            );
            controller.close();
            return;
          }

          const reader = groqResponse.body.getReader();
          let buffer = "";
          let accumulatedContent = "";
          let finishReason = "";
          let looping = false;

          try {
            while (true) {
              const { done, value } = await reader.read();
              if (done) break;
              if (isLooping(accumulatedContent)) {   // the model repeats itself: stop paying for more of it
                looping = true;
                await reader.cancel().catch(() => undefined);
                break;
              }

              buffer += decoder.decode(value, { stream: true });
              const lines = buffer.split("\n");
              buffer = lines.pop() || "";

              for (const line of lines) {
                const trimmed = line.trim();
                if (!trimmed || !trimmed.startsWith("data:")) continue;
                const dataStr = trimmed.slice(5).trim();
                if (dataStr === "[DONE]") continue;

                try {
                  const parsed = JSON.parse(dataStr);
                  const delta = parsed.choices?.[0]?.delta?.content;
                  if (typeof parsed.choices?.[0]?.finish_reason === "string") finishReason = parsed.choices[0].finish_reason;
                  if (typeof delta === "string" && delta.length > 0) {
                    accumulatedContent += delta;
                    controller.enqueue(
                      encoder.encode(`data: ${JSON.stringify({ type: "token", content: delta })}\n\n`)
                    );
                  }
                } catch {
                  // Partial JSON chunk, continue buffering
                }
              }
            }

            if (looping) {
              controller.enqueue(encoder.encode(`data: ${JSON.stringify({ type: "error", error: LOOP_MESSAGE })}\n\n`));
              controller.close();
              return;
            }

            // Check if trailing content in buffer
            if (buffer.trim()) {
              const trimmed = buffer.trim();
              if (trimmed.startsWith("data:")) {
                const dataStr = trimmed.slice(5).trim();
                if (dataStr !== "[DONE]") {
                  try {
                    const parsed = JSON.parse(dataStr);
                    const delta = parsed.choices?.[0]?.delta?.content;
                    if (typeof delta === "string" && delta.length > 0) {
                      accumulatedContent += delta;
                      controller.enqueue(
                        encoder.encode(`data: ${JSON.stringify({ type: "token", content: delta })}\n\n`)
                      );
                    }
                  } catch {}
                }
              }
            }

            // Parse for workflow graph if any
            let graph: unknown = null;
            try {
              const trimmed = accumulatedContent.trim();
              const unquoted = trimmed.startsWith("```")
                ? trimmed.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "")
                : trimmed;
              graph = JSON.parse(unquoted);
            } catch {
              const match = accumulatedContent.match(/```(?:json)?\s*([\s\S]*?)\s*```/);
              if (match) {
                try {
                  graph = JSON.parse(match[1].trim());
                } catch {
                  graph = null;
                }
              }
            }
            if (!graph && finishReason !== "length" && looksLikeWorkflowJson(accumulatedContent)) {
              // a JSON typo (a stray "} or ]) in an otherwise good workflow: ask the model once to correct it,
              // instead of telling the person to send their message again (24 Nov: '...}],"},{ "id":"approval"')
              const fixedText = await fixBrokenJson(accumulatedContent);
              const fixed = fixedText ? parseGraphText(fixedText) : null;
              if (fixed) { graph = fixed; accumulatedContent = fixedText; }
            }
            const normalizedGraph = guardGraph(await checkGraph(accumulatedContent, graph ? normalizeAgentGraph(graph) : null));
            // the "done" text replaces the streamed tokens in the editor, so the checked text is what people keep;
            // a workflow that was cut off or does not parse is never shown as raw half-JSON
            const brokenWorkflow = !normalizedGraph && looksLikeWorkflowJson(accumulatedContent);
            if (brokenWorkflow) {   // server log only: what the model sent, so the cause can be found
              const note = `[assistant] unreadable workflow ${new Date().toISOString()} (finish=${finishReason || "?"}, `
                + `parsed=${graph !== null}):\n${accumulatedContent.slice(0, 8000)}\n----\n`;
              console.warn(note);
              // also kept in a file next to the other dev logs, so the cause survives a closed console
              appendFile(path.join(process.cwd(), "..", "..", ".devkit", "logs", "assistant-unreadable.log"), note)
                .catch(() => undefined);
            }
            const finalText = normalizedGraph ? normalizedGraph.explanation
              : brokenWorkflow ? (finishReason === "length" ? CUT_OFF_MESSAGE : BROKEN_GRAPH_MESSAGE)
              : finishReason === "length" ? `${guardPrivacyClaims(accumulatedContent)}\n\n_(The answer was cut off at its length limit.)_`
              : guardPrivacyClaims(accumulatedContent);

            // Persist assistant message to PostgreSQL chat_messages table
            if (typeof sessionId === "string" && sessionId) {
              saveChatMessage(sessionId, {
                role: "assistant",
                content: finalText,
                graph_data: normalizedGraph || undefined,
              }).catch((err) => console.warn("Could not persist assistant message to Postgres:", err));
            }

            // Send done event with final text and graph (if any)
            controller.enqueue(
              encoder.encode(
                `data: ${JSON.stringify({
                  type: "done",
                  text: finalText,
                  graph: normalizedGraph || undefined,
                })}\n\n`
              )
            );
            controller.enqueue(encoder.encode("data: [DONE]\n\n"));
            controller.close();
          } catch (err) {
            console.error("AI answer stream failed:", err);
            const errMsg = "The answer was cut off. Please send your message again.";
            controller.enqueue(
              encoder.encode(`data: ${JSON.stringify({ type: "error", error: errMsg })}\n\n`)
            );
            controller.close();
          } finally {
            reader.releaseLock();
          }
        },
      });

      return new Response(sseStream, {
        headers: {
          "Content-Type": "text/event-stream; charset=utf-8",
          "Cache-Control": "no-cache, no-transform",
          Connection: "keep-alive",
        },
      });
    }

    // Non-streaming fallback
    const response = await callProvider(caller, requestPayload);
    if (!response.ok) {
      const { error, status } = await friendlyProviderError(response, model);
      return NextResponse.json({ error }, { status });
    }
    const result: unknown = await response.json().catch(() => null);

    const choice = (result as {
      choices?: { message?: { content?: unknown } }[];
    } | null)?.choices?.[0];
    const content = choice?.message?.content;
    if (typeof content !== "string" || !content.trim()) {
      console.error("Groq returned no chat completion content.");
      return NextResponse.json({ error: "Groq returned an empty response. Try again." }, { status: 502 });
    }

    let graph: unknown = null;
    try {
      const trimmed = content.trim();
      const unquoted = trimmed.startsWith("```")
        ? trimmed.replace(/^```(?:json)?\s*/i, "").replace(/\s*```$/, "")
        : trimmed;
      graph = JSON.parse(unquoted);
    } catch {
      const match = content.match(/```(?:json)?\s*([\s\S]*?)\s*```/);
      if (match) {
        try {
          graph = JSON.parse(match[1].trim());
        } catch {
          graph = null;
        }
      }
    }
    const normalizedGraph = guardGraph(await checkGraph(content, graph ? normalizeAgentGraph(graph) : null));
    const finishedEarly = choice && (choice as { finish_reason?: unknown }).finish_reason === "length";
    const checkedText = !normalizedGraph && (isLooping(content) || looksLikeWorkflowJson(content))
      ? (finishedEarly ? CUT_OFF_MESSAGE : isLooping(content) ? LOOP_MESSAGE : BROKEN_GRAPH_MESSAGE)
      : guardPrivacyClaims(content);
    const finalContent = normalizedGraph ? JSON.stringify(normalizedGraph) : checkedText;

    // Persist assistant message to PostgreSQL chat_messages table
    if (typeof sessionId === "string" && sessionId) {
      saveChatMessage(sessionId, {
        role: "assistant",
        content: normalizedGraph ? normalizedGraph.explanation : checkedText,
        graph_data: normalizedGraph || undefined,
      }).catch((err) => console.warn("Could not persist assistant message to Postgres:", err));
    }

    return NextResponse.json({
      text: finalContent,
    });
  } catch (error) {
    const timedOut = error instanceof Error && error.name === "TimeoutError";
    console.error("Groq chat request failed:", error);
    return NextResponse.json(
      { error: timedOut ? "The AI request timed out. Please try again." : "Could not reach Groq. Check your connection and try again." },
      { status: timedOut ? 504 : 502 },
    );
  }
}
