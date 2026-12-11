"""Private AI models (platform gap 2): a model server inside the company's own network (Ollama, vLLM, TGI ...).

AI keys normally may only reach public HTTPS servers - so a block cannot be pointed at Hephaestus's own network.
An admin may list approved private model servers in PRIVATE_MODEL_URLS (comma-separated base URLs, e.g.
"http://ollama:11434/v1,https://vllm.clinic.internal/v1"). Only those exact addresses (and paths under them) may be
private or plain http, and a key for one of them counts as covered for sensitive data: the data never leaves the
company's servers. Users can't add to the list; it is server configuration.
"""

from __future__ import annotations

from urllib.parse import urlsplit


def _parts(url: str) -> tuple[str, str, int, str] | None:
    try:
        parsed = urlsplit(str(url or "").strip())
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        return None
    return parsed.scheme, parsed.hostname.lower(), port, parsed.path.rstrip("/")


def approved_private_models(configured: str | None) -> list[tuple[str, str, int, str]]:
    return [p for p in (_parts(u) for u in str(configured or "").split(",") if u.strip()) if p]


def is_private_model(url: str, configured: str | None) -> bool:
    """True when `url` is one of the admin-approved private model servers (same scheme, host and port; the path is
    the approved path or below it)."""
    target = _parts(url)
    if not target:
        return False
    for scheme, host, port, path in approved_private_models(configured):
        if target[:3] == (scheme, host, port) and (target[3] == path or target[3].startswith(path + "/")):
            return True
    return False
