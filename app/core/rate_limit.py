"""Proxy-safe client IP resolution and shared SlowAPI rate limiter (P0-01).

Prevents rate-limit bypass via spoofed X-Forwarded-For headers by:
1. Exporting a single shared Limiter instance used by both app.main and app.api.routes.
2. Ignoring X-Forwarded-For completely unless the direct peer is a private proxy IP
   (e.g. Render's internal reverse proxy on 10.x.x.x / 172.16-31.x.x / 192.168.x.x).
3. When behind a trusted private proxy, selecting the rightmost non-private IP
   appended by the reverse proxy rather than the client-controllable leftmost entry.
"""

from __future__ import annotations
import ipaddress
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address


def _is_trusted_proxy_ip(host: str) -> bool:
    """Returns True only for RFC1918 / internal non-loopback proxy peer addresses."""
    if not host:
        return False
    try:
        addr = ipaddress.ip_address(host.strip())
        return addr.is_private and not addr.is_loopback
    except ValueError:
        return False


def _is_public_ip(host: str) -> bool:
    try:
        addr = ipaddress.ip_address(host.strip())
        return not (addr.is_private or addr.is_loopback or addr.is_reserved or addr.is_multicast)
    except ValueError:
        return False


def client_ip(request: Request) -> str:
    """Resolves the verified client IP without trusting spoofed leftmost X-Forwarded-For."""
    direct_ip = get_remote_address(request) or "unknown"
    if not _is_trusted_proxy_ip(direct_ip):
        return direct_ip

    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        hops = [h.strip() for h in forwarded.split(",") if h.strip()]
        # Scan right-to-left: the reverse proxy appends the verified client IP on the right.
        for hop in reversed(hops):
            if _is_public_ip(hop):
                return hop
        if hops:
            return hops[-1]

    return direct_ip


limiter = Limiter(key_func=client_ip)
