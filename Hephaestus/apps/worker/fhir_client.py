"""FHIR R4 HTTP client (read-only): sign-in, GET with Bundle paging, safety checks.

SMART Backend Services sign-in (the standard for server-to-server EHR access): a JWT signed with the company's
private key is exchanged at the token URL for a short-lived access token (client_credentials grant,
private_key_jwt). Tokens are cached per saved key until shortly before they expire.
Every URL - base, token URL and each 'next page' link - is checked (https, public address); next-page links must
stay on the same server.
"""

from __future__ import annotations

import base64
import time
import uuid
from typing import Any, Awaitable, Callable
from urllib.parse import urlencode, urlsplit

import httpx
import jwt

from agentforge_core.fhir import bundle_resources, next_link, outcome_message

TIMEOUT = httpx.Timeout(30.0, connect=10.0)
FHIR_JSON = "application/fhir+json"
_tokens: dict[str, tuple[str, float]] = {}  # cache key -> (access token, expires at)
TRANSPORT: httpx.AsyncBaseTransport | None = None  # tests swap in a fake server


class FhirError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def client_assertion(data: dict[str, Any], now: float | None = None) -> str:
    now = now or time.time()
    headers = {"kid": data["key_id"]} if data.get("key_id") else {}
    claims = {"iss": data["client_id"], "sub": data["client_id"], "aud": data["token_url"],
              "jti": str(uuid.uuid4()), "iat": int(now), "exp": int(now) + 300}
    try:
        return jwt.encode(claims, data["private_key"], algorithm=data.get("alg") or "RS384", headers=headers)
    except (ValueError, TypeError, jwt.PyJWTError) as error:
        raise FhirError(f"The private key could not sign the sign-in request ({error}). Check private_key and alg.") from error


async def _token(client: httpx.AsyncClient, data: dict[str, Any], cache_key: str) -> str:
    cached = _tokens.get(cache_key)
    if cached and cached[1] > time.time() + 30:
        return cached[0]
    form = {"grant_type": "client_credentials", "scope": data.get("scope") or "system/*.read",
            "client_assertion_type": "urn:ietf:params:oauth:client-assertion-type:jwt-bearer",
            "client_assertion": client_assertion(data)}
    response = await client.post(data["token_url"], data=form, headers={"Accept": "application/json"})
    if response.status_code != 200:
        raise FhirError(f"The EHR refused sign-in ({response.status_code}): {response.text[:300]}", response.status_code)
    body = response.json()
    token = body.get("access_token")
    if not token:
        raise FhirError("The EHR's sign-in reply had no access_token.")
    _tokens[cache_key] = (token, time.time() + float(body.get("expires_in") or 300))
    return token


async def _headers(client: httpx.AsyncClient, data: dict[str, Any], cache_key: str) -> dict[str, str]:
    headers = {"Accept": FHIR_JSON}
    auth = data.get("auth") or "smart_backend"
    if auth == "smart_backend":
        headers["Authorization"] = f"Bearer {await _token(client, data, cache_key)}"
    elif auth == "bearer":
        headers["Authorization"] = f"Bearer {data['token']}"
    elif auth == "basic":
        pair = f"{data['username']}:{data['password']}".encode()
        headers["Authorization"] = "Basic " + base64.b64encode(pair).decode()
    return headers


class FhirClient:
    def __init__(self, data: dict[str, Any], cache_key: str, check_url: Callable[[str], Awaitable[None]],
                 transport: httpx.AsyncBaseTransport | None = None, allow_http: bool = False):
        self.data, self.cache_key, self.check_url = data, cache_key, check_url
        self.schemes = {"https", "http"} if allow_http else {"https"}  # http: local demo servers only
        self.base = str(data["base_url"]).rstrip("/")
        self.host = urlsplit(self.base).netloc.lower()
        self.transport = transport
        self.requests = 0

    async def _get(self, client: httpx.AsyncClient, url: str) -> dict[str, Any]:
        if (urlsplit(url).netloc.lower() != self.host or urlsplit(url).scheme not in self.schemes
                or urlsplit(url).scheme != urlsplit(self.base).scheme):  # never downgrade https to http
            raise FhirError("The EHR pointed to a page on another server - stopped for safety.")
        await self.check_url(url)
        self.requests += 1
        response = await client.get(url, headers=await _headers(client, self.data, self.cache_key))
        if response.status_code == 401 and (self.data.get("auth") or "smart_backend") == "smart_backend":
            _tokens.pop(self.cache_key, None)  # expired early - sign in again once
            response = await client.get(url, headers=await _headers(client, self.data, self.cache_key))
        try:
            body = response.json()
        except ValueError:
            body = None
        if response.status_code >= 400:
            detail = outcome_message(body) or response.text[:300]
            raise FhirError(f"The EHR answered {response.status_code}: {detail}", response.status_code)
        if not isinstance(body, dict):
            raise FhirError("The EHR's reply was not FHIR JSON.")
        return body

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=TIMEOUT, transport=self.transport or TRANSPORT,
                                 follow_redirects=False)

    async def read(self, resource_type: str, resource_id: str) -> dict[str, Any]:
        if self.data.get("token_url"):
            await self.check_url(str(self.data["token_url"]))
        async with self._client() as client:
            return await self._get(client, f"{self.base}/{resource_type}/{resource_id}")

    async def search(self, path: str, params: list[tuple[str, str]], limit: int) -> tuple[list[dict[str, Any]], bool]:
        """All pages until `limit` resources. Returns (resources, more_available)."""
        if self.data.get("token_url"):
            await self.check_url(str(self.data["token_url"]))
        url = f"{self.base}/{path}" + (f"?{urlencode(params + [('_count', str(min(limit, 100)))])}"
                                       if path != "metadata" else "")
        found: list[dict[str, Any]] = []
        async with self._client() as client:
            while url and len(found) < limit:
                bundle = await self._get(client, url)
                if bundle.get("resourceType") != "Bundle":
                    return [bundle], False
                found += bundle_resources(bundle)
                url = next_link(bundle)
        return found[:limit], bool(url) or len(found) > limit
