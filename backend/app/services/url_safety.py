"""Stop monitors from reaching private/internal addresses (SSRF protection).

SSRF = "Server-Side Request Forgery": tricking a server into sending
requests to places only IT can reach - your router (192.168.x.x), the
server itself (127.0.0.1), cloud metadata services (169.254.169.254)
that can leak passwords, other machines on a private network...

A monitoring tool sends requests to whatever URL a user types, so it is
exactly the kind of app attackers look for. We block private targets
in two places:
  1. When a monitor is saved: obvious cases like http://127.0.0.1 or
     http://localhost are rejected right away (fast, clear feedback).
  2. Before EVERY request the checker sends, including each redirect:
     the hostname is looked up (DNS) and every address it points to is
     checked. A harmless-looking name can point to a private address,
     and a public site can redirect to one.

Set ALLOW_PRIVATE_TARGETS=true in .env to turn this off, e.g. to monitor
an API running on your own computer.
"""

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

import httpx

from app.config import settings

# Hostnames that always mean "this machine" or "the local network".
BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")


class BlockedTargetError(httpx.RequestError):
    """Raised (and recorded as a failed check) when a target is private.
    It extends httpx.RequestError so the checker treats it like any other
    "couldn't reach it" error - without retrying (see checker.py)."""


def is_private_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """True for any address that isn't a normal public internet address."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped  # "::ffff:127.0.0.1" is really 127.0.0.1
    return not ip.is_global or ip.is_multicast


def blocked_reason_for_host(host: str) -> str | None:
    """Check a hostname WITHOUT looking it up. None = looks fine."""
    host = host.lower().rstrip(".")
    if host == "localhost" or host.endswith(BLOCKED_HOST_SUFFIXES):
        return f"'{host}' is a local address"
    try:
        ip = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return None  # a normal name like api.github.com: checked by DNS later
    if is_private_ip(ip):
        return f"{ip} is a private or reserved address"
    return None


def blocked_reason_for_url(url: str) -> str | None:
    """Used when saving a monitor. None = allowed."""
    if settings.allow_private_targets:
        return None
    host = urlsplit(url).hostname
    if not host:
        return "URL has no host"
    return blocked_reason_for_host(host)


async def resolve(host: str) -> list[str]:
    """DNS lookup: every IP address a hostname points to."""
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    return sorted({info[4][0] for info in infos})


async def guard_request(request: httpx.Request) -> None:
    """httpx calls this before sending each request (and each redirect).
    Raises BlockedTargetError to stop a request to a private address."""
    if settings.allow_private_targets:
        return
    host = request.url.host
    reason = blocked_reason_for_host(host)
    if reason is None:
        try:
            addresses = await resolve(host)
        except socket.gaierror:
            return  # can't resolve: let httpx report the DNS error normally
        for address in addresses:
            if is_private_ip(ipaddress.ip_address(address.split("%")[0])):
                reason = f"{host} resolves to private address {address}"
                break
    if reason:
        raise BlockedTargetError(f"Blocked: {reason}", request=request)
