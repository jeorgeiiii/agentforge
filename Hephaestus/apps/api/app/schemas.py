from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field


NodeType = str


class GraphNode(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str = Field(min_length=1, max_length=100)
    type: str = Field(min_length=1, max_length=100)
    label: str | None = None
    config: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    model_config = ConfigDict(extra="allow")

    source: str = Field(min_length=1, max_length=100)
    target: str = Field(min_length=1, max_length=100)


class GraphDefinition(BaseModel):
    model_config = ConfigDict(extra="allow")

    nodes: list[GraphNode] = Field(min_length=1)
    edges: list[GraphEdge] = Field(default_factory=list)
    positions: dict[str, Any] | None = None


class GraphCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    # Omit to start from the default Start -> End graph.
    definition: GraphDefinition | None = None
    workspace_id: int | None = None


class GraphUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)
    definition: GraphDefinition


class GraphRead(BaseModel):
    id: int
    name: str
    description: str
    definition: GraphDefinition
    workspace_id: int | None = None
    version: int = 1
    published_version: int | None = None
    is_active: bool = False
    paused_at: datetime | None = None
    owner_id: int | None = None
    visibility: str = "workspace"
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GraphShareItem(BaseModel):
    user_id: int
    access: str = Field(default="view", pattern="^(view|edit)$")


class GraphSharingUpdate(BaseModel):
    visibility: str = Field(pattern="^(private|shared|workspace)$")
    shares: list[GraphShareItem] = Field(default_factory=list, max_length=500)


class GraphTransfer(BaseModel):
    user_id: int


class PermissionMatrixUpdate(BaseModel):
    matrix: dict[str, list[str]]


class GraphRename(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class GraphDuplicate(BaseModel):
    name: str | None = Field(default=None, max_length=200)


class GraphPublish(BaseModel):
    version: int | None = None  # default: latest


class GraphVersionRead(BaseModel):
    id: int
    graph_id: int
    version: int
    name: str
    description: str
    definition: dict[str, Any]
    compiled_hash: str | None = None
    created_by: int | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RunCreate(BaseModel):
    input: dict[str, Any] = Field(default_factory=dict)
    # Editor test runs: pinned block results are used instead of running those blocks again.
    editor_test: bool = False
    # "Execute step": run only this block and the blocks that lead to it.
    until: str | None = Field(default=None, max_length=100)


class RunRead(BaseModel):
    id: int
    graph_id: int
    workflow_id: str
    status: str
    input: dict[str, Any]
    created_at: datetime
    graph_version: int | None = None
    trigger_kind: str = "manual"
    output: Any = None
    error: str | None = None
    finished_at: datetime | None = None
    retry_of_run_id: int | None = None

    model_config = ConfigDict(from_attributes=True)


class RunDetail(RunRead):
    state: dict[str, Any] | None = None


class ApprovalDecision(BaseModel):
    node_id: str = Field(min_length=1, max_length=100)
    approved: bool
    comment: str = Field(default="", max_length=2000)


# ----- auth & workspaces -------------------------------------------------


class SignupRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)  # the rules live in services/passwords.py
    name: str = Field(default="", max_length=200)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=1, max_length=256)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class AcceptInvitationNewAccount(BaseModel):
    """A person without an account accepts an invitation: the link proves they own the invited address."""
    token: str = Field(min_length=10, max_length=200)
    name: str = Field(default="", max_length=200)
    password: str = Field(min_length=1, max_length=256)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=256)


class UserRead(BaseModel):
    id: int
    email: str
    name: str
    created_at: datetime
    mfa_enabled_at: datetime | None = None   # two-step sign-in is on (platform gap 7)

    model_config = ConfigDict(from_attributes=True)


class LoginResponse(BaseModel):
    """A session - or, when two-step sign-in is on, only mfa_required + mfa_token (POST /auth/login/mfa next)."""
    user: UserRead | None = None
    token: str | None = None
    expires_at: datetime | None = None
    mfa_required: bool = False
    mfa_token: str | None = None


class ApiKeyCreate(BaseModel):
    label: str = Field(default="", max_length=200)
    scope: str = "full"                  # full | run | read (run / read: MCP only)
    workspace_id: int | None = None      # limit the key to one workspace


class ApiKeyRead(BaseModel):
    id: int
    label: str
    prefix: str
    scope: str = "full"
    workspace_id: int | None = None
    created_at: datetime
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ApiKeyCreated(ApiKeyRead):
    key: str  # shown once


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class WorkspaceRead(BaseModel):
    id: int
    name: str
    role: str
    created_at: datetime
    require_mfa: bool = False


class MemberAdd(BaseModel):
    user_id: int | None = None
    email: str | None = None
    role: str = "editor"


class MemberRoleUpdate(BaseModel):
    role: str


class MemberRead(BaseModel):
    user_id: int
    email: str
    name: str
    role: str


# ----- triggers ----------------------------------------------------------


class TriggerRead(BaseModel):
    id: int
    node_id: str
    kind: str
    active: bool
    url: str | None = None
    config: dict[str, Any]
    schedule_id: str | None = None


class ChatTriggerMessage(BaseModel):
    message: str = Field(min_length=1, max_length=20000)
    session_id: str = Field(min_length=1, max_length=100)
    wait: bool = True


# ----- credentials -------------------------------------------------------


class CredentialCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    type: str
    data: dict[str, Any]
    workspace_id: int | None = None


class CredentialUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    data: dict[str, Any] | None = None


class CredentialRead(BaseModel):
    id: int
    name: str
    type: str
    workspace_id: int | None = None
    created_at: datetime
    updated_at: datetime
    secret_changed_at: datetime | None = None   # when the secret itself last changed (platform gap 3)

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def rotation_due(self) -> bool:
        """Older than SECRET_ROTATION_DAYS (oauth2 sign-in tokens refresh themselves)."""
        from .services.rotation import is_due

        return self.type != "oauth2" and is_due(self.secret_changed_at)


class OAuthStart(BaseModel):
    provider: str = ""
    connector: str | None = None  # integration id (google_sheets ...): provider + scopes come from its definition
    credential_name: str = Field(min_length=1, max_length=200)
    workspace_id: int | None = None
    scopes: list[str] | None = None
    preset: str | None = None   # ready-made sign-in (youtube_read, microsoft_mail_read ...): provider + its scopes
    # "OAuth2 API" for any service: {authorize_url, token_url, client_id, client_secret, scopes, extra?, pkce?, client_auth?}
    custom: dict[str, Any] | None = None


# ----- hephaestus -----------------------------------------------------------


class HephaestusRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=10000)
    # optional: give the hephaestus the graph being edited as context
    graph: dict[str, Any] | None = None


class HephaestusGenerateRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=10000)


class HephaestusEditRequest(BaseModel):
    definition: dict[str, Any]
    instruction: str = Field(min_length=1, max_length=10000)
    selected_node_id: str | None = None


class HephaestusPatchRequest(BaseModel):
    definition: dict[str, Any]
    patch: dict[str, Any]


class HephaestusExplainRequest(BaseModel):
    definition: dict[str, Any]
    node_id: str


class HephaestusFixRunRequest(BaseModel):
    graph_id: int
    run_id: int


class HephaestusResponse(BaseModel):
    content: str


class ChatMessageCreate(BaseModel):
    session_id: str = Field(min_length=1, max_length=100)
    role: str = Field(min_length=1, max_length=20)
    content: str = Field(min_length=1, max_length=50000)
    graph_data: dict[str, Any] | None = None


class ChatMessageRead(BaseModel):
    id: int
    session_id: str
    role: str
    content: str
    graph_data: dict[str, Any] | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

