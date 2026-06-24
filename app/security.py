from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import socket
import time
from urllib.parse import urlparse

from fastapi import HTTPException, Request

from app.config import get_auth_secret, get_auth_username


class SSRFProtectionError(ValueError):
    """Erreur levée lorsqu'une URL distante vise une ressource non publique."""


MAX_REMOTE_JSON_BYTES = 1_048_576
MAX_REMOTE_REDIRECTS = 3
AUTH_COOKIE_NAME = "obns_auth"
AUTH_COOKIE_MAX_AGE = 60 * 60 * 8


def _auth_signature(payload: str) -> str:
    digest = hmac.new(get_auth_secret().encode("utf-8"), payload.encode("utf-8"), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def _make_auth_cookie(username: str) -> str:
    issued_at = str(int(time.time()))
    payload = base64.urlsafe_b64encode(f"{username}:{issued_at}".encode("utf-8")).decode("ascii").rstrip("=")
    return f"{payload}.{_auth_signature(payload)}"


def _decode_auth_cookie(cookie_value: str | None) -> str | None:
    if not cookie_value or "." not in cookie_value:
        return None

    payload, signature = cookie_value.rsplit(".", 1)
    if not hmac.compare_digest(signature, _auth_signature(payload)):
        return None

    try:
        padded_payload = payload + "=" * (-len(payload) % 4)
        decoded = base64.urlsafe_b64decode(padded_payload.encode("ascii")).decode("utf-8")
        username, issued_at_raw = decoded.rsplit(":", 1)
        issued_at = int(issued_at_raw)
    except Exception:
        return None

    if int(time.time()) - issued_at > AUTH_COOKIE_MAX_AGE:
        return None
    return username


def _is_auth_cookie_valid(request: Request) -> bool:
    return _decode_auth_cookie(request.cookies.get(AUTH_COOKIE_NAME)) == get_auth_username()


def require_admin(request: Request) -> None:
    """Protect administrator routes even when no reverse proxy is present."""
    if not _is_auth_cookie_valid(request):
        raise HTTPException(status_code=401, detail="Authentication required")


def _safe_next_url(next_url: str | None) -> str:
    if not next_url or not next_url.startswith("/") or next_url.startswith("//"):
        return "/"
    if next_url.startswith("/auth/"):
        return "/"
    return next_url


def _is_private_or_local_address(address: str) -> bool:
    """Indique si une adresse IP pointe vers une zone locale ou non publique."""
    ip = ipaddress.ip_address(address)
    return any(
        (
            ip.is_loopback,
            ip.is_private,
            ip.is_link_local,
            ip.is_multicast,
            ip.is_reserved,
            ip.is_unspecified,
        )
    )


def validate_public_http_url(url: str) -> str:
    """Valide qu'une URL HTTP(S) distante ne cible pas le réseau local.

    OBadgeNS récupère parfois des documents Open Badges hébergés par des tiers.
    Cette fonction réduit le risque SSRF en refusant les schémas non HTTP(S),
    localhost, les IP privées/locales et les noms DNS qui résolvent vers ces IP.
    """
    parsed = urlparse(str(url or "").strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise SSRFProtectionError("URL distante non autorisée")

    hostname = parsed.hostname.strip().lower().rstrip(".")
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".localhost"):
        raise SSRFProtectionError("URL locale refusée")

    try:
        if _is_private_or_local_address(hostname):
            raise SSRFProtectionError("Adresse IP non publique refusée")
    except ValueError:
        pass

    try:
        resolved = socket.getaddrinfo(hostname, parsed.port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise SSRFProtectionError("Nom DNS distant non résolu") from exc

    for item in resolved:
        address = item[4][0]
        if _is_private_or_local_address(address):
            raise SSRFProtectionError("Résolution DNS vers une adresse non publique refusée")

    return parsed.geturl()