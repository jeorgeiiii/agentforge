"""Contact consent & opt-out - for any business that messages people (customers, leads, patients, students ...).

Two modes, because the law differs by message type (TCPA / CAN-SPAM in the US, GDPR in the EU, TRAI DND in India):
  opt_out_only     service / care messages (reminders, order updates): allowed unless the person opted out
  require_consent  marketing: allowed only with a recorded "consented" for that channel and purpose
The latest entry for a contact + channel + purpose wins; an entry for channel "any" / purpose "any" covers all.

Contacts are matched on a normalised key (email lower-case; phone = digits, last 10 when longer, so +91 98xxx and
098xxx match). Pure helpers - the API keeps the list (hashed, never the raw contact).
"""

from __future__ import annotations

import re
from typing import Any

CHANNELS = ("any", "email", "sms", "whatsapp", "call", "letter")
PURPOSES = ("any", "service", "marketing")
STATUSES = ("opted_out", "consented")
MODES = ("opt_out_only", "require_consent")
OPT_OUT_WORDS = {"stop", "stopall", "unsubscribe", "cancel", "end", "quit", "opt out", "optout", "remove me",
                 "do not contact", "dont contact", "don't contact", "no more messages"}
OPT_IN_WORDS = {"start", "unstop", "yes", "subscribe", "opt in", "optin"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalise_contact(value: Any) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    if "@" in text:
        return text.lower() if _EMAIL.match(text) else None
    digits = re.sub(r"\D", "", text)
    if len(digits) < 6:
        return None
    return digits[-10:] if len(digits) > 10 else digits


def contact_hint(key: str) -> str:
    """What people see in the list: a@x.com -> a***@x.com, 3125550199 -> ••••0199."""
    if "@" in key:
        name, domain = key.split("@", 1)
        return f"{name[:1]}***@{domain}"
    return "••••" + key[-4:]


def detect_reply(text: Any) -> str | None:
    """A reply that is (only) an opt-out or opt-in keyword -> "opted_out" / "consented", else None.
    Only short replies count: "please stop calling me about X" is a complaint for a person, not a keyword."""
    words = re.sub(r"[^\w\s']", " ", str(text or "").lower()).split()
    if not words or len(words) > 4:
        return None
    phrase = " ".join(words)
    if phrase in OPT_OUT_WORDS or (words[0] in {"stop", "unsubscribe"} and len(words) <= 2):
        return "opted_out"
    if phrase in OPT_IN_WORDS:
        return "consented"
    return None


def check_choice(channel: Any, purpose: Any, mode: Any = None) -> tuple[str, str, str]:
    channel, purpose = str(channel or "any").lower(), str(purpose or "service").lower()
    mode = str(mode or "opt_out_only").lower()
    if channel not in CHANNELS:
        raise ValueError(f"channel must be one of {', '.join(CHANNELS)}.")
    if purpose not in PURPOSES:
        raise ValueError(f"purpose must be one of {', '.join(PURPOSES)}.")
    if mode not in MODES:
        raise ValueError(f"mode must be one of {', '.join(MODES)}.")
    return channel, purpose, mode


def decide(entries: list[dict[str, Any]], channel: str, purpose: str, mode: str) -> tuple[bool, str]:
    """entries: this contact's list rows {channel, purpose, status, source, updated_at (ISO)}."""
    relevant = [e for e in entries if e["channel"] in (channel, "any") and e["purpose"] in (purpose, "any")]
    latest = max(relevant, key=lambda e: str(e.get("updated_at") or "")) if relevant else None
    if latest and latest["status"] == "opted_out":
        return False, f"opted out ({latest.get('source') or 'recorded'}, {str(latest.get('updated_at'))[:10]})"
    if mode == "require_consent" and not (latest and latest["status"] == "consented"):
        return False, f"no {purpose} consent on record for {channel}"
    return True, "consented" if latest else "no opt-out on record"
