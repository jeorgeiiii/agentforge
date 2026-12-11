"""Reach a company database that is not on the internet, through an SSH bastion (platform gap 1).

Enterprise practice (Fivetran / Airbyte style):
  * Hephaestus generates an ed25519 key pair per database. The PRIVATE key is stored encrypted (vault) and never
    shown; the PUBLIC key is given to the company's IT to put in the bastion's ~/.ssh/authorized_keys.
  * The bastion's host key fingerprint (SHA256:...) is PINNED when the database is saved: a different server answering
    on that address is refused (no trust-on-first-use).
  * The database address is the one INSIDE the company network (db.internal:5432, 10.0.3.7 ...).
Each connection opens the tunnel, forwards one local port to the database through it, and closes it again - nothing
stays open between queries (company databases are read rarely).
"""

from __future__ import annotations

import base64
import hashlib
import io
import ipaddress
import json
import re
import select
import socket
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator

from sqlalchemy.engine import URL

from ..config import get_settings
from .common import ServiceError
from .credentials import decrypt_value, encrypt_value

KEY_TOKEN_TTL_SECONDS = 3600
CONNECT_TIMEOUT = 10
FINGERPRINT = re.compile(r"^SHA256:[A-Za-z0-9+/]{43}$")
HOST = re.compile(r"^[A-Za-z0-9.-]{1,253}$")
USER = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


# ------------------------------------------------------------------ keys

def generate_key_token() -> dict[str, str]:
    """A new key pair: the public key to show, and an opaque encrypted token holding the private key (the browser
    sends the token back when the database is saved; it cannot read it). Valid for an hour."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    key = Ed25519PrivateKey.generate()
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                                serialization.NoEncryption()).decode()
    token = encrypt_value(json.dumps({"private_key": private, "created": int(time.time())}))
    return {"key_token": token, "public_key": public_key(private)}


def public_key(private_pem: str) -> str:
    from cryptography.hazmat.primitives import serialization

    key = serialization.load_ssh_private_key(private_pem.encode(), password=None)
    return key.public_key().public_bytes(serialization.Encoding.OpenSSH,
                                         serialization.PublicFormat.OpenSSH).decode() + " hephaestus"


def private_key_from_token(token: str) -> str:
    try:
        data = json.loads(decrypt_value(token))
    except (ServiceError, ValueError, TypeError) as error:   # a token the vault cannot open
        raise ServiceError("The SSH key is not valid - generate a new one.", 422) from error
    if int(time.time()) - int(data.get("created") or 0) > KEY_TOKEN_TTL_SECONDS:
        raise ServiceError("The SSH key was generated more than an hour ago - generate a new one.", 422)
    return str(data["private_key"])


def fingerprint(key_blob: bytes) -> str:
    """OpenSSH-style fingerprint of a host key: SHA256:<base64 without padding>."""
    return "SHA256:" + base64.b64encode(hashlib.sha256(key_blob).digest()).decode().rstrip("=")


# ------------------------------------------------------------------ settings

def clean_ssh(raw: Any, *, private_key: str) -> dict[str, Any]:
    """Checks the bastion settings a person entered; returns what is stored (encrypted)."""
    if not isinstance(raw, dict):
        raise ServiceError("SSH settings must be a set of fields: host, port, user, host_key_fingerprint.", 422)
    host = str(raw.get("host") or "").strip()
    user = str(raw.get("user") or "").strip()
    pin = str(raw.get("host_key_fingerprint") or "").strip()
    try:
        port = 22 if raw.get("port") in (None, "") else int(raw["port"])   # (0 is a wrong port, not "the default")
    except (TypeError, ValueError):
        port = 0
    if not HOST.match(host):
        raise ServiceError("Give the bastion's host name or IP address.", 422)
    if not 1 <= port <= 65535:
        raise ServiceError("The SSH port must be between 1 and 65535 (usually 22).", 422)
    if not USER.match(user):
        raise ServiceError("Give the SSH user on the bastion (letters, digits, . _ -).", 422)
    if not FINGERPRINT.match(pin):
        raise ServiceError("Give the bastion's host key fingerprint, e.g. SHA256:abc... (ask IT, or run "
                           "ssh-keyscan -t ed25519 <host> | ssh-keygen -lf -).", 422)
    _check_bastion_address(host, port)
    return {"host": host, "port": port, "user": user, "host_key_fingerprint": pin, "private_key": private_key}


def public_view(ssh: dict[str, Any] | None) -> dict[str, Any] | None:
    """What people may see: never the private key."""
    if not ssh:
        return None
    return {"host": ssh["host"], "port": ssh["port"], "user": ssh["user"],
            "host_key_fingerprint": ssh["host_key_fingerprint"], "public_key": public_key(ssh["private_key"])}


def load(encrypted: str | None) -> dict[str, Any] | None:
    if not encrypted:
        return None
    try:
        return json.loads(decrypt_value(encrypted))
    except (ServiceError, ValueError, TypeError) as error:
        raise ServiceError("The SSH settings of this database could not be read.", 422) from error


def store(ssh: dict[str, Any] | None) -> str | None:
    return encrypt_value(json.dumps(ssh)) if ssh else None


def _check_bastion_address(host: str, port: int) -> None:
    """The bastion is what Hephaestus connects to, so it must be a public address in production (private addresses
    would reach Hephaestus's own network) - unless the operator allows private databases."""
    settings = get_settings()
    if settings.data_sources_allow_private or settings.app_env != "production":
        return
    try:
        addresses = {info[4][0] for info in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except socket.gaierror as error:
        raise ServiceError(f"The bastion '{host}' could not be found.", 422) from error
    if any(not ipaddress.ip_address(a.split("%", 1)[0]).is_global for a in addresses):
        raise ServiceError("The bastion must be on a public address.", 422)


# ------------------------------------------------------------------ the tunnel

def _transport(ssh: dict[str, Any]):
    import paramiko

    _check_bastion_address(ssh["host"], ssh["port"])
    try:
        sock = socket.create_connection((ssh["host"], ssh["port"]), timeout=CONNECT_TIMEOUT)
    except OSError as error:
        raise ServiceError(f"Could not reach the SSH bastion {ssh['host']}:{ssh['port']} ({error.strerror or error}).", 422) from error
    transport = paramiko.Transport(sock)
    transport.banner_timeout = transport.auth_timeout = CONNECT_TIMEOUT
    try:
        transport.start_client(timeout=CONNECT_TIMEOUT)
        seen = fingerprint(transport.get_remote_server_key().asbytes())
        if seen != ssh["host_key_fingerprint"]:
            raise ServiceError(f"The SSH bastion's host key does not match the saved fingerprint (it presented "
                               f"{seen}). Refusing to connect: check with IT whether the bastion changed.", 422)
        key = paramiko.Ed25519Key.from_private_key(io.StringIO(ssh["private_key"]))
        transport.auth_publickey(ssh["user"], key)
    except ServiceError:
        transport.close()
        raise
    except paramiko.AuthenticationException as error:
        transport.close()
        raise ServiceError("The SSH bastion refused Hephaestus's key: ask IT to add the public key to "
                           f"~{ssh['user']}/.ssh/authorized_keys.", 422) from error
    except (paramiko.SSHException, OSError, EOFError) as error:
        transport.close()
        raise ServiceError(f"SSH connection to the bastion failed: {str(error)[:200]}", 422) from error
    return transport


def _pipe(client: socket.socket, channel) -> None:
    try:
        while True:
            ready, _, _ = select.select([client, channel], [], [], 60)
            if not ready:
                break
            if client in ready:
                data = client.recv(65536)
                if not data:
                    break
                channel.sendall(data)
            if channel in ready:
                data = channel.recv(65536)
                if not data:
                    break
                client.sendall(data)
    except OSError:
        pass
    finally:
        channel.close()
        client.close()


@contextmanager
def open_route(url: URL, ssh: dict[str, Any] | None) -> Iterator[URL]:
    """Direct: the address as it is. SSH: a local port forwarded through the bastion to the database's address inside
    the company network; the URL returned points at that local port. Closed when the block ends."""
    if not ssh:
        yield url
        return
    target = (url.host or "", int(url.port or (3306 if url.drivername.startswith("mysql") else 5432)))
    transport = _transport(ssh)
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(8)
    listener.settimeout(1)
    stop = threading.Event()

    def serve() -> None:
        while not stop.is_set():
            try:
                client, peer = listener.accept()
            except (socket.timeout, OSError):
                continue
            try:
                channel = transport.open_channel("direct-tcpip", target, peer, timeout=CONNECT_TIMEOUT)
            except Exception:  # noqa: BLE001 - the database refused; the driver reports the closed socket
                client.close()
                continue
            threading.Thread(target=_pipe, args=(client, channel), daemon=True).start()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield url.set(host="127.0.0.1", port=listener.getsockname()[1])
    finally:
        stop.set()
        listener.close()
        thread.join(timeout=2)
        transport.close()
