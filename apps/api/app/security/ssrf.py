"""SSRF protection for outbound/user-provided hosts (e.g. external DB connections).

Blocks loopback, private, link-local (incl. cloud metadata 169.254.169.254),
and other non-public address ranges. Used to gate opt-in external connections so
a crafted host cannot reach internal services.
"""

from __future__ import annotations

import ipaddress
import socket


class SSRFError(ValueError):
    pass


_BLOCKED_HOSTNAMES = {"localhost", "metadata.google.internal"}


def _is_public(ip: str) -> bool:
    addr = ipaddress.ip_address(ip)
    return not (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_reserved
        or addr.is_multicast
        or addr.is_unspecified
    )


def validate_host(host: str, *, resolve: bool = False) -> str:
    """Return the host if it is safe to connect to, else raise SSRFError.

    `resolve=False` (default) validates literal IPs and an explicit hostname
    denylist without DNS (safe in tests); `resolve=True` additionally resolves
    the hostname and validates every resolved address (use in production)."""
    host = (host or "").strip().lower()
    if not host:
        raise SSRFError("Empty host.")
    if host in _BLOCKED_HOSTNAMES:
        raise SSRFError(f"Host {host!r} is not allowed.")

    # Literal IP? (parse separately so our own SSRFError isn't swallowed)
    try:
        ipaddress.ip_address(host)
        is_ip = True
    except ValueError:
        is_ip = False
    if is_ip:
        if not _is_public(host):
            raise SSRFError(f"Host {host!r} resolves to a non-public address.")
        return host

    if resolve:
        try:
            infos = socket.getaddrinfo(host, None)
        except OSError as exc:
            raise SSRFError(f"Could not resolve host {host!r}.") from exc
        for info in infos:
            ip = info[4][0]
            if not _is_public(ip):
                raise SSRFError(f"Host {host!r} resolves to a non-public address ({ip}).")
    return host
