"""FHIR_ALLOW_PRIVATE_HOSTS: lets a laptop demo read a local FHIR server; never in production, never other blocks."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import ssrf  # noqa: E402
from agentforge_core.fhir import check_server_settings  # noqa: E402

LOCAL = "http://127.0.0.1:8090/fhir"
BEARER = {"base_url": LOCAL, "auth": "bearer", "token": "t"}


@pytest.mark.asyncio
async def test_private_fhir_refused_by_default(monkeypatch):
    monkeypatch.delenv("FHIR_ALLOW_PRIVATE_HOSTS", raising=False)
    with pytest.raises(ValueError):
        await ssrf.fhir_url_check()(LOCAL)
    assert check_server_settings(BEARER, allow_http=ssrf.private_fhir_allowed())


@pytest.mark.asyncio
async def test_private_fhir_allowed_in_development_only(monkeypatch):
    monkeypatch.setenv("FHIR_ALLOW_PRIVATE_HOSTS", "true")
    monkeypatch.setenv("APP_ENV", "development")
    await ssrf.fhir_url_check()(LOCAL)
    assert check_server_settings(BEARER, allow_http=ssrf.private_fhir_allowed()) == []
    monkeypatch.setenv("APP_ENV", "production")
    assert not ssrf.private_fhir_allowed()
    with pytest.raises(ValueError):
        await ssrf.fhir_url_check()(LOCAL)
    with pytest.raises(RuntimeError, match="FHIR_ALLOW_PRIVATE_HOSTS"):
        ssrf.refuse_dev_settings_in_production()


@pytest.mark.asyncio
async def test_private_fhir_still_refuses_credentials_and_odd_schemes(monkeypatch):
    monkeypatch.setenv("FHIR_ALLOW_PRIVATE_HOSTS", "true")
    monkeypatch.setenv("APP_ENV", "development")
    for url in ("ftp://127.0.0.1/fhir", "http://u:p@127.0.0.1/fhir", "http:///fhir"):
        with pytest.raises(ValueError):
            await ssrf.fhir_url_check()(url)


@pytest.mark.asyncio
async def test_http_block_still_refuses_private_hosts(monkeypatch):
    monkeypatch.setenv("FHIR_ALLOW_PRIVATE_HOSTS", "true")
    monkeypatch.setenv("APP_ENV", "development")
    with pytest.raises(ValueError):
        await ssrf.validate_public_http_url(LOCAL)


@pytest.mark.asyncio
async def test_fhir_client_reads_plain_http_only_when_allowed():
    import httpx

    import fhir_client

    def handler(request):
        return httpx.Response(200, json={"resourceType": "Patient", "id": "p1"})

    async def ok(_url):
        return None

    data = {"base_url": LOCAL, "auth": "bearer", "token": "t"}
    allowed = fhir_client.FhirClient(data, "k-http", ok, transport=httpx.MockTransport(handler), allow_http=True)
    assert (await allowed.read("Patient", "p1"))["id"] == "p1"
    refused = fhir_client.FhirClient(data, "k-http", ok, transport=httpx.MockTransport(handler))
    with pytest.raises(fhir_client.FhirError):
        await refused.read("Patient", "p1")


@pytest.mark.asyncio
async def test_dev_switch_reaches_only_this_machine_or_listed_hosts(monkeypatch):
    monkeypatch.setenv("FHIR_ALLOW_PRIVATE_HOSTS", "true")
    monkeypatch.setenv("APP_ENV", "development")
    monkeypatch.delenv("FHIR_DEV_HOSTS", raising=False)
    await ssrf.fhir_url_check()("http://localhost:8090/fhir")
    for url in ("http://169.254.169.254/latest/meta-data/", "http://10.0.0.5/fhir", "https://ehr.example.com/fhir"):
        with pytest.raises(ValueError):
            await ssrf.fhir_url_check()(url)
    monkeypatch.setenv("FHIR_DEV_HOSTS", "fhir.local, sim.internal")
    await ssrf.fhir_url_check()("http://fhir.local/fhir")


def test_dev_switch_needs_an_explicit_development_environment(monkeypatch):
    monkeypatch.setenv("FHIR_ALLOW_PRIVATE_HOSTS", "true")
    for env in (None, "staging", "prod", "Production "):
        if env is None:
            monkeypatch.delenv("APP_ENV", raising=False)
        else:
            monkeypatch.setenv("APP_ENV", env)
        assert not ssrf.private_fhir_allowed(), env
    monkeypatch.setenv("APP_ENV", " Development")
    assert ssrf.private_fhir_allowed()


@pytest.mark.asyncio
async def test_fhir_client_never_downgrades_https_to_http():
    import httpx

    import fhir_client

    def handler(request):
        if request.url.scheme == "https":
            return httpx.Response(200, json={"resourceType": "Bundle", "entry": [],
                                             "link": [{"relation": "next", "url": "http://ehr.example.test/fhir/Patient?p=2"}]})
        return httpx.Response(200, json={"resourceType": "Bundle", "entry": []})

    async def ok(_url):
        return None

    client = fhir_client.FhirClient({"base_url": "https://ehr.example.test/fhir", "auth": "bearer", "token": "t"}, "k-dg",
                                    ok, transport=httpx.MockTransport(handler), allow_http=True)
    with pytest.raises(fhir_client.FhirError):
        await client.search("Patient", [], 50)
