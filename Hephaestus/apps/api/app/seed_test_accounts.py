"""Staging test accounts (PRD Q-01): the 13 accounts of "Test environment and test users".

    SEED_PASSWORD='a long shared test passphrase' python -m app.seed_test_accounts

* Refuses to run when APP_ENV=production (PRD Q-02: test accounts never exist in a customer deployment).
* Every account is a plus address of SEED_EMAIL (default vaibhav.pathak@aavya.com), so one inbox receives all mail.
* SEED_PASSWORD is required and must pass the normal password rules; nothing is hard-coded.
* Safe to run again: existing accounts and workspaces are kept.

Today the API has three workspace roles (owner, editor, viewer). The PRD roles that do not exist yet (org admin,
operator, approver, auditor, executive viewer) are seeded with the nearest current role and named after the
intended one, so the same accounts carry over when I-03 (custom roles) ships. Make #1 the super admin with
AGENTFORGE_SUPERADMIN_EMAILS.
"""
from __future__ import annotations

import os
import sys

from sqlalchemy import select

from .config import get_settings
from .db import SessionLocal, initialize_database
from .models import MembershipRecord, UserRecord, WorkspaceRecord
from .services import auth
from .services.authz import create_workspace

WORKSPACE_A = "Workspace A – Clinic (test)"
WORKSPACE_B = "Workspace B – Isolation (test)"

# (tag, display name, workspace, role today, what it tests)
ACCOUNTS = [
    ("", "Aavya super admin", "A", "owner", "licence, product switches, executive dashboard"),
    ("custadmin", "Customer super admin (test)", "A", "owner", "two super admins; approving Aavya support access"),
    ("orgadmin", "Org admin (test)", "A", "owner", "invitations, roles, deactivation, admin reset"),
    ("owner-a", "Owner A (test)", "A", "owner", "owner of Workspace A"),
    ("builder1", "Builder 1 (test)", "A", "editor", "owns, shares, publishes, deletes an agent"),
    ("builder2", "Builder 2 (test)", "A", "editor", "receives View then Edit shares"),
    ("operator", "Operator (test)", "A", "viewer", "uses published agents; Edit share capped to View"),
    ("physician", "Physician approver (test)", "A", "editor", "approvals; cannot approve own request"),
    ("auditor", "Auditor (test)", "A", "viewer", "audit log, access-review export"),
    ("viewer", "Viewer (test)", "A", "viewer", "read-only where shared"),
    ("exec", "Executive viewer (test)", "A", "viewer", "dashboard only"),
    ("owner-b", "Owner B (test)", "B", "owner", "isolation: sees nothing from Workspace A"),
    ("leaver", "Leaver (test)", "A", "editor", "deactivated during the test; items move to a new owner"),
]


def plus_address(base: str, tag: str) -> str:
    local, domain = base.strip().lower().split("@", 1)
    return f"{local}+{tag}@{domain}" if tag else f"{local}@{domain}"


def seed(base_email: str, password: str) -> list[tuple[str, str, str, str]]:
    """Create (or keep) the accounts and workspaces. Returns (email, workspace, role, purpose) rows."""
    if get_settings().app_env == "production":
        raise SystemExit("Refusing to seed test accounts: APP_ENV=production (PRD Q-02).")
    rows = []
    with SessionLocal() as db:
        users: dict[str, UserRecord] = {}
        for tag, name, _, _, _ in ACCOUNTS:
            email = plus_address(base_email, tag)
            user = auth.find_user_by_email(db, email)
            if user is None:
                user = auth.create_user(db, email, password, name, verified=True, personal_workspace=False)
            users[tag] = user

        def workspace(name: str, owner: UserRecord) -> WorkspaceRecord:
            existing = db.scalar(select(WorkspaceRecord).where(WorkspaceRecord.name == name,
                                                               WorkspaceRecord.deleted_at.is_(None)))
            return existing or create_workspace(db, owner=owner, name=name)

        spaces = {"A": workspace(WORKSPACE_A, users["owner-a"]), "B": workspace(WORKSPACE_B, users["owner-b"])}
        for tag, _, key, role, purpose in ACCOUNTS:
            space, user = spaces[key], users[tag]
            membership = db.scalar(select(MembershipRecord).where(MembershipRecord.workspace_id == space.id,
                                                                  MembershipRecord.user_id == user.id))
            if membership is None:
                db.add(MembershipRecord(workspace_id=space.id, user_id=user.id, role=role))
            rows.append((user.email, space.name, role, purpose))
        db.commit()
    return rows


def main() -> None:
    base = os.getenv("SEED_EMAIL", "vaibhav.pathak@aavya.com")
    password = os.getenv("SEED_PASSWORD", "")
    if not password:
        raise SystemExit("Set SEED_PASSWORD to the shared test passphrase (it must pass the password rules).")
    initialize_database()
    for email, space, role, purpose in seed(base, password):
        print(f"{email:<45} {space:<32} {role:<7} {purpose}")
    print(f"\nSuper admin: set AGENTFORGE_SUPERADMIN_EMAILS={plus_address(base, '')}", file=sys.stderr)


if __name__ == "__main__":
    main()
