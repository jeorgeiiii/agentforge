from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

JSONType = JSON().with_variant(JSONB, "postgresql")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------------- #
# Cluster 1 - users, sessions, API keys
# --------------------------------------------------------------------------- #


class UserRecord(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(300), nullable=False)
    name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # None = the address is not confirmed yet (self sign-up with EMAIL_VERIFICATION_REQUIRED=true)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    password_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # two-step sign-in (platform gap 7, services/mfa.py): secrets encrypted; recovery codes as hashes only
    mfa_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    mfa_pending_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    mfa_enabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    mfa_recovery: Mapped[list[str] | None] = mapped_column(JSONType, nullable=True)
    mfa_last_step: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class AuthTokenRecord(Base):
    """One-time links sent by email: password reset and email verification. Only the SHA-256 of the token is
    stored; a token works once, until expires_at, and only the newest token of a purpose per user is valid."""
    __tablename__ = "auth_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)  # reset_password | verify_email
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SessionRecord(Base):
    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    # only a SHA-256 of the token is stored; the raw token lives in the user's cookie
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    user_agent: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    ip_address: Mapped[str] = mapped_column(String(64), default="", nullable=False)


class ApiKeyRecord(Base):
    __tablename__ = "api_keys"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    prefix: Mapped[str] = mapped_column(String(16), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    # least privilege: "full" = everything the person may do; "run" / "read" = MCP only (run exposed workflows /
    # read-only look-ups), and with workspace_id only in that workspace
    scope: Mapped[str] = mapped_column(String(10), default="full", server_default="full", nullable=False)
    workspace_id: Mapped[int | None] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


# --------------------------------------------------------------------------- #
# Cluster 2 - workspaces & memberships
# --------------------------------------------------------------------------- #


class WorkspaceRecord(Base):
    __tablename__ = "workspaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    # Cluster 18: per-workspace overrides of the retention defaults (None = use defaults)
    retention: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    # Cluster 13: operator-set quota overrides (None = platform defaults)
    limits: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    # Cluster 16: soft delete (restorable until retention purges it)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    # Kill switch (PRD R-12): every agent in the workspace is paused
    agents_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Roles as data (PRD I-01, I-02): {role: [permission keys]}; None = the defaults in services/permissions.py
    role_permissions: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    # every member must use two-step sign-in to use this workspace (admin setting)
    require_mfa: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))


class InvitationRecord(Base):
    """Cluster 16 - an emailed invite to join a workspace. Only the token's SHA-256 is stored."""

    __tablename__ = "invitations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    invited_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    accepted_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MembershipRecord(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("workspace_id", "user_id", name="uq_membership"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # owner | editor | viewer | executive
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# --------------------------------------------------------------------------- #
# Cluster 3 - graphs & versions
# --------------------------------------------------------------------------- #


class GraphRecord(Base):
    __tablename__ = "graphs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Native JSONB on PostgreSQL, standard JSON fallback on SQLite
    definition: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    # Columns below were added later; server defaults let the startup migration add them.
    workspace_id: Mapped[int | None] = mapped_column(ForeignKey("workspaces.id"), index=True, nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    published_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Kill switch (PRD R-12): a paused agent starts no new runs
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Ownership and visibility (PRD V-01 to V-08): one owner; private | shared | workspace
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    visibility: Mapped[str] = mapped_column(String(20), default="workspace", server_default="workspace", nullable=False)
    # Agent card (PRD R-05): what the owner says the agent is for - purpose, skills, tags. The rest is derived.
    card: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)

    runs: Mapped[list["RunRecord"]] = relationship(back_populates="graph", cascade="all, delete-orphan")
    versions: Mapped[list["GraphVersionRecord"]] = relationship(back_populates="graph", cascade="all, delete-orphan")


class GraphShareRecord(Base):
    """One person an agent is shared with, at View or Edit (PRD V-03)."""

    __tablename__ = "graph_shares"
    __table_args__ = (UniqueConstraint("graph_id", "user_id", name="uq_graph_share"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    graph_id: Mapped[int] = mapped_column(ForeignKey("graphs.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    access: Mapped[str] = mapped_column(String(10), nullable=False)  # view | edit
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class GraphVersionRecord(Base):
    __tablename__ = "graph_versions"
    __table_args__ = (UniqueConstraint("graph_id", "version", name="uq_graph_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    graph_id: Mapped[int] = mapped_column(ForeignKey("graphs.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    compiled_ir: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    compiled_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    graph: Mapped[GraphRecord] = relationship(back_populates="versions")


# --------------------------------------------------------------------------- #
# Cluster 6 - runs
# --------------------------------------------------------------------------- #


class RunRecord(Base):
    __tablename__ = "runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    graph_id: Mapped[int] = mapped_column(ForeignKey("graphs.id"), nullable=False)
    workflow_id: Mapped[str] = mapped_column(String(200), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="queued", nullable=False)
    input: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    graph_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    trigger_kind: Mapped[str] = mapped_column(String(30), default="manual", server_default=text("'manual'"), nullable=False)
    state: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    output: Mapped[Any | None] = mapped_column(JSONType, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    retry_of_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True)  # set by retry_run
    # who started it, for runs people start from an app (they may read back only their own)
    started_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    compacted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # cluster 18

    graph: Mapped[GraphRecord] = relationship(back_populates="runs")


class RunEventRecord(Base):
    """Cluster 11 - append-only event log of a run (what the live view streams).

    ``id`` is the global stream cursor (SSE ``Last-Event-ID``). ``source`` is who
    produced the event ("" = the run itself, else a sub-agent's workflow id) and
    ``seq`` that producer's counter; (run, source, seq) is unique, so retried
    deliveries are dropped.
    """

    __tablename__ = "run_events"
    __table_args__ = (UniqueConstraint("run_id", "source", "seq", name="uq_run_event_source_seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id", ondelete="CASCADE"), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(250), default="", server_default=text("''"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    node_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    data: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    at: Mapped[str | None] = mapped_column(String(40), nullable=True)  # when it happened (workflow clock, ISO)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# --------------------------------------------------------------------------- #
# Cluster 8 - triggers
# --------------------------------------------------------------------------- #


class TriggerRecord(Base):
    __tablename__ = "triggers"
    __table_args__ = (UniqueConstraint("graph_id", "node_id", name="uq_trigger_node"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    graph_id: Mapped[int] = mapped_column(ForeignKey("graphs.id", ondelete="CASCADE"), index=True, nullable=False)
    node_id: Mapped[str] = mapped_column(String(100), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # webhook | schedule | chat
    token: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    config: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    schedule_id: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# --------------------------------------------------------------------------- #
# Cluster 9 - credentials
# --------------------------------------------------------------------------- #


class CredentialRecord(Base):
    __tablename__ = "credentials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int | None] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # api_key | bearer | basic | oauth2 | custom
    encrypted_data: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    # when the secret itself last changed (not a rename) - rotation reminders (platform gap 3)
    secret_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=True)


class OAuthStateRecord(Base):
    __tablename__ = "oauth_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    state: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    provider: Mapped[str] = mapped_column(String(50), nullable=False)
    credential_name: Mapped[str] = mapped_column(String(200), nullable=False)
    workspace_id: Mapped[int | None] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    encrypted_verifier: Mapped[str] = mapped_column(Text, nullable=False)
    # "OAuth2 API" (any service): its addresses and app keys, until the sign-in finishes
    encrypted_config: Mapped[str | None] = mapped_column(Text, nullable=True)
    redirect_uri: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


# --------------------------------------------------------------------------- #
# Chat memory (existing; cluster 12 will extend it)
# --------------------------------------------------------------------------- #


class AuditEventRecord(Base):
    """Cluster 17 - append-only, hash-chained audit log.

    Each row's ``hash`` = sha256(prev_hash + canonical JSON of the row), chained per
    ``chain`` (one chain per workspace, plus "global"). Editing or deleting any row
    breaks every hash after it, which ``verify_audit_chain`` detects.
    """

    __tablename__ = "audit_events"
    # one row per (chain, position): two concurrent writers can never both append position N
    __table_args__ = (UniqueConstraint("chain", "position", name="uq_audit_chain_position"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    chain: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)  # 1, 2, 3 ... within the chain
    workspace_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    actor_user_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    actor_type: Mapped[str] = mapped_column(String(20), nullable=False)  # user | api_key | anonymous | system
    actor_label: Mapped[str] = mapped_column(String(320), default="", nullable=False)  # email / key prefix
    action: Mapped[str] = mapped_column(String(60), index=True, nullable=False)  # e.g. graph.update
    resource_type: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    resource_id: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    outcome: Mapped[str] = mapped_column(String(20), default="success", nullable=False)  # success | denied | failure
    ip_address: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    user_agent: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    created_at: Mapped[str] = mapped_column(String(40), nullable=False)  # ISO-8601 UTC, part of the hash
    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)


class AuditChainHead(Base):
    """Last position + hash of each chain; updated with compare-and-swap so concurrent writers cannot fork it."""

    __tablename__ = "audit_chain_heads"

    chain: Mapped[str] = mapped_column(String(40), primary_key=True)
    last_position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    # Retention: rows up to pruned_position were deleted; pruned_hash is the hash of the last deleted
    # row, so verification can still start from a known anchor.
    pruned_position: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"), nullable=False)
    pruned_hash: Mapped[str] = mapped_column(String(64), default="0" * 64, server_default=text("'" + "0" * 64 + "'"),
                                             nullable=False)


class FileRecord(Base):
    """Cluster 19 - a stored file. Bytes live in the storage backend (local disk or S3); this is the metadata."""

    __tablename__ = "files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)  # uuid4: unguessable, safe in URLs
    workspace_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    graph_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    run_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)  # produced by a run
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime: Mapped[str] = mapped_column(String(120), nullable=False)
    size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    storage_key: Mapped[str] = mapped_column(String(300), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="ready", nullable=False)  # pending (presigned upload) | ready
    created_by: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class MemorySessionRecord(Base):
    """Cluster 12 - index of agent conversations (the memory key itself is an opaque hash)."""

    __tablename__ = "memory_sessions"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    graph_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    scope: Mapped[str] = mapped_column(String(250), default="", nullable=False)  # agent path, e.g. boss/researcher
    session_id: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    message_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class ChatMessageRecord(Base):
    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # user, assistant, system
    content: Mapped[str] = mapped_column(Text, nullable=False)
    graph_data: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, index=True)


# --------------------------------------------------------------------------- #
# SSO step 1 - company login connections, company email domains, linked identities
# --------------------------------------------------------------------------- #


class SsoConnectionRecord(Base):
    """How a workspace's people log in through their company (one connection per workspace).

    The client secret is encrypted with the credentials vault and never returned by the API.
    """

    __tablename__ = "sso_connections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), unique=True,
                                              index=True, nullable=False)
    protocol: Mapped[str] = mapped_column(String(10), nullable=False)          # oidc | saml
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)     # shown on the login button
    issuer: Mapped[str] = mapped_column(String(500), default="", nullable=False)  # OIDC issuer / SAML entity id
    client_id: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    encrypted_client_secret: Mapped[str | None] = mapped_column(Text, nullable=True)
    settings: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)  # endpoints, SAML cert, scopes...
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enforce_sso: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)  # no password login for the domains
    allow_jit: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)     # create users on first login
    default_role: Mapped[str] = mapped_column(String(20), default="viewer", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class SsoDomainRecord(Base):
    """An email domain a workspace claims (e.g. acme.com). Only *verified* domains send people to SSO.

    Proof of ownership: a DNS TXT record `_agentforge-challenge.<domain>` = `agentforge-verify=<token>`.
    Several workspaces may claim a domain, but only one can have it verified.
    """

    __tablename__ = "sso_domains"
    __table_args__ = (UniqueConstraint("workspace_id", "domain", name="uq_sso_domain_workspace"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(253), index=True, nullable=False)
    verification_token: Mapped[str] = mapped_column(String(64), nullable=False)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class UserIdentityRecord(Base):
    """Links an AgentForge user to their account at the company login (the IdP's stable subject id)."""

    __tablename__ = "user_identities"
    __table_args__ = (UniqueConstraint("connection_id", "subject", name="uq_identity_subject"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    connection_id: Mapped[int] = mapped_column(ForeignKey("sso_connections.id", ondelete="CASCADE"), index=True,
                                               nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class DataSourceRecord(Base):
    """A company's own database, connected READ-ONLY so agents can look things up (services/data_sources.py).

    The connection address (with its password) is encrypted with the vault key and never sent to the browser
    or the worker: queries run inside the API, which checks the workflow's workspace first.
    """

    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)  # postgres | mysql | sqlite (tests/dev only)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)  # what the data is - shown to agents
    encrypted_url: Mapped[str] = mapped_column(Text, nullable=False)
    # optional SEPARATE login that may change data - only the tables/columns the dictionary's "writable" lists, only
    # through the 'Update records' block, only after a person approved (services/data_writes.py)
    encrypted_write_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    # SSH bastion route (platform gap 1): encrypted {host, port, user, host_key_fingerprint, private_key}
    encrypted_ssh: Mapped[str | None] = mapped_column(Text, nullable=True)
    # when a login secret (read/write password, SSH key) last changed - rotation reminders (platform gap 3)
    secrets_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=True)
    max_rows: Mapped[int] = mapped_column(Integer, default=200, nullable=False)  # per query
    # cached table/column list (refreshed by "Test connection")
    schema_cache: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    # data dictionary: where each standard business concept lives in THIS company's tables, its policies and the
    # "today" date for reports (see agentforge_core/business_concepts.py and validate_dictionary)
    dictionary: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    last_tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # connected = the company's own database; provisioned = a store Hephaestus created (services/data_stores.py):
    # a schema in Hephaestus's own Postgres (store_ref = schema name) or a DuckDB file (store_ref = storage key)
    mode: Mapped[str] = mapped_column(String(20), default="connected", server_default="connected", nullable=False)
    store_ref: Mapped[str | None] = mapped_column(String(300), nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)  # purged later
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class TaskRecord(Base):
    """A follow-up for a person or role: "Accounts: chase invoice 1042", "Site lead: fix failed inspection 88".

    Created by workflows (the 'Create task' block or an agent's tool) or people; worked on in the Tasks inbox.
    The assignee is a name or role as text - staff who don't log in to AgentForge can still own tasks.
    dedupe_key ("invoice:1042") stops a daily workflow from adding the same open task again.
    """

    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    details: Mapped[str] = mapped_column(Text, default="", nullable=False)
    priority: Mapped[str] = mapped_column(String(10), default="normal", nullable=False)  # urgent | high | normal | low
    status: Mapped[str] = mapped_column(String(15), default="open", nullable=False)  # open | in_progress | done | cancelled
    assignee: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(200), index=True, nullable=True)
    data: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)  # record ids etc. for the person
    source: Mapped[str] = mapped_column(String(200), default="", nullable=False)  # which workflow / person made it
    graph_id: Mapped[int | None] = mapped_column(ForeignKey("graphs.id", ondelete="SET NULL"), nullable=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="SET NULL"), nullable=True)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)  # what was done
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class RecordChangeRecord(Base):
    """Change history of 'Update records': one row per inserted/updated company record (before -> after).

    Also the retry guard: idempotency_key = run + block + record, so a retried step never writes twice.
    status: pending (being written) | applied | failed. Masked columns are stored masked.
    """

    __tablename__ = "record_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    data_source_id: Mapped[int | None] = mapped_column(ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id", ondelete="SET NULL"), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(300), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False)
    table_name: Mapped[str] = mapped_column(String(200), nullable=False)
    operation: Mapped[str] = mapped_column(String(10), nullable=False)  # insert | update
    record_key: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    before: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    after: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ContactPreferenceRecord(Base):
    """Consent / opt-out list for messaging people (services/consent.py). Never the raw email or phone: a keyed hash
    to match on (contact_hash) and a masked hint for people (contact_hint, e.g. ••••0199)."""

    __tablename__ = "contact_preferences"
    __table_args__ = (UniqueConstraint("workspace_id", "contact_hash", "channel", "purpose", name="uq_contact_pref"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    contact_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    contact_hint: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)   # any | email | sms | whatsapp | call | letter
    purpose: Mapped[str] = mapped_column(String(20), nullable=False)   # any | service | marketing
    status: Mapped[str] = mapped_column(String(15), nullable=False)    # opted_out | consented
    source: Mapped[str] = mapped_column(String(200), default="", nullable=False)  # "reply STOP", "added by hand" ...
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class PlatformSettingRecord(Base):
    """Deployment-wide settings the platform super admin controls (services/editions.py), e.g. which licensed
    product modules are switched off. Not per workspace: one row per key."""

    __tablename__ = "platform_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Any] = mapped_column(JSONType, nullable=False)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


# --------------------------------------------------------------------------- #
# App builder (PRD A-01, A-07): apps made of pages and blocks, with versions
# --------------------------------------------------------------------------- #


class OntologyRecord(Base):
    """A workspace's business model (agentforge_core/ontology.py): edited as a draft, used as published."""

    __tablename__ = "ontologies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), unique=True,
                                              nullable=False)
    draft: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    published_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class OntologyVersionRecord(Base):
    __tablename__ = "ontology_versions"
    __table_args__ = (UniqueConstraint("ontology_id", "version", name="uq_ontology_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ontology_id: Mapped[int] = mapped_column(ForeignKey("ontologies.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    note: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class GraphSyncRecord(Base):
    """The state of a workspace's copy in HelixDB (services/graph_sync.py)."""

    __tablename__ = "graph_syncs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), unique=True,
                                              nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="idle", nullable=False)  # idle|running|done|failed|unavailable
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    counts: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)       # type -> records
    capped: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)       # types cut at the cap
    failed: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)       # type -> message
    mask_prints: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)  # type -> masks built with
    links: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)        # links with edges
    error: Mapped[str | None] = mapped_column(Text, nullable=True)


class ActionRequestRecord(Base):
    """An ontology action waiting for an approver (services/actions.py): what was asked and its preview."""

    __tablename__ = "action_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    app_id: Mapped[int | None] = mapped_column(ForeignKey("apps.id", ondelete="SET NULL"), nullable=True)
    object_type: Mapped[str] = mapped_column(String(63), nullable=False)
    action: Mapped[str] = mapped_column(String(63), nullable=False)
    label: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    record_key: Mapped[str | None] = mapped_column(String(300), nullable=True)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    preview: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="pending", nullable=False)  # pending|applied|rejected|failed
    requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    task_id: Mapped[int | None] = mapped_column(ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AppRecord(Base):
    __tablename__ = "apps"
    __table_args__ = (UniqueConstraint("workspace_id", "slug", name="uq_app_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(60), nullable=False)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    visibility: Mapped[str] = mapped_column(String(20), default="workspace", server_default="workspace", nullable=False)
    draft: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    theme: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    published_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class AppVersionRecord(Base):
    __tablename__ = "app_versions"
    __table_args__ = (UniqueConstraint("app_id", "version", name="uq_app_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[int] = mapped_column(ForeignKey("apps.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    definition: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    theme: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AppShareRecord(Base):
    __tablename__ = "app_shares"
    __table_args__ = (UniqueConstraint("app_id", "user_id", name="uq_app_share"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    app_id: Mapped[int] = mapped_column(ForeignKey("apps.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    access: Mapped[str] = mapped_column(String(10), nullable=False)  # view | edit
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


# --------------------------------------------------------------------------- #
# Knowledge (PRD B-11): curated pages (OKF) and documents (RAG), searched with citations
# --------------------------------------------------------------------------- #


class McpOAuthClientRecord(Base):
    """An app that registered itself to sign in to Hephaestus's MCP endpoint (Claude Desktop, claude.ai, Claude Code
    ...; OAuth dynamic client registration). Public clients: no secret - PKCE protects every sign-in."""

    __tablename__ = "mcp_oauth_clients"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    client_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    client_name: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    redirect_uris: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class McpOAuthTokenRecord(Base):
    """A sign-in code, access token or refresh token for the MCP endpoint - only its SHA-256 is stored. Each one is
    for one person AND one workspace, and acts with that person's role there."""

    __tablename__ = "mcp_oauth_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(10), nullable=False)          # code | access | refresh
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    client_id: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    redirect_uri: Mapped[str | None] = mapped_column(String(500), nullable=True)    # code only
    code_challenge: Mapped[str | None] = mapped_column(String(128), nullable=True)  # code only (PKCE S256)
    scope: Mapped[str] = mapped_column(String(100), default="mcp:run mcp:read", server_default="mcp:run mcp:read",
                                       nullable=False)   # what the person allowed: mcp:run and / or mcp:read
    resource: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SkillRecord(Base):
    """A SKILL.md of the workspace: instructions an AI Agent follows (agentforge_core/skills.py). Runs keep their own
    copy, so a skill can be edited or deleted without changing runs that already started."""

    __tablename__ = "skills"
    __table_args__ = (UniqueConstraint("workspace_id", "name", name="uq_skill_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class KnowledgeBaseRecord(Base):
    __tablename__ = "knowledge_bases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sensitive: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class KnowledgePageRecord(Base):
    """A curated page. Agents read only the approved copy (approved_*); edits stay drafts until reviewed."""

    __tablename__ = "knowledge_pages"
    __table_args__ = (UniqueConstraint("kb_id", "slug", name="uq_knowledge_page_slug"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kb_id: Mapped[int] = mapped_column(ForeignKey("knowledge_bases.id", ondelete="CASCADE"), index=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(120), nullable=False)
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)  # draft | approved
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approved_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    approved_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    approved_body: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_meta: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class KnowledgePageVersionRecord(Base):
    __tablename__ = "knowledge_page_versions"
    __table_args__ = (UniqueConstraint("page_id", "version", name="uq_knowledge_page_version"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    page_id: Mapped[int] = mapped_column(ForeignKey("knowledge_pages.id", ondelete="CASCADE"), index=True, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[str] = mapped_column(String(60), nullable=False)
    body: Mapped[str] = mapped_column(Text, default="", nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(JSONType, nullable=True)  # set when approved
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class KnowledgeDocumentRecord(Base):
    __tablename__ = "knowledge_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kb_id: Mapped[int] = mapped_column(ForeignKey("knowledge_bases.id", ondelete="CASCADE"), index=True, nullable=False)
    file_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False)  # queued | ready | failed
    pages: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chunks: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    warnings: Mapped[list[Any]] = mapped_column(JSONType, default=list, nullable=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # agents read a document only once a reviewer approves it (documents are not edited, so no versions)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class KnowledgeChunkRecord(Base):
    __tablename__ = "knowledge_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kb_id: Mapped[int] = mapped_column(ForeignKey("knowledge_bases.id", ondelete="CASCADE"), index=True, nullable=False)
    document_id: Mapped[int] = mapped_column(ForeignKey("knowledge_documents.id", ondelete="CASCADE"), index=True,
                                             nullable=False)
    page_no: Mapped[int] = mapped_column(Integer, nullable=False)
    ordinal: Mapped[int] = mapped_column(Integer, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(JSONType, nullable=False)


class TestSuiteRecord(Base):
    """Auto test questions (step 4) generated from the workspace's published Ontology and data."""
    __tablename__ = "test_suites"
    __test__ = False  # not a pytest test class

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), index=True, nullable=False)
    ontology_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    budget: Mapped[int] = mapped_column(Integer, nullable=False)
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class TestRunRecord(Base):
    """One run of a suite against one agent: {question_id: {"run_id", "status", "reason"}} graded by code."""
    __tablename__ = "test_runs"
    __test__ = False

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    suite_id: Mapped[int] = mapped_column(ForeignKey("test_suites.id", ondelete="CASCADE"), index=True, nullable=False)
    graph_id: Mapped[int] = mapped_column(ForeignKey("graphs.id", ondelete="CASCADE"), nullable=False)
    results: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AiUsageRecord(Base):
    """AI calls outside workflow runs - the editor assistant, AI proposals (platform gaps 4 + 5). Token counts only,
    never prompts or answers; they count toward the workspace's token limits like workflow runs."""
    __tablename__ = "ai_usage"
    # "tokens used by this workspace since <time>" - one index on both columns
    __table_args__ = (Index("ix_ai_usage_workspace_created", "workspace_id", "created_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    source: Mapped[str] = mapped_column(String(40), nullable=False)   # assistant | ontology_proposal
    model: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
