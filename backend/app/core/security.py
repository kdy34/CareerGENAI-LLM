"""Token and hashing helpers."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import secrets

from starlette.requests import Request


def new_delete_token() -> str:
    """256-bit URL-safe token, returned to the creator exactly once."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verify_token(token: str, expected_hash: str) -> bool:
    return hmac.compare_digest(hash_token(token), expected_hash)


def hash_ip(ip: str, salt: str) -> str:
    """Keyed hash so raw IP addresses are never stored or logged."""
    return hmac.new(salt.encode("utf-8"), ip.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def client_ip(request: Request, trust_proxy_headers: bool) -> str:
    """Best-effort client IP.

    Proxy headers are only trusted when the platform overwrites them (Vercel does), otherwise a
    client could spoof them to dodge rate limits.
    """
    if trust_proxy_headers:
        for header in ("x-vercel-forwarded-for", "x-real-ip", "x-forwarded-for"):
            raw = request.headers.get(header)
            if raw:
                candidate = raw.split(",")[0].strip()
                try:
                    return str(ipaddress.ip_address(candidate))
                except ValueError:
                    continue
    return request.client.host if request.client else "unknown"
