"""Platform gap 1: reaching a database through the company's SSH bastion.

The test runs a real SSH server (paramiko in server mode) on 127.0.0.1 and a stand-in "database" (a TCP service
that answers each line with 'db:' + the line) that is only reachable THROUGH the bastion's forwarding. It checks the
tunnel works, the bastion's host key is pinned, an unknown client key is refused, and the private key never leaves
the server side.
"""
import io
import json
import socket
import threading

import paramiko
import pytest

from app.services.common import ServiceError
from app.services.tunnels import (clean_ssh, fingerprint, generate_key_token, open_route, private_key_from_token,
                                  public_view)

from .test_api import _headers, _signup


class _Bastion(paramiko.ServerInterface):
    def __init__(self, allowed_public_key: str):
        self.allowed = allowed_public_key.split()[1]

    def check_auth_publickey(self, username, key):
        return paramiko.AUTH_SUCCESSFUL if username == "hephaestus" and key.get_base64() == self.allowed \
            else paramiko.AUTH_FAILED

    def get_allowed_auths(self, username):
        return "publickey"

    def check_channel_direct_tcpip_request(self, chanid, origin, destination):
        self.destination = destination
        return paramiko.OPEN_SUCCEEDED


@pytest.fixture
def bastion():
    """Starts: a 'database' on a port only the bastion uses, and an SSH bastion. Yields helpers."""
    database = socket.socket()
    database.bind(("127.0.0.1", 0))
    database.listen(4)

    def serve_db():
        while True:
            try:
                conn, _ = database.accept()
            except OSError:
                return
            data = conn.recv(1024)
            conn.sendall(b"db:" + data)
            conn.close()

    threading.Thread(target=serve_db, daemon=True).start()
    host_key = paramiko.Ed25519Key.from_private_key(io.StringIO(_ed25519_pem()))
    server = socket.socket()
    server.bind(("127.0.0.1", 0))
    server.listen(4)
    state = {"allowed": ""}

    def serve_ssh():
        while True:
            try:
                client, _ = server.accept()
            except OSError:
                return
            transport = paramiko.Transport(client)
            transport.add_server_key(host_key)
            interface = _Bastion(state["allowed"] or "ssh-ed25519 none")
            try:
                transport.start_server(server=interface)
            except paramiko.SSHException:
                continue

            def forward(t=transport, iface=interface):
                channel = t.accept(10)
                if channel is None:
                    return
                with socket.create_connection(iface.destination) as upstream:
                    upstream.sendall(channel.recv(1024))
                    channel.sendall(upstream.recv(1024))
                channel.close()

            threading.Thread(target=forward, daemon=True).start()

    threading.Thread(target=serve_ssh, daemon=True).start()
    yield {"port": server.getsockname()[1], "db_port": database.getsockname()[1],
           "fingerprint": fingerprint(host_key.asbytes()), "state": state}
    server.close()
    database.close()


def _ed25519_pem() -> str:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    return Ed25519PrivateKey.generate().private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                                                      serialization.NoEncryption()).decode()


def _route(bastion, private_key, pin=None):
    return {"host": "127.0.0.1", "port": bastion["port"], "user": "hephaestus", "private_key": private_key,
            "host_key_fingerprint": pin or bastion["fingerprint"]}


def _ask(url):
    with socket.create_connection((url.host, url.port), timeout=5) as conn:
        conn.sendall(b"select 1")
        return conn.recv(1024)


def test_the_tunnel_reaches_a_database_only_the_bastion_can_see(bastion):
    from sqlalchemy.engine import make_url

    token = generate_key_token()
    private = private_key_from_token(token["key_token"])
    bastion["state"]["allowed"] = token["public_key"]                   # IT added Hephaestus's public key
    target = make_url(f"postgresql+psycopg://u:p@127.0.0.1:{bastion['db_port']}/clinic")
    with open_route(target, _route(bastion, private)) as routed:
        assert routed.port != bastion["db_port"] and routed.host == "127.0.0.1"
        assert _ask(routed) == b"db:select 1"


def test_a_different_bastion_host_key_is_refused(bastion):
    from sqlalchemy.engine import make_url

    token = generate_key_token()
    bastion["state"]["allowed"] = token["public_key"]
    wrong_pin = "SHA256:" + "A" * 43
    with pytest.raises(ServiceError, match="host key does not match"):
        with open_route(make_url("postgresql+psycopg://u:p@db:5432/x"),
                        _route(bastion, private_key_from_token(token["key_token"]), wrong_pin)):
            pass


def test_a_key_the_bastion_does_not_know_is_refused(bastion):
    from sqlalchemy.engine import make_url

    bastion["state"]["allowed"] = generate_key_token()["public_key"]     # IT added a DIFFERENT key
    stranger = private_key_from_token(generate_key_token()["key_token"])
    with pytest.raises(ServiceError, match="refused Hephaestus's key"):
        with open_route(make_url("postgresql+psycopg://u:p@db:5432/x"), _route(bastion, stranger)):
            pass


def test_settings_are_checked_and_the_private_key_is_never_shown():
    token = generate_key_token()
    assert token["public_key"].startswith("ssh-ed25519 ") and "PRIVATE" not in json.dumps(token)
    private = private_key_from_token(token["key_token"])
    good = {"host": "bastion.clinic.example", "port": 22, "user": "hephaestus",
            "host_key_fingerprint": "SHA256:" + "b" * 43}
    stored = clean_ssh(good, private_key=private)
    view = public_view(stored)
    assert view["public_key"] == token["public_key"] and "private_key" not in view and "PRIVATE" not in json.dumps(view)
    for bad in ({**good, "host_key_fingerprint": "md5:aa"}, {**good, "user": "root; rm"}, {**good, "port": 0},
                {**good, "host": ""}):
        with pytest.raises(ServiceError):
            clean_ssh(bad, private_key=private)
    with pytest.raises(ServiceError, match="generate a new one"):
        private_key_from_token("not-a-token")


def test_production_refuses_a_bastion_on_a_private_address(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "app_env", "production")
    monkeypatch.setattr(get_settings(), "data_sources_allow_private", False)
    private = private_key_from_token(generate_key_token()["key_token"])
    with pytest.raises(ServiceError, match="public address"):
        clean_ssh({"host": "10.0.0.5", "port": 22, "user": "h", "host_key_fingerprint": "SHA256:" + "c" * 43},
                  private_key=private)


def test_the_key_endpoint_is_for_owners_and_never_returns_the_private_key(client):
    owner = _signup(client, "ssh-owner@tunnel.test")
    ws = client.get("/workspaces", headers=_headers(owner)).json()[0]["id"]
    r = client.post(f"/workspaces/{ws}/data-sources/ssh-key", headers=_headers(owner))
    assert r.status_code == 200, r.text
    assert set(r.json()) == {"key_token", "public_key"} and "PRIVATE KEY" not in r.text
    rival = _signup(client, "ssh-rival@tunnel.test")
    assert client.post(f"/workspaces/{ws}/data-sources/ssh-key", headers=_headers(rival)).status_code in (403, 404)
