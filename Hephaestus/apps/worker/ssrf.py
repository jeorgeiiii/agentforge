import asyncio
import ipaddress
import os
import socket
from urllib.parse import urlsplit


async def validate_public_http_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("HTTP node URLs must use http or https and include a hostname.")
    if parsed.username or parsed.password:
        raise ValueError("Credentials are not allowed in HTTP node URLs.")
    if parsed.port not in (None, 80, 443):
        raise ValueError("HTTP node URLs may only use ports 80 and 443.")

    try:
        addresses = await asyncio.to_thread(
            socket.getaddrinfo,
            parsed.hostname,
            parsed.port or (443 if parsed.scheme == "https" else 80),
            type=socket.SOCK_STREAM,
        )
    except socket.gaierror as error:
        raise ValueError("The HTTP node hostname could not be resolved.") from error
    if not addresses:
        raise ValueError("The HTTP node hostname did not resolve to an address.")
    for address in {item[4][0] for item in addresses}:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
        if not ip.is_global:
            raise ValueError("HTTP node URLs must resolve only to public IP addresses.")


def _dev_flag() -> bool:
    return os.getenv("FHIR_ALLOW_PRIVATE_HOSTS", "").strip().lower() in {"1", "true", "yes"}


def private_fhir_allowed() -> bool:
    """Development-only switch so a laptop demo can read a local FHIR server (e.g. the synthetic EHR). Needs an
    explicit APP_ENV of development or test - never on staging, never when APP_ENV is unset."""
    from agentforge_core.fhir import DEV_ENVIRONMENTS

    return _dev_flag() and os.getenv("APP_ENV", "").strip().lower() in DEV_ENVIRONMENTS


def refuse_dev_settings_in_production() -> None:
    """Worker startup: development-only switches are an error in production, not silently ignored."""
    from agentforge_core.fhir import DEV_ENVIRONMENTS

    if _dev_flag() and os.getenv("APP_ENV", "").strip().lower() not in DEV_ENVIRONMENTS:
        raise RuntimeError("FHIR_ALLOW_PRIVATE_HOSTS is for local demos only (APP_ENV=development or test); "
                           "remove it everywhere else.")


async def _validate_dev_fhir_url(url: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("FHIR URLs must use http or https and include a hostname.")
    if parsed.username or parsed.password:
        raise ValueError("Credentials are not allowed in FHIR URLs.")
    from agentforge_core.fhir import dev_host_allowed

    extra = os.getenv("FHIR_DEV_HOSTS", "")
    if dev_host_allowed(url, extra):
        return
    try:  # a name that resolves only to this machine is fine too
        addresses = await asyncio.to_thread(socket.getaddrinfo, parsed.hostname, parsed.port or 80,
                                            type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        raise ValueError("The FHIR hostname could not be resolved.") from error
    if not addresses or not all(ipaddress.ip_address(a[4][0].split("%", 1)[0]).is_loopback for a in addresses):
        raise ValueError("With FHIR_ALLOW_PRIVATE_HOSTS the FHIR block may only reach this machine or a host "
                         "listed in FHIR_DEV_HOSTS.")


def fhir_url_check():
    """The URL check the FHIR block uses: public-only, unless the development switch is on."""
    return _validate_dev_fhir_url if private_fhir_allowed() else validate_public_http_url
