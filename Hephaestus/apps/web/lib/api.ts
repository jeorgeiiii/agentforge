export type NodeType =
  | "start"
  | "template"
  | "http"
  | "end"
  | "trigger"
  | "llm"
  | "tool"
  | "condition"
  | "output"
  | string;

export type GraphNode = {
  id: string;
  type: NodeType;
  label?: string;
  config: Record<string, unknown>;
  disabled?: boolean;   // Deactivate: skipped in runs, its input passed on unchanged
  pinned?: unknown;     // Pin: editor test runs use this result instead of running the block
};

export type GraphEdge = { source: string; target: string; sourceHandle?: string | null };

/** A labelled frame around blocks on the canvas (visual only - it doesn't change how the workflow runs). */
export type BlockGroup = { id: string; label: string; nodeIds: string[] };

export type GraphDefinition = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  positions?: Record<string, { x: number; y: number }>;
  groups?: BlockGroup[];
  mcp?: McpSettings;
};

/** "Expose as MCP tool": the PUBLISHED version decides whether Claude Desktop / Claude Code (any MCP client) sees it. */
export type McpSettings = { enabled?: boolean; tool_name?: string; description?: string };

/** Skills (SKILL.md): instructions an AI Agent follows - "always" in every run, or "when_needed" (read on demand). */
export type Skill = { id: number; workspace_id: number; name: string; description: string; body?: string;
  size: number; created_at: string; updated_at: string };
export type SkillChoice = { id: number; mode?: "always" | "when_needed" };
export const listSkills = (workspaceId: number) => request<Skill[]>(`/workspaces/${workspaceId}/skills`);
export const getSkill = (id: number) => request<Skill>(`/skills/${id}`);
export const createSkill = (workspaceId: number, skill: { name: string; description: string; body: string }) =>
  request<Skill>(`/workspaces/${workspaceId}/skills`, { method: "POST", body: JSON.stringify(skill) });
export const importSkillMd = (workspaceId: number, skillMd: string, replace = false) =>
  request<Skill>(`/workspaces/${workspaceId}/skills`, { method: "POST", body: JSON.stringify({ skill_md: skillMd, replace }) });
export const updateSkill = (id: number, changes: { name?: string; description?: string; body?: string }) =>
  request<Skill>(`/skills/${id}`, { method: "PATCH", body: JSON.stringify(changes) });
export const deleteSkill = (id: number) => request<void>(`/skills/${id}`, { method: "DELETE" });
/** The standard SKILL.md file, as text (for "Download"). */
export async function exportSkillMd(id: number): Promise<string> {
  const response = await fetch(`/api/skills/${id}/SKILL.md`, { credentials: "include", cache: "no-store" });
  if (!response.ok) throw new ApiError(`Could not download the skill (${response.status}).`, response.status);
  return response.text();
}

/** OAuth sign-in of MCP apps (Claude Desktop, claude.ai ...): the consent page and "Connected apps". */
export type OAuthConsentInfo = { client_name: string; redirect_host: string; fixed_workspace: number | null;
  workspaces: { id: number; name: string }[]; access: string[]; scope?: string };
export const getOAuthConsent = (requestBlob: string) =>
  request<OAuthConsentInfo>(`/oauth/authorize/info?request=${encodeURIComponent(requestBlob)}`);
export const decideOAuthConsent = (requestBlob: string, workspaceId: number | null, approve: boolean) =>
  request<{ redirect_to: string }>("/oauth/authorize/decision", { method: "POST",
    body: JSON.stringify({ request: requestBlob, workspace_id: workspaceId, approve }) });
export type McpConnection = { client_id: string; client_name: string; workspace_id: number; connected_at: string;
  scope?: string };
export const listMcpConnections = () => request<{ mcp_base: string; connections: McpConnection[] }>("/oauth/connections");
export const disconnectMcpApp = (clientId: string, workspaceId: number) =>
  request<void>(`/oauth/connections?client_id=${encodeURIComponent(clientId)}&workspace_id=${workspaceId}`, { method: "DELETE" });

/** Personal API keys - what an MCP client signs in with (it acts as that person). */
// Least privilege: "run" / "read" keys work only on the MCP address; a key can be limited to one workspace.
export type ApiKeyScope = "full" | "run" | "read";
export type ApiKey = { id: number; label: string; prefix: string; scope: ApiKeyScope; workspace_id: number | null;
  created_at: string; last_used_at: string | null; revoked_at: string | null };
export const listApiKeys = () => request<ApiKey[]>("/auth/api-keys");
export const createApiKey = (label: string, scope: ApiKeyScope = "full", workspaceId: number | null = null) =>
  request<ApiKey & { key: string }>("/auth/api-keys", { method: "POST",
    body: JSON.stringify({ label, scope, workspace_id: workspaceId }) });
export const revokeApiKey = (id: number) => request<void>(`/auth/api-keys/${id}`, { method: "DELETE" });

export type Graph = {
  id: number;
  name: string;
  description: string;
  definition: GraphDefinition;
  workspace_id?: number | null;
  version?: number;
  published_version?: number | null;
  is_active?: boolean;
  paused_at?: string | null;
  owner_id?: number | null;
  visibility?: Visibility;
  created_at: string;
  updated_at: string;
};

export type Run = {
  id: number;
  graph_id: number;
  workflow_id: string;
  status: string;
  input: Record<string, unknown>;
  created_at: string;
};

// Browser: same-origin "/api" (proxied by next.config.mjs rewrites) so the HttpOnly session
// cookie is first-party and sent automatically. Server: call the API directly and forward
// the visitor's cookie.
const serverApiUrl = process.env.INTERNAL_API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

// A 5xx with no JSON body did not come from the Hephaestus API: the web server's /api proxy could not reach it.
function fallbackError(status: number, hadJson: boolean): string {
  if (status >= 500 && !hadJson) {
    return "Hephaestus can't reach its API server. If you run it locally, start the API on port 8000 and try again.";
  }
  return `API request failed (${status}).`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const onServer = typeof window === "undefined";
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(init?.headers as Record<string, string>) };
  if (onServer) {
    const { cookies } = await import("next/headers");
    const cookie = (await cookies()).toString();
    if (cookie) headers.cookie = cookie;
  }
  const response = await fetch(`${onServer ? serverApiUrl : ""}/api${path}`, {
    ...init,
    headers,
    credentials: "include",
    cache: "no-store",
  });
  if (!response.ok) {
    const body = await response.json().catch(() => undefined);
    const detail = typeof body?.detail === "string" ? body.detail : body?.detail?.message;
    throw new ApiError(detail ?? fallbackError(response.status, body !== undefined), response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

// ------------------------------------------------------------------ auth & workspaces

export type User = { id: number; email: string; name: string; created_at: string;
  /** two-step sign-in is on (platform gap 7) */
  mfa_enabled_at?: string | null };
export type Workspace = { id: number; name: string; role: "owner" | "editor" | "viewer" | "executive"; created_at: string;
  /** every member must use two-step sign-in (admin setting) */
  require_mfa?: boolean };
export type InvitePreview = {
  workspace: string | null;
  role: string;
  email: string;
  invited_by: string | null;
  status: "pending" | "accepted" | "revoked" | "expired";
  expires_at: string;
};

/** Self sign-up. With email verification on, the API answers {detail: "Check your email..."} and no user. */
export const signup = (email: string, password: string, name = "") =>
  request<{ user?: User; detail?: string }>("/auth/signup", { method: "POST", body: JSON.stringify({ email, password, name }) });
/** Always the same answer, whether or not the email has an account (no account enumeration). */
export const forgotPassword = (email: string) =>
  request<{ detail: string }>("/auth/forgot-password", { method: "POST", body: JSON.stringify({ email }) });
export const resetPassword = (token: string, password: string) =>
  request<void>("/auth/reset-password", { method: "POST", body: JSON.stringify({ token, password }) });
export const verifyEmail = (token: string) =>
  request<void>("/auth/verify-email", { method: "POST", body: JSON.stringify({ token }) });
export const changePassword = (current_password: string, new_password: string) =>
  request<{ user: User }>("/auth/change-password", { method: "POST", body: JSON.stringify({ current_password, new_password }) });
/** A person without an account accepts an invitation and sets a password in one step. */
export const acceptInvitationNewAccount = (token: string, name: string, password: string) =>
  request<{ user: User }>("/invitations/accept-new", { method: "POST", body: JSON.stringify({ token, name, password }) });
/** With two-step sign-in on, the password gives no session: `mfa_required` + `mfa_token` -> loginMfa(). */
export const login = (email: string, password: string) =>
  request<{ user: User | null; mfa_required?: boolean; mfa_token?: string | null }>("/auth/login",
    { method: "POST", body: JSON.stringify({ email, password }) });
/** Second step: a code from the authenticator app, or an unused recovery code. */
export const loginMfa = (mfa_token: string, code: string) =>
  request<{ user: User }>("/auth/login/mfa", { method: "POST", body: JSON.stringify({ mfa_token, code }) });
/** Two-step sign-in set-up (platform gap 7). */
export const mfaSetup = () => request<{ secret: string; otpauth_uri: string }>("/auth/mfa/setup", { method: "POST" });
export const mfaEnable = (code: string) =>
  request<{ recovery_codes: string[] }>("/auth/mfa/enable", { method: "POST", body: JSON.stringify({ code }) });
export const mfaDisable = (password: string, code: string) =>
  request<void>("/auth/mfa/disable", { method: "POST", body: JSON.stringify({ password, code }) });
/** PAUSED (SSO) - used only by app/login/sso-login-form.tsx when NEXT_PUBLIC_SSO_ENABLED=true.
 * Which way should this email sign in? "sso" = send them to their company's login page. */
export type LoginMethod =
  | { method: "password" }
  | { method: "sso"; required: boolean; connection_id: number; display_name: string };
export const discoverLogin = (email: string) =>
  request<LoginMethod>("/auth/sso/discover", { method: "POST", body: JSON.stringify({ email }) });
/** PAUSED (SSO). Where the "Continue with <company>" button goes. The API redirects to the company's login (SSO step 3). */
export const ssoStartUrl = (connectionId: number, next: string) =>
  `/api/auth/sso/${connectionId}/start?next=${encodeURIComponent(next)}`;
export const logout = () => request<void>("/auth/logout", { method: "POST" });
export const getMe = () => request<User>("/auth/me");
export const listWorkspaces = () => request<Workspace[]>("/workspaces");
export const createWorkspace = (name: string) =>
  request<Workspace>("/workspaces", { method: "POST", body: JSON.stringify({ name }) });
export const previewInvitation = (token: string) =>
  request<InvitePreview>(`/invitations/preview?token=${encodeURIComponent(token)}`);
export const acceptInvitation = (token: string) =>
  request<{ workspace_id: number; role: string }>("/invitations/accept", {
    method: "POST",
    body: JSON.stringify({ token }),
  });

export const listGraphs = async (workspaceId?: number | null): Promise<Graph[]> => {
  return request<Graph[]>(workspaceId ? `/graphs?workspace_id=${workspaceId}` : "/graphs");
};

export const getGraph = async (id: number): Promise<Graph> => {
  return request<Graph>(`/graphs/${id}`);
};

export const createGraph = (body: Omit<Graph, "id" | "created_at" | "updated_at"> & { workspace_id?: number | null }) =>
  request<Graph>("/graphs", { method: "POST", body: JSON.stringify(body) });
export const updateGraph = (id: number, body: Omit<Graph, "id" | "created_at" | "updated_at">) =>
  request<Graph>(`/graphs/${id}`, { method: "PUT", body: JSON.stringify(body) });
/** `editorTest`: pinned blocks return their pinned result. `until`: "Execute step" - that block and what leads to it. */
export const startRun = (id: number, input: Record<string, unknown>, options: { editorTest?: boolean; until?: string } = {}) =>
  request<Run>(`/graphs/${id}/runs`, { method: "POST", body: JSON.stringify({
    input, ...(options.editorTest ? { editor_test: true } : {}), ...(options.until ? { until: options.until } : {}) }) });

export type StoredChatMessage = {
  id: number;
  session_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  graph_data?: any;
  created_at: string;
};

export const getChatHistory = async (sessionId: string): Promise<StoredChatMessage[]> => {
  return request<StoredChatMessage[]>(`/chat/${sessionId}/messages`);
};

export const saveChatMessage = async (
  sessionId: string,
  message: { role: string; content: string; graph_data?: any }
): Promise<StoredChatMessage> => {
  return request<StoredChatMessage>(`/chat/${sessionId}/messages`, {
    method: "POST",
    body: JSON.stringify({ session_id: sessionId, ...message }),
  });
};


// ------------------------------------------------------------------ node registry (editor)

export type JsonSchema = {
  type?: "string" | "number" | "integer" | "boolean" | "object" | "array";
  enum?: (string | number)[];
  properties?: Record<string, JsonSchema>;
  required?: string[];
  items?: JsonSchema;
  minimum?: number;
  maximum?: number;
  minLength?: number;
  maxLength?: number;
  // friendly form hints (integrations): label, help, which actions use the field, action names, big text box
  title?: string;
  description?: string;
  "x-actions"?: string[];
  "x-enum-labels"?: Record<string, string>;
  "x-multiline"?: boolean;
};

export type NodeTypeSpec = {
  type: string;
  display_name: string;
  category: string;
  description: string;
  parameters: JsonSchema;
  outputs: string[];
  is_entry: boolean;
  is_end: boolean;
  runs_in: string;
};

export type CredentialSummary = { id: number; name: string; type: string; workspace_id: number | null;
  /** older than SECRET_ROTATION_DAYS - replace the secret (platform gap 3) */
  rotation_due?: boolean; secret_changed_at?: string | null };

// ------------------------------------------------------------------ integrations

export type IntegrationField = { name: string; label: string; type: string; required: boolean; help: string };
export type IntegrationAction = { id: string; name: string; description: string; writes: boolean; fields: IntegrationField[] };
export type Integration = {
  id: string; name: string; category: string; description: string; needs_key: boolean;
  oauth_provider: string; oauth_scopes: string[]; // "google" = connect with "Sign in with Google"
  key_label: string; key_help: string; docs_url: string; actions: IntegrationAction[];
};
/** Services workflows can use (Slack, GitHub ...). Each one is also a node in the editor. */
export const listIntegrations = () => request<Integration[]>("/integrations");
/** "Sign in with Google" etc.: returns the provider page to open in a popup (scopes come from the integration). */
export const startIntegrationSignIn = (connector: string, credentialName: string, workspaceId: number | null) =>
  request<{ authorize_url: string }>("/credentials/oauth/start", {
    method: "POST", body: JSON.stringify({ connector, credential_name: credentialName, workspace_id: workspaceId }) });

/** Ready-made sign-ins (YouTube, Microsoft, LinkedIn ...) and the redirect address to register at a service. */
export type OAuthOptions = { redirect_uri: string; providers: Record<string, boolean>;
  presets: { id: string; label: string; provider: string; scopes: string[]; available: boolean }[] };
export const getOAuthOptions = () => request<OAuthOptions>("/credentials/oauth/options");
/** "OAuth2 API": any service - its addresses (public https only), app keys and scopes. */
export type CustomOAuth = { authorize_url: string; token_url: string; client_id: string; client_secret: string;
  scopes: string; extra?: Record<string, string>; pkce?: boolean; client_auth?: "body" | "basic" };
export const startOAuth = (body: { credential_name: string; workspace_id: number | null; preset?: string; custom?: CustomOAuth }) =>
  request<{ authorize_url: string }>("/credentials/oauth/start", { method: "POST", body: JSON.stringify(body) });

export const listNodeTypes = () => request<NodeTypeSpec[]>("/node-types");
export const validateNodeConfig = (type: string, config: Record<string, unknown>) =>
  request<{ valid: boolean; errors: string[] }>(`/node-types/${encodeURIComponent(type)}/validate`, {
    method: "POST",
    body: JSON.stringify(config),
  });
export const listCredentials = (workspaceId?: number | null) =>
  request<CredentialSummary[]>(workspaceId ? `/credentials?workspace_id=${workspaceId}` : "/credentials");
/** The chat models a saved AI key can use, asked live from its provider (the key itself never comes back). */
export const listCredentialModels = (credentialId: number) =>
  request<{ models: string[]; provider?: string; error?: string }>(`/credentials/${credentialId}/models`);

// ------------------------------------------------------------------ runs (inspector)

export type RunSummary = {
  id: number; graph_id: number; workflow_id: string; status: string; input: Record<string, unknown>;
  created_at: string; trigger_kind: string; output: unknown; error: string | null; finished_at: string | null;
  retry_of_run_id: number | null; graph_version: number | null;
};

export type RunNodeDetail = {
  node_id: string; status: string; error: string | null; started_at: string | null; finished_at: string | null;
  duration_ms: number | null; output: unknown; agent: { steps: unknown[]; usage: Record<string, number> } | null;
};

export type CostBucket = { calls: number; input_tokens: number; output_tokens: number; cost_usd: number | null };

export type RunDetails = {
  run: {
    id: number; graph_id: number; graph_version: number | null; status: string; trigger: string;
    input: unknown; output: unknown; error: string | null; created_at: string; finished_at: string | null;
    duration_ms: number | null; retry_of_run_id: number | null;
    waiting_for: { node_id: string; message: string } | null;
  };
  nodes: RunNodeDetail[];
  usage: Record<string, number | null>;
  cost: {
    total_cost_usd: number | null; input_tokens: number; output_tokens: number; llm_calls: number;
    by_model: Record<string, CostBucket>; by_agent: Record<string, CostBucket>; unpriced_models: string[];
  };
  event_counts: Record<string, number>;
  last_event_id: number;
  can_retry: boolean;
};

export type RunEvent = {
  id: number; source: string; seq: number; type: string; node_id: string | null; at: string | null;
  data: Record<string, unknown>;
};

/** Run history page; `nextCursor` comes from the X-Next-Cursor header. */
export async function listRunsPage(graphId: number, opts: { status?: string; beforeId?: number | null; limit?: number } = {}) {
  const params = new URLSearchParams({ limit: String(opts.limit ?? 25) });
  if (opts.status) params.set("status", opts.status);
  if (opts.beforeId) params.set("before_id", String(opts.beforeId));
  const response = await fetch(`/api/graphs/${graphId}/runs?${params}`, { credentials: "include", cache: "no-store" });
  if (!response.ok) {
    const body = await response.json().catch(() => undefined);
    throw new ApiError(body?.detail ?? `Could not load runs (${response.status}).`, response.status);
  }
  const cursor = response.headers.get("x-next-cursor");
  return { runs: (await response.json()) as RunSummary[], nextCursor: cursor ? Number(cursor) : null };
}

export const getRunDetails = (graphId: number, runId: number) => request<RunDetails>(`/graphs/${graphId}/runs/${runId}/details`);
export const getRunEvents = (graphId: number, runId: number, after = 0) =>
  request<RunEvent[]>(`/graphs/${graphId}/runs/${runId}/events?after=${after}&limit=1000`);
export const cancelRun = (graphId: number, runId: number) =>
  request<RunSummary>(`/graphs/${graphId}/runs/${runId}/cancel`, { method: "POST" });
export const retryRun = (graphId: number, runId: number) =>
  request<RunSummary>(`/graphs/${graphId}/runs/${runId}/retry`, { method: "POST" });
export const decideApproval = (graphId: number, runId: number, nodeId: string, approved: boolean, comment = "") =>
  request<RunSummary>(`/graphs/${graphId}/runs/${runId}/approval`, {
    method: "POST",
    body: JSON.stringify({ node_id: nodeId, approved, comment }),
  });
/** Same-origin URL for EventSource (the Next proxy forwards it; the session cookie goes with it). */
export const runEventsStreamUrl = (graphId: number, runId: number) => `/api/graphs/${graphId}/runs/${runId}/events/stream`;

// ------------------------------------------------------------------ saved keys (credentials)

export type CredentialType = "api_key" | "bearer" | "basic" | "header" | "oauth2" | "custom" | "mcp_server";
export type Credential = CredentialSummary & { created_at: string; updated_at: string };

/** Saves a new key. The secret is encrypted on the server and can never be read back by the browser. */
export const createCredential = (body: { name: string; type: CredentialType; data: Record<string, unknown>; workspace_id?: number | null }) =>
  request<Credential>("/credentials", { method: "POST", body: JSON.stringify(body) });
/** Renames a key and/or replaces its secret (leave `data` out to keep the old secret). */
export const updateCredential = (id: number, body: { name?: string; data?: Record<string, unknown> }) =>
  request<Credential>(`/credentials/${id}`, { method: "PATCH", body: JSON.stringify(body) });
export const deleteCredential = (id: number) => request<void>(`/credentials/${id}`, { method: "DELETE" });

// ------------------------------------------------------------------ triggers (how a workflow starts by itself)

export type Trigger = { id: number; node_id: string; kind: string; active: boolean; url: string | null;
  config: Record<string, unknown>; schedule_id: string | null };
export type GraphStatus = Graph & { published_version?: number | null; is_active?: boolean };

export const getGraphStatus = (id: number) => request<GraphStatus>(`/graphs/${id}`);
export const listTriggers = (graphId: number) => request<Trigger[]>(`/graphs/${graphId}/triggers`);
/** Publishing makes the latest saved version "live" and creates its web addresses / timetables. */
export const publishGraph = (graphId: number) =>
  request<{ published_version: number; triggers: Trigger[] }>(`/graphs/${graphId}/publish`, { method: "POST", body: "{}" });
export const unpublishGraph = (graphId: number) => request<GraphStatus>(`/graphs/${graphId}/unpublish`, { method: "POST" });
/** Every saved version of a workflow (newest last), each with its full definition. */
export type GraphVersion = { id: number; graph_id: number; version: number; name: string; description: string;
  definition: GraphDefinition; created_by: number | null; created_at: string };
export const listGraphVersions = (graphId: number) => request<GraphVersion[]>(`/graphs/${graphId}/versions`);
/** "Clone to new workflow": a copy of the last SAVED version, as a new workflow. */
export const duplicateGraph = (graphId: number, name?: string) =>
  request<Graph>(`/graphs/${graphId}/duplicate`, { method: "POST", body: JSON.stringify(name ? { name } : {}) });
/** Makes an old version the current one again (saved as a new version; nothing is lost). */
export const rollbackGraph = (graphId: number, version: number) =>
  request<Graph>(`/graphs/${graphId}/versions/${version}/rollback`, { method: "POST" });
/** Turn the live triggers on or off without unpublishing. */
export const setGraphActive = (graphId: number, active: boolean) =>
  request<GraphStatus>(`/graphs/${graphId}/${active ? "activate" : "deactivate"}`, { method: "POST" });

// ------------------------------------------------------------------ files

export type StoredFile = { id: string; name: string; mime: string; size: number; status: string;
  workspace_id: number | null; graph_id: number | null; run_id: number | null; created_at: string;
  ref: Record<string, unknown> };

export const listFiles = (workspaceId?: number | null) =>
  request<StoredFile[]>(workspaceId ? `/files?workspace_id=${workspaceId}` : "/files");
export const deleteFile = (id: string) => request<void>(`/files/${encodeURIComponent(id)}`, { method: "DELETE" });
/** Where the browser downloads a file from (the session cookie proves access). */
export const fileDownloadUrl = (id: string) => `/api/files/${encodeURIComponent(id)}/content`;

/** Uploads one file. Uses FormData, so it skips the JSON helper (the browser sets the content type). */
export async function uploadFile(file: File, workspaceId?: number | null): Promise<StoredFile> {
  const form = new FormData();
  form.append("file", file);
  if (workspaceId) form.append("workspace_id", String(workspaceId));
  const response = await fetch("/api/files", { method: "POST", body: form, credentials: "include" });
  if (!response.ok) {
    const body = await response.json().catch(() => undefined);
    const detail = typeof body?.detail === "string" ? body.detail : body?.detail?.message;
    throw new ApiError(detail ?? `Upload failed (${response.status}).`, response.status);
  }
  return response.json();
}

// ------------------------------------------------------------------ settings: team (members + invitations)

export type Role = Workspace["role"];
export type Member = { user_id: number; email: string; name: string; role: Role };
export type Invitation = { id: number; workspace_id: number; email: string; role: Role; status: string;
  invited_by: number | null; created_at: string; expires_at: string; accepted_at: string | null };
/** Returned once when inviting: the link to share if the email could not be sent. */
export type InvitationCreated = Invitation & { accept_url: string; email_sent: boolean; email_error?: string };

export const listMembers = (ws: number) => request<Member[]>(`/workspaces/${ws}/members`);
export const changeMemberRole = (ws: number, userId: number, role: Role) =>
  request<Member>(`/workspaces/${ws}/members/${userId}`, { method: "PATCH", body: JSON.stringify({ role }) });
export const removeMember = (ws: number, userId: number) =>
  request<void>(`/workspaces/${ws}/members/${userId}`, { method: "DELETE" });
export const listInvitations = (ws: number) => request<Invitation[]>(`/workspaces/${ws}/invitations`);
export const inviteMember = (ws: number, email: string, role: Role) =>
  request<InvitationCreated>(`/workspaces/${ws}/invitations`, { method: "POST", body: JSON.stringify({ email, role }) });
export const revokeInvitation = (ws: number, id: number) =>
  request<Invitation>(`/workspaces/${ws}/invitations/${id}`, { method: "DELETE" });
export const renameWorkspace = (ws: number, name: string) =>
  request<{ id: number; name: string }>(`/workspaces/${ws}`, { method: "PATCH", body: JSON.stringify({ name }) });
/** Owners: require two-step sign-in for every member of the workspace (on/off). */
export const setRequireMfa = (ws: number, requireMfa: boolean) =>
  request<{ id: number; name: string; require_mfa: boolean }>(`/workspaces/${ws}`,
    { method: "PATCH", body: JSON.stringify({ require_mfa: requireMfa }) });
/** Hands the workspace to another member; you become an editor. */
export const transferOwnership = (ws: number, userId: number) =>
  request<unknown>(`/workspaces/${ws}/transfer-ownership`, { method: "POST", body: JSON.stringify({ user_id: userId }) });
/** Soft delete - can be restored until the cleanup removes it. `confirmName` must match exactly. */
export const deleteWorkspace = (ws: number, confirmName: string) =>
  request<unknown>(`/workspaces/${ws}`, { method: "DELETE", body: JSON.stringify({ confirm_name: confirmName }) });

// ------------------------------------------------------------------ settings: usage + limits

export type UsageBucket = { runs: number; failed_runs: number; llm_calls: number; input_tokens: number;
  output_tokens: number; cost_usd: number };
export type UsageSummary = { group_by: string; totals: UsageBucket; groups: (UsageBucket & { key: string })[] };
export type LimitsStatus = {
  limits: { max_concurrent_runs: number; runs_per_day: number; tokens_per_minute: number; tokens_per_day: number };
  usage: { concurrent_runs: number; runs_today: number; tokens_last_minute: number; tokens_today: number };
};

export const getUsage = (ws: number, groupBy: "day" | "graph" | "model" | "trigger", since?: string) =>
  request<UsageSummary>(`/usage?workspace_id=${ws}&group_by=${groupBy}${since ? `&since=${encodeURIComponent(since)}` : ""}`);
export const getLimits = (ws: number) => request<LimitsStatus>(`/workspaces/${ws}/limits`);

// ------------------------------------------------------------------ settings: activity (audit) log

export type AuditEvent = { id: number; at: string; action: string; outcome: string;
  actor: { user_id: number | null; type: string; label: string }; resource: { type: string | null; id: string | null };
  workspace_id: number | null; ip: string | null; details: Record<string, unknown> };

/** One page of the activity log, newest first. `next` is passed back as beforeId for the next page. */
export async function listAudit(ws: number, opts: { action?: string; outcome?: string; beforeId?: number | null } = {}) {
  const q = new URLSearchParams({ limit: "50" });
  if (opts.action) q.set("action", opts.action);
  if (opts.outcome) q.set("outcome", opts.outcome);
  if (opts.beforeId) q.set("before_id", String(opts.beforeId));
  const response = await fetch(`/api/workspaces/${ws}/audit?${q}`, { credentials: "include", cache: "no-store" });
  if (!response.ok) {
    const body = await response.json().catch(() => undefined);
    throw new ApiError(body?.detail?.message ?? body?.detail ?? fallbackError(response.status, body !== undefined), response.status);
  }
  const next = response.headers.get("X-Next-Cursor");
  return { events: (await response.json()) as AuditEvent[], next: next ? Number(next) : null };
}
/** Re-checks the log's fingerprint chain: proves nothing was edited or removed. */
export const verifyAudit = (ws: number) => request<{ valid: boolean; checked: number; broken_at_id?: number | null; reason?: string }>(`/workspaces/${ws}/audit/verify`);
export const auditExportUrl = (ws: number) => `/api/workspaces/${ws}/audit/export.csv`;
/** HIPAA access report: who read which records (ids) of sensitive databases, via which agent and AI model.
 * recordId: every access to ONE patient / customer. */
export const accessReportUrl = (ws: number, recordId?: string) =>
  `/api/workspaces/${ws}/audit/access-report.csv${recordId ? `?record_id=${encodeURIComponent(recordId)}` : ""}`;

// ------------------------------------------------------------------ settings: data keeping (retention)

export type RetentionKey = "run_data_days" | "run_rows_days" | "memory_days" | "deleted_graph_days" | "audit_days";
export type Retention = { effective: Record<RetentionKey, number>; overrides: Partial<Record<RetentionKey, number>>;
  defaults: Record<RetentionKey, number> };

export const getRetention = (ws: number) => request<Retention>(`/workspaces/${ws}/retention`);
/** null for a key = go back to the default. */
export const setRetention = (ws: number, changes: Partial<Record<RetentionKey, number | null>>) =>
  request<Retention>(`/workspaces/${ws}/retention`, { method: "PATCH", body: JSON.stringify(changes) });
/** Permanently deletes your account and personal data. Needs your password. */
export const deleteMyAccount = (password: string) =>
  request<unknown>("/auth/me", { method: "DELETE", body: JSON.stringify({ password }) });

// ------------------------------------------------------------------ company databases (read-only)

export type DataSource = {
  id: number; workspace_id: number; name: string; kind: string; description: string;
  /** connected = the company's own database; provisioned = a store Hephaestus created and manages */
  mode: "connected" | "provisioned";
  address: string; // "postgres · host:5432/db" - never the user or password
  max_rows: number; table_count: number; last_tested_at: string | null; last_error: string | null; created_at: string;
  dictionary: DataDictionary; dictionary_warnings: string[];
  writes_enabled?: boolean; // a separate write login is saved (Update records)
  ssh?: SshView | null;      // reached through the company's SSH bastion
  rotation_due?: boolean; secrets_changed_at?: string | null;   // change the login (platform gap 3)
};
/** Where each standard business concept lives in this company's tables + its policies and "today" date. */
export type DataDictionary = {
  today?: string; currency?: string; notes?: string; policies?: Record<string, string>;
  timezone?: string; sensitive_data?: boolean; audit_id_columns?: string[];
  /** column name -> hide | initials | last4 | year | age | redact (workflows and AI always get masked values) */
  masking?: Record<string, string>; unmasked_roles?: ("owner" | "editor")[];
  /** tables workflows may change (Update records): {"orders": {"key": "id", "update": ["status"], "insert": [...]}} */
  writable?: Record<string, { key: string; update?: string[]; insert?: string[]; approval?: boolean }>;
  concepts?: Record<string, { table: string; columns?: Record<string, string>; notes?: string }>;
};
export type BusinessConcept = { name: string; label: string; fields: string[]; about?: string };
export const listBusinessConcepts = () => request<BusinessConcept[]>("/business-concepts");
export type DataTable = { name: string; columns: { name: string; type: string }[] };
export type QueryResult = { columns: string[]; rows: Record<string, unknown>[]; row_count: number; truncated: boolean };

export const listDataSources = (workspaceId: number) => request<DataSource[]>(`/workspaces/${workspaceId}/data-sources`);
/** Owners only. The server tests the connection and reads the tables before saving. */
/** Reaching a database through the company's SSH bastion (platform gap 1). */
export type SshSettings = { host: string; port: number; user: string; host_key_fingerprint: string; key_token?: string };
export type SshView = { host: string; port: number; user: string; host_key_fingerprint: string; public_key: string } | { error: string };
/** A new key pair: the PUBLIC key for the company's IT; the private key stays inside the opaque token (never shown). */
export const newSshKey = (workspaceId: number) =>
  request<{ key_token: string; public_key: string }>(`/workspaces/${workspaceId}/data-sources/ssh-key`, { method: "POST" });
export const createDataSource = (workspaceId: number, body: { name: string; url: string; description: string; max_rows: number; ssh?: SshSettings }) =>
  request<DataSource>(`/workspaces/${workspaceId}/data-sources`, { method: "POST", body: JSON.stringify(body) });
export const updateDataSource = (id: number, body: Partial<{ name: string; url: string; write_url: string | null; description: string; max_rows: number; dictionary: DataDictionary | null }>) =>
  request<DataSource>(`/data-sources/${id}`, { method: "PATCH", body: JSON.stringify(body) });
/** A Hephaestus store needs its name typed back (confirmName); a connected database is only disconnected. */
export const deleteDataSource = (id: number, confirmName?: string) =>
  request<void>(`/data-sources/${id}`, { method: "DELETE", body: JSON.stringify(confirmName ? { confirm_name: confirmName } : {}) });
export type StoreKind = "postgres" | "duckdb";
export const storeCapabilities = () => request<Record<StoreKind, boolean>>("/data-stores/capabilities");
export const createDataStore = (workspaceId: number, body: { kind: StoreKind; name: string; description: string }) =>
  request<DataSource>(`/workspaces/${workspaceId}/data-stores`, { method: "POST", body: JSON.stringify(body) });
export type ImportMode = "create" | "replace" | "append";
export type ImportResult = { table: string; rows: number; columns: string[]; mode: ImportMode };
export const importIntoStore = (id: number, file: File, fields: { table: string; mode: ImportMode; sheet?: string }) =>
  postFile<ImportResult>(`/data-sources/${id}/import`, file, { table: fields.table, mode: fields.mode, sheet: fields.sheet ?? "" });
export const testDataSource = (id: number) => request<DataSource>(`/data-sources/${id}/test`, { method: "POST" });
export const getDataSourceSchema = (id: number) => request<{ tables: DataTable[] }>(`/data-sources/${id}/schema`);
export const tryDataSourceQuery = (id: number, sql: string) =>
  request<QueryResult>(`/data-sources/${id}/query`, { method: "POST", body: JSON.stringify({ sql }) });

/** Task / work queue: follow-ups made by workflows ("Create task" block, agent tools) or people. */
export type TaskPriority = "urgent" | "high" | "normal" | "low";
export type TaskStatus = "open" | "in_progress" | "done" | "cancelled";
export type WorkTask = {
  id: number; title: string; details: string; priority: TaskPriority; status: TaskStatus; assignee: string;
  due_at: string | null; source: string; graph_id: number | null; run_id: number | null; note: string;
  data: Record<string, unknown>; created_at: string; completed_at: string | null;
};
export const listTasks = (workspaceId: number, status = "active", assignee = "") =>
  request<WorkTask[]>(`/workspaces/${workspaceId}/tasks?status=${encodeURIComponent(status)}&assignee=${encodeURIComponent(assignee)}`);
export const createTask = (workspaceId: number, body: { title: string; details?: string; priority?: TaskPriority; assignee?: string; due_in_days?: number }) =>
  request<WorkTask>(`/workspaces/${workspaceId}/tasks`, { method: "POST", body: JSON.stringify(body) });
export const updateTask = (id: number, body: Partial<{ status: TaskStatus; assignee: string; priority: TaskPriority; note: string; due_at: string | null }>) =>
  request<WorkTask>(`/tasks/${id}`, { method: "PATCH", body: JSON.stringify(body) });

// ------------------------------------------------------------------ product modules (editions)

export type ModuleKey = "agent_studio" | "agentic_os" | "app_builder";
export type PlatformModules = {
  enabled: ModuleKey[];
  modules: { key: ModuleKey; label: string; available: boolean }[];
  is_superadmin: boolean;
};
export type AdminModules = {
  edition: string;
  modules: { key: ModuleKey; label: string; description: string; available: boolean; enabled: boolean }[];
};

export const getPlatformModules = () => request<PlatformModules>("/platform/modules");
export const getAdminModules = () => request<AdminModules>("/platform/admin/modules");
export const setAdminModules = (enabled: ModuleKey[]) =>
  request<AdminModules>("/platform/admin/modules", { method: "PUT", body: JSON.stringify({ enabled }) });

// --- Agentic OS: fleet, runs across agents, kill switch (API: routes/fleet.py) ---
export type FleetAgent = {
  id: number; name: string; status: "live" | "draft" | "paused"; paused: boolean;
  published_version: number | null; active_triggers: boolean;
  runs_7d: number; failed_7d: number; error_rate: number | null; cost_7d_usd: number;
  last_run: { id: number; status: string; at: string } | null; updated_at: string;
  owner: Person | null; visibility: Visibility; my_access: Access;
};
export type Fleet = { workspace_id: number; workspace_paused: boolean; window_days: number; agents: FleetAgent[] };
export type WorkspaceRun = {
  id: number; graph_id: number; graph_name: string; status: string; trigger_kind: string;
  created_at: string; finished_at: string | null; error: string | null;
};

export function getFleet(workspaceId: number): Promise<Fleet> {
  return request<Fleet>(`/workspaces/${workspaceId}/fleet`);
}
export function listWorkspaceRuns(workspaceId: number, limit = 100): Promise<WorkspaceRun[]> {
  return request<WorkspaceRun[]>(`/workspaces/${workspaceId}/runs?limit=${limit}`);
}
export function pauseAgent(graphId: number): Promise<{ paused: boolean; stopped_runs: number }> {
  return request(`/graphs/${graphId}/pause`, { method: "POST" });
}
export function resumeAgent(graphId: number): Promise<{ paused: boolean }> {
  return request(`/graphs/${graphId}/resume`, { method: "POST" });
}
export function pauseWorkspaceAgents(workspaceId: number): Promise<{ workspace_paused: boolean; stopped_runs: number }> {
  return request(`/workspaces/${workspaceId}/pause-agents`, { method: "POST" });
}
export function resumeWorkspaceAgents(workspaceId: number): Promise<{ workspace_paused: boolean }> {
  return request(`/workspaces/${workspaceId}/resume-agents`, { method: "POST" });
}

// --------------------------------------------------------------------------- //
// Roles as data (PRD I-01, I-02) and ownership, visibility, sharing (V-01 to V-08)
// --------------------------------------------------------------------------- //

export type Visibility = "private" | "workspace";
export type Access = "view" | "edit" | "manage";
export type Person = { id: number; name: string; email: string };

export type PermissionInfo = { key: string; label: string; module: "build" | "operate" | "apps" | "admin"; locked: boolean };
export type PermissionMatrix = {
  catalog: PermissionInfo[];
  roles: { id: Role; label: string; editable: boolean }[];
  matrix: Record<string, string[]>;
  defaults: Record<string, string[]>;
  my_role: Role;
  my_permissions: string[];
};
export const getPermissions = (ws: number) => request<PermissionMatrix>(`/workspaces/${ws}/permissions`);
export const savePermissions = (ws: number, matrix: Record<string, string[]>) =>
  request<PermissionMatrix>(`/workspaces/${ws}/permissions`, { method: "PUT", body: JSON.stringify({ matrix }) });

export type Sharing = {
  graph_id: number; workspace_id: number | null; owner: Person | null; visibility: Visibility;
  shares: (Person & { access: "view" | "edit" })[]; my_access: Access | null;
};
export const getSharing = (graphId: number | string) => request<Sharing>(`/graphs/${graphId}/sharing`);
export const saveSharing = (graphId: number | string, visibility: Visibility,
                            shares: { user_id: number; access: "view" | "edit" }[]) =>
  request<Sharing>(`/graphs/${graphId}/sharing`, { method: "PUT", body: JSON.stringify({ visibility, shares }) });
export const transferAgent = (graphId: number | string, userId: number) =>
  request<Graph>(`/graphs/${graphId}/transfer`, { method: "POST", body: JSON.stringify({ user_id: userId }) });

// --------------------------------------------------------------------------- //
// Agent registry and agent cards (PRD R-05)
// --------------------------------------------------------------------------- //

export type CardSkill = { name: string; description: string };
export type DataScope = { kind: "database" | "system"; name: string; access: "read" | "write"; id?: number; tables?: string[] };
export type AgentCard = {
  id: number; workspace_id: number | null; name: string; description: string;
  purpose: string; skills: CardSkill[]; tags: string[];
  status: "live" | "draft" | "paused"; version: number; published_version: number | null;
  owner: Person | null; visibility: Visibility; listening: boolean; updated_at: string; my_access: Access;
  inputs: string[]; models: { block: string; model: string }[]; data_scope: DataScope[];
  saved_keys: { id: number; name: string }[]; triggers: string[]; human_approval: boolean;
  capabilities: string[]; blocks: number;
};
export const getRegistry = (ws: number, includeDrafts = false) =>
  request<AgentCard[]>(`/workspaces/${ws}/registry${includeDrafts ? "?include_drafts=true" : ""}`);
export const getAgentCard = (graphId: number | string) => request<AgentCard>(`/graphs/${graphId}/card`);
export const saveAgentCard = (graphId: number | string, card: { purpose: string; skills: CardSkill[]; tags: string[] }) =>
  request<AgentCard>(`/graphs/${graphId}/card`, { method: "PUT", body: JSON.stringify(card) });
export const getA2ACard = (graphId: number | string) => request<Record<string, unknown>>(`/graphs/${graphId}/card/a2a`);

// --------------------------------------------------------------------------- //
// App builder (PRD A-01, A-02, A-07)
// --------------------------------------------------------------------------- //

export type BlockType = "text" | "metric" | "table" | "task_list" | "approvals" | "latest_result" | "agent_form" | "agent_chat"
  | "object_table" | "object_detail" | "object_form" | "object_search" | "object_related" | "chart";
export type AppBlock = { id: string; type: BlockType; width: 3 | 4 | 6 | 8 | 12; config: Record<string, unknown> };
export type AppRow = { id: string; blocks: AppBlock[] };
export type AppPage = { id: string; title: string; path: string; rows: AppRow[] };
export type AppQuery = {
  id: string; name: string; data_source_id: number; mode: "table" | "sql";
  table?: string; columns?: string[]; sql?: string; limit?: number;
};
export type AppDefinition = { pages: AppPage[]; queries: AppQuery[] };
export type HApp = {
  id: number; workspace_id: number; name: string; slug: string; owner: Person | null; visibility: Visibility;
  published_version: number | null; my_access: Access; created_at: string; updated_at: string;
  draft?: AppDefinition; theme?: Record<string, unknown> | null;
};
export type BlockSchema = {
  type?: string; title?: string; description?: string; enum?: string[]; minimum?: number; maximum?: number;
  maxLength?: number; format?: string; "x-ref"?: string; properties?: Record<string, BlockSchema>; required?: string[];
};
export type BlockTypeInfo = { type: BlockType; label: string; description: string; settings_schema: BlockSchema; data: string };
export type LiveApp = { app: HApp; version: number; definition: AppDefinition; theme: Record<string, unknown> | null };
export type AppVersion = { version: number; created_at: string; by: Person | null; live: boolean };
export type BlockData = {
  columns?: string[]; rows?: Record<string, unknown>[]; row_count?: number; masked_columns?: string[];
  value?: unknown; tasks?: { id: number; title: string; assignee: string | null; priority: string; status: string; due_at: string | null }[];
  /** Approvals block: what waits for MY decision (paused workflow steps, record-change requests) */
  items?: { kind: "run" | "action"; id: number; graph_id?: number; node_id?: string; title: string; message: string; created_at: string | null }[];
  /** Latest result block: the last answer of a workflow, shown, never re-run */
  workflow?: string; text?: string | null; run_id?: number; finished_at?: string | null; data?: unknown;
  citations?: { status: string; message: string } | null;
};

export const listApps = (ws: number) => request<HApp[]>(`/workspaces/${ws}/apps`);
/** template "command_center": a ready Command center (briefing, my approvals and tasks, key objects, chat) */
export const createApp = (ws: number, name: string, slug: string, template: "blank" | "command_center" = "blank") =>
  request<HApp>(`/workspaces/${ws}/apps`, { method: "POST", body: JSON.stringify({ name, slug, template }) });
export const getApp = (id: number | string) => request<HApp>(`/apps/${id}`);
export const saveAppDraft = (id: number | string, body: { definition?: AppDefinition; name?: string; theme?: Record<string, unknown> | null }) =>
  request<HApp>(`/apps/${id}`, { method: "PUT", body: JSON.stringify(body) });
export const deleteApp = (id: number | string) => request<void>(`/apps/${id}`, { method: "DELETE" });
export const publishApp = (id: number | string) => request<{ version: number }>(`/apps/${id}/publish`, { method: "POST" });
export const rollbackApp = (id: number | string, version: number) =>
  request<{ version: number }>(`/apps/${id}/rollback/${version}`, { method: "POST" });
export const listAppVersions = (id: number | string) => request<AppVersion[]>(`/apps/${id}/versions`);
export const getLiveApp = (ws: number, slug: string) => request<LiveApp>(`/workspaces/${ws}/live-apps/${slug}`);
export const appLogoUrl = (id: number | string, version: "live" | "draft", bust?: string) =>
  `/api/apps/${id}/logo?version=${version}${bust ? `&v=${encodeURIComponent(bust)}` : ""}`;
export const getBlockTypes = () => request<BlockTypeInfo[]>(`/app-block-types`);
export type ChartPoint = { x: string | number | null; y: number | null; small?: boolean };
export type ChartData = { points: ChartPoint[]; truncated: boolean; skipped?: number; x_kind: "time" | "category"; y_label: string };
export const getChartData = (appId: number | string, blockId: string, version: "live" | "draft") =>
  request<ChartData>(`/apps/${appId}/blocks/${blockId}/data`, { method: "POST", body: JSON.stringify({ version }) });
export const getBlockData = (appId: number | string, blockId: string, version: "live" | "draft") =>
  request<BlockData>(`/apps/${appId}/blocks/${blockId}/data`, { method: "POST", body: JSON.stringify({ version }) });
export type ObjectAction = { name: string; label: string; kind: "update" | "create"; approval: boolean; confirm?: string | null;
  inputs: { property: string; required: boolean; type: OntologyPropertyType }[] };
export type ObjectBlockData = { type: string; key?: string | null; properties?: string[]; rows?: Record<string, unknown>[];
  truncated?: boolean; record?: Record<string, unknown> | null; links?: Record<string, { type: string; rows: Record<string, unknown>[]; error?: string }>;
  actions?: ObjectAction[]; open_page?: string | null; title?: string | null; error?: string;
  /** Search and Related blocks (graph): the path to each row, and a calm state when the graph can't answer. */
  paths?: [string, string][][]; state?: "graph_off" | "updating" | "no_record"; message?: string };
export type ActionResult = { status: "applied" | "pending" | "unchanged"; text: string; request_id?: number };
export const getObjectBlockData = (appId: number | string, blockId: string, version: "live" | "draft",
  options: { search?: string; key?: string } = {}) =>
  request<ObjectBlockData>(`/apps/${appId}/blocks/${blockId}/data`, { method: "POST", body: JSON.stringify({ version, ...options }) });
export const runBlockAction = (appId: number | string, blockId: string, body: { action: string; key?: unknown; inputs?: Record<string, unknown> }) =>
  request<ActionResult>(`/apps/${appId}/blocks/${blockId}/action`, { method: "POST", body: JSON.stringify(body) });
export type ActionRequest = { id: number; workspace_id: number; app_id: number | null; object_type: string; action: string;
  label: string; key: string | null; inputs: Record<string, unknown>; status: "pending" | "applied" | "rejected" | "failed";
  preview: { table: string; operation: string; changes: { record_key: string; before: Record<string, unknown> | null; after: Record<string, unknown> }[] } | null;
  requested_by: number | null; decided_by: number | null; decided_at: string | null; reason: string; error: string | null; created_at: string };
export const getActionRequest = (id: number | string) => request<ActionRequest>(`/action-requests/${id}`);
export const approveActionRequest = (id: number | string) => request<ActionRequest>(`/action-requests/${id}/approve`, { method: "POST" });
export const rejectActionRequest = (id: number | string, reason: string) =>
  request<ActionRequest>(`/action-requests/${id}/reject`, { method: "POST", body: JSON.stringify({ reason }) });
export const importOntologyIntoKnowledge = (kb: number | string) =>
  request<{ created: number; updated: number; problems: { file: string; reason: string }[] }>(`/knowledge/${kb}/import-ontology`, { method: "POST" });
export const getAppSharing = (id: number | string) => request<Sharing>(`/apps/${id}/sharing`);
export const saveAppSharing = (id: number | string, visibility: Visibility, shares: { user_id: number; access: "view" | "edit" }[]) =>
  request<Sharing>(`/apps/${id}/sharing`, { method: "PUT", body: JSON.stringify({ visibility, shares }) });
export const transferApp = (id: number | string, userId: number) =>
  request<HApp>(`/apps/${id}/transfer`, { method: "POST", body: JSON.stringify({ user_id: userId }) });

export type BlockAgent = { agent: { id: number; name: string; published_version: number | null; paused: boolean }; inputs: string[]; chat: boolean };
export type BlockRun = { run_id: number; status: string; output: unknown; error: string | null };
export const getBlockAgent = (appId: number | string, blockId: string, version: "live" | "draft") =>
  request<BlockAgent>(`/apps/${appId}/blocks/${blockId}/agent?version=${version}`);
export const startBlockRun = (appId: number | string, blockId: string, version: "live" | "draft",
                              body: { input?: Record<string, unknown>; message?: string; session_id?: string }) =>
  request<{ run_id: number; status: string }>(`/apps/${appId}/blocks/${blockId}/runs`, { method: "POST", body: JSON.stringify({ version, ...body }) });
export const readBlockRun = (appId: number | string, blockId: string, runId: number, version: "live" | "draft") =>
  request<BlockRun>(`/apps/${appId}/blocks/${blockId}/runs/${runId}?version=${version}`);

// --------------------------------------------------------------------------- //
// Knowledge (PRD B-11): reviewed pages (OKF) and documents, searched with citations
// --------------------------------------------------------------------------- //

export type KnowledgeBase = { id: number; workspace_id: number; name: string; description: string; sensitive: boolean;
  pages: number; approved_pages: number; documents: number; updated_at: string };
export type KnowledgePageSummary = { id: number; kb_id: number; slug: string; type: string; title: string;
  status: "draft" | "approved"; version: number; approved_version: number | null; approved_at: string | null; updated_at: string };
export type KnowledgePage = KnowledgePageSummary & { body: string; meta: Record<string, unknown>;
  approved_title: string | null; approved_body: string | null };
export type KnowledgePageVersion = { version: number; title: string; type: string; body: string; created_at: string;
  by: string | null; approved: boolean };
export type KnowledgeDocument = { id: number; kb_id: number; name: string; status: "queued" | "ready" | "failed";
  pages: number; chunks: number; warnings: string[]; error: string | null; file_id: string | null;
  approved_at: string | null; approved_by: number | null; created_at: string };
export type KnowledgeAnswer = {
  pages: { page_id: number; title: string; type: string; version: number; slug: string; text: string }[];
  passages: { document_id: number; document: string; page: number; text: string; score: number }[];
};

export const listKnowledgeBases = (ws: number) => request<KnowledgeBase[]>(`/workspaces/${ws}/knowledge`);
export const createKnowledgeBase = (ws: number, body: { name: string; description?: string; sensitive?: boolean }) =>
  request<KnowledgeBase>(`/workspaces/${ws}/knowledge`, { method: "POST", body: JSON.stringify(body) });
export const getKnowledgeBase = (id: number | string) => request<KnowledgeBase>(`/knowledge/${id}`);
export const updateKnowledgeBase = (id: number | string, body: Partial<{ name: string; description: string; sensitive: boolean }>) =>
  request<KnowledgeBase>(`/knowledge/${id}`, { method: "PATCH", body: JSON.stringify(body) });
export const listKnowledgePages = (id: number | string) => request<KnowledgePageSummary[]>(`/knowledge/${id}/pages`);
export const getKnowledgePage = (id: number | string, pageId: number) => request<KnowledgePage>(`/knowledge/${id}/pages/${pageId}`);
export const createKnowledgePage = (id: number | string, body: { title: string; type: string; body: string }) =>
  request<KnowledgePage>(`/knowledge/${id}/pages`, { method: "POST", body: JSON.stringify(body) });
export const saveKnowledgePage = (id: number | string, pageId: number, body: { title: string; type: string; body: string }) =>
  request<KnowledgePage>(`/knowledge/${id}/pages/${pageId}`, { method: "PUT", body: JSON.stringify(body) });
/** Approves the version the reviewer read; the API answers 409 if someone saved a newer one meanwhile. */
export const approveKnowledgePage = (id: number | string, pageId: number, version: number) =>
  request<KnowledgePage>(`/knowledge/${id}/pages/${pageId}/approve`, { method: "POST", body: JSON.stringify({ version }) });
export const deleteKnowledgePage = (id: number | string, pageId: number) =>
  request<void>(`/knowledge/${id}/pages/${pageId}`, { method: "DELETE" });
export const knowledgePageVersions = (id: number | string, pageId: number) =>
  request<KnowledgePageVersion[]>(`/knowledge/${id}/pages/${pageId}/versions`);
export const listKnowledgeDocuments = (id: number | string) => request<KnowledgeDocument[]>(`/knowledge/${id}/documents`);
export const approveKnowledgeDocument = (id: number | string, docId: number) =>
  request<KnowledgeDocument>(`/knowledge/${id}/documents/${docId}/approve`, { method: "POST" });
export const deleteKnowledgeDocument = (id: number | string, docId: number) =>
  request<void>(`/knowledge/${id}/documents/${docId}`, { method: "DELETE" });
export const askKnowledge = (id: number | string, query: string, limit = 8) =>
  request<KnowledgeAnswer>(`/knowledge/${id}/search`, { method: "POST", body: JSON.stringify({ query, limit }) });
export const deleteKnowledgeBase = (id: number | string) => request<void>(`/knowledge/${id}`, { method: "DELETE" });
/** Fetches the bundle first so a refusal (for example a sensitive base) shows its reason instead of a broken download. */
export async function downloadKnowledgeBundle(id: number | string): Promise<Blob> {
  const response = await fetch(`/api/knowledge/${id}/export.okf.zip`, { credentials: "include", cache: "no-store" });
  if (!response.ok) {
    const body = await response.json().catch(() => undefined);
    const detail = typeof body?.detail === "string" ? body.detail : body?.detail?.message;
    throw new ApiError(detail ?? fallbackError(response.status, body !== undefined), response.status);
  }
  return response.blob();
}

async function postFile<T>(path: string, file: File, fields: Record<string, string> = {}): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  for (const [key, value] of Object.entries(fields)) form.append(key, value);
  const response = await fetch(`/api${path}`, { method: "POST", body: form, credentials: "include" });
  if (!response.ok) {
    const body = await response.json().catch(() => undefined);
    const detail = typeof body?.detail === "string" ? body.detail : body?.detail?.message;
    throw new ApiError(detail ?? `Upload failed (${response.status}).`, response.status);
  }
  return response.json();
}
export const addKnowledgeDocument = (id: number | string, file: File) => postFile<KnowledgeDocument>(`/knowledge/${id}/documents`, file);
export const importKnowledgeBundle = (id: number | string, file: File) =>
  postFile<{ created: number; updated: number; unchanged: number; problems: { file: string; reason: string }[] }>(`/knowledge/${id}/import`, file);

// ------------------------------------------------------------------ ontology (slice 3a)
export type OntologyPropertyType = "text" | "number" | "date" | "datetime" | "boolean" | "id";
export type OntologyPriority = "critical" | "high" | "normal" | "low";
export type OntologyProperty = { type: OntologyPropertyType; label?: string; description?: string; sensitive?: boolean; mask?: string; priority?: OntologyPriority };
export type OntologyMapping = { data_source_id: number; table: string; columns: Record<string, string>; where?: string; notes?: string };
export type OntologyActionDef = { name: string; label?: string; kind: "update" | "create"; set: Record<string, string | number | boolean | null>;
  inputs: { property: string; required: boolean }[]; approval: boolean; confirm?: string };
export type OntologyType = { label: string; description?: string; key?: string; priority?: OntologyPriority;
  properties: Record<string, OntologyProperty>; mappings: OntologyMapping[]; actions?: OntologyActionDef[] };
export type OntologyLink = { name: string; from: string; to: string; via: string; label?: string };
export type OntologyDefinition = { types: Record<string, OntologyType>; links: OntologyLink[] };
export type OntologyView = { workspace_id: number; draft: OntologyDefinition; published: OntologyDefinition | null;
  published_version: number | null; updated_at: string; draft_changed: boolean; warnings: string[] };
export type OntologyVersion = { version: number; note: string; created_at: string; types: number; live: boolean };
export type ObjectRequest = { action: "describe" | "find" | "get" | "related"; type: string;
  filters?: { property: string; op: string; value: unknown }[]; key?: unknown; link?: string; order?: string; limit?: number };
export type ObjectResult = { type: string; rows: Record<string, unknown>[]; row_count: number; truncated: boolean; source: string };

export const getOntology = (ws: number) => request<OntologyView>(`/workspaces/${ws}/ontology`);
export const saveOntology = (ws: number, draft: OntologyDefinition, base: string) =>
  request<OntologyView>(`/workspaces/${ws}/ontology`, { method: "PUT", body: JSON.stringify({ draft, base_updated_at: base }) });
export const publishOntology = (ws: number, base: string) =>
  request<OntologyView>(`/workspaces/${ws}/ontology/publish`, { method: "POST", body: JSON.stringify({ base_updated_at: base }) });
export const ontologyVersions = (ws: number) => request<OntologyVersion[]>(`/workspaces/${ws}/ontology/versions`);
export const rollbackOntology = (ws: number, version: number) =>
  request<OntologyView>(`/workspaces/${ws}/ontology/rollback/${version}`, { method: "POST" });
export const tryOntology = (ws: number, req: ObjectRequest) =>
  request<ObjectResult>(`/workspaces/${ws}/ontology/try`, { method: "POST", body: JSON.stringify({ request: req }) });
export const ontologyExportUrl = (ws: number) => `/api/workspaces/${ws}/ontology/export.okf.zip`;

// ------------------------------------------------------------------ discovery (steps 3a + 3c)
export type DiscoveredTable = {
  name: string; kind: "table" | "view"; rows?: number; rows_capped?: boolean;
  columns: { name: string; type: string; nullable: boolean }[];
  key: string | null; key_evidence: "primary key" | "unique in sample" | null;
  foreign_keys: { column: string; to_table: string; to_column: string }[];
  sensitive: Record<string, string>;
};
export type DiscoveredLink = { from_table: string; column: string; to_table: string; to_column: string; evidence: "foreign key" | "same name" };
export type DiscoveryReport = { data_source_id: number; name: string; tables: DiscoveredTable[]; links: DiscoveredLink[]; warnings: string[] };
export type OntologyProposal = {
  proposal: { types: Record<string, OntologyType>; links: OntologyLink[] };
  skipped: { table: string; type?: string; reason: string }[];
  report: DiscoveryReport;
  /** present when "Improve names with AI" was used: what the code applied and what it refused, with reasons */
  ai: { model: string; applied: string[]; ignored: string[]; limits: string[]; tokens: { input: number; output: number } } | null;
};
/** Reads the database's real structure (code only) and proposes types, keys, links and masks. Saves nothing.
 *  With `ai`, the company's saved AI key suggests names/labels/masks - the API keeps only suggestions about real
 *  tables and columns, and masks can only get stricter. */
export const proposeOntology = (ws: number, dataSourceId: number, ai?: { credential_id: number; model: string }) =>
  request<OntologyProposal>(`/workspaces/${ws}/ontology/proposal`, { method: "POST",
    body: JSON.stringify({ data_source_id: dataSourceId, ...(ai ? { ai } : {}) }) });

// --- HelixDB graph copy (graph and meaning search over the ontology)
export type GraphCopyStatus = {
  enabled: boolean; status: "never" | "idle" | "running" | "done" | "failed" | "unavailable";
  counts: Record<string, number>; capped: string[]; failed: Record<string, string>;
  started_at: string | null; finished_at: string | null; error: string | null;
};
export type ExploreLink = { type: string; rows: Record<string, unknown>[]; truncated: boolean; direction: "out" | "in" };
// keys_masked: types whose key is masked - their records are shown but can't be opened by key
export type ExploreRecord = { type: string; record: Record<string, unknown> | null; links: Record<string, ExploreLink>; keys_masked: string[] };
export type SearchResult = ObjectResult & { rows: (Record<string, unknown> & { _score?: number })[]; keys_masked: string[] };
export const graphStatus = (ws: number) => request<GraphCopyStatus>(`/workspaces/${ws}/ontology/graph/status`);
export const graphSyncNow = (ws: number) => request<{ status: string }>(`/workspaces/${ws}/ontology/graph/sync`, { method: "POST" });
export const exploreRecord = (ws: number, type: string, key: string) =>
  request<ExploreRecord>(`/workspaces/${ws}/ontology/graph/explore`, { method: "POST", body: JSON.stringify({ type, key }) });
export const exploreSearch = (ws: number, type: string, text: string) =>
  request<SearchResult>(`/workspaces/${ws}/ontology/graph/explore`, { method: "POST", body: JSON.stringify({ type, text }) });

// ------------------------------------------------------------------ auto test questions (step 4)
export type TestQuestion = { id: string; kind: "count" | "lookup" | "filter" | "link" | "privacy" | "scope";
  priority: OntologyPriority; type: string; property?: string; question: string };
export type TestSuite = { id: number; workspace_id: number; ontology_version: number | null; budget: number;
  questions: TestQuestion[]; by_priority: Record<OntologyPriority, number>; created_at: string | null; problems?: string[] };
export type TestResult = TestQuestion & { run_id: number | null; status: "running" | "pass" | "fail" | "error";
  /** "setup" = the agent itself failed (key, model, tools) - not a wrong answer; "answer" = graded by code */
  category: "" | "setup" | "answer"; reason: string };
export type TestReport = { id: number; suite_id: number; graph_id: number; done: boolean; ready: boolean;
  setup_problems: number; note: string;
  summary: Partial<Record<OntologyPriority, { total: number; passed: number; failed: number; errors: number; setup_problems: number; running: number }>>;
  results: TestResult[] };
/** Questions from the published Ontology + the company's data, weighted by priority. No AI. */
export const generateTests = (ws: number, budget: number) =>
  request<TestSuite>(`/workspaces/${ws}/tests/generate`, { method: "POST", body: JSON.stringify({ budget }) });
export const listTestSuites = (ws: number) => request<TestSuite[]>(`/workspaces/${ws}/tests`);
export const runTests = (suiteId: number, graphId: number, questionIds?: string[]) =>
  request<TestReport>(`/tests/${suiteId}/run`, { method: "POST", body: JSON.stringify({ graph_id: graphId, question_ids: questionIds }) });
export const testReport = (testRunId: number) => request<TestReport>(`/test-runs/${testRunId}`);

// ------------------------------------------------------------------ email setup (platform gap 6)
/** Sends one test email to YOUR OWN address (owners). `delivered` = a real mail server accepted it. */
export const sendTestEmail = () =>
  request<{ to: string; backend: string; delivered: boolean; note: string }>("/platform/test-email", { method: "POST" });
