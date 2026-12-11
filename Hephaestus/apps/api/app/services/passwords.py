"""Password rules (PRD I-20), following NIST SP 800-63B-4 section 3.1.1.2.

* length is what matters: PASSWORD_MIN_LENGTH (default 15 while accounts have no MFA), up to 256 characters;
* every character is allowed, spaces and Unicode included, and nothing is truncated;
* no composition rules ("one capital, one digit ...") and no forced expiry;
* a blocklist: very common or breached passwords, and context words (the product, the person's own email).

The blocklist below is a short built-in list; a deployment can add its own file with PASSWORD_BLOCKLIST_FILE
(one password per line), for example a large breached-password list.
"""
from __future__ import annotations

import functools
import unicodedata
from pathlib import Path

from ..config import get_settings
from .common import ServiceError

MAX_LENGTH = 256

# Very common passwords (from public "most common password" lists) and words tied to this product.
_BUILT_IN = """
123456 123456789 12345678 1234567890 12345 1234567 111111 000000 123123 654321 666666 121212 112233
password password1 password123 passw0rd p@ssw0rd p@ssword qwerty qwerty123 qwertyuiop asdfghjkl zxcvbnm
abc123 abcd1234 1q2w3e4r 1qaz2wsx iloveyou welcome welcome1 welcome123 admin admin123 administrator
letmein monkey dragon sunshine princess football baseball superman batman trustno1 master secret
changeme changeme123 default guest test test123 testing login login123 hello123 india123 india@123
agentforge agentforge123 hephaestus hephaestus123 aavya aavya123 aavya@123
passwordpassword 123456789012345 qwertyqwertyqwerty 111111111111111 aaaaaaaaaaaaaaa
""".split()


@functools.lru_cache(maxsize=1)
def _blocklist() -> frozenset[str]:
    words = set(_BUILT_IN)
    path = get_settings().password_blocklist_file
    if path and Path(path).is_file():
        words.update(line.strip().lower() for line in Path(path).read_text(encoding="utf-8", errors="ignore").splitlines()
                     if line.strip())
    return frozenset(words)


def normalise(password: str) -> str:
    """NFKC, as NIST asks, so the same password typed on two keyboards matches."""
    return unicodedata.normalize("NFKC", password)


def check_password(password: str, email: str = "") -> str:
    """Return the normalised password, or raise a ServiceError (422) that says plainly what to change."""
    password = normalise(password)
    minimum = get_settings().password_min_length
    if len(password) < minimum:
        raise ServiceError(f"Use at least {minimum} characters. A few unrelated words with spaces work well.", 422)
    if len(password) > MAX_LENGTH:
        raise ServiceError(f"Use at most {MAX_LENGTH} characters.", 422)
    lowered = password.strip().lower()
    email = (email or "").strip().lower()
    local_part = email.split("@")[0]
    context = {email, local_part, local_part.replace(".", ""), local_part.replace(".", " ")}
    if lowered in _blocklist() or (lowered in context and lowered):
        raise ServiceError("That password is too common or too easy to guess. Choose another one.", 422)
    return password
