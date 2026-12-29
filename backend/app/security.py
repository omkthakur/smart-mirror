"""Tokens and authentication.

* Kiosk sessions and share links use random 256-bit tokens; only an HMAC of each token is stored, so a
  database leak does not reveal usable links.
* Admin access uses a password from SM_ADMIN_PASSWORD and short-lived signed bearer tokens.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time

from fastapi import Depends, Header, HTTPException, status

from .config import Settings, get_settings

ADMIN_TOKEN_TTL = 8 * 3600


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str, settings: Settings | None = None) -> str:
    key = (settings or get_settings()).secret_key.encode()
    return hmac.new(key, token.encode(), hashlib.sha256).hexdigest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def issue_admin_token(settings: Settings) -> tuple[str, int]:
    exp = int(time.time()) + ADMIN_TOKEN_TTL
    payload = f"admin.{exp}.{secrets.token_hex(8)}"
    sig = _b64(hmac.new(settings.secret_key.encode(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}", exp


def verify_admin_token(token: str, settings: Settings) -> bool:
    try:
        role, exp, nonce, sig = token.split(".")
    except ValueError:
        return False
    payload = f"{role}.{exp}.{nonce}"
    expected = _b64(hmac.new(settings.secret_key.encode(), payload.encode(), hashlib.sha256).digest())
    return role == "admin" and hmac.compare_digest(sig, expected) and int(exp) > time.time()


def check_admin_password(candidate: str, settings: Settings) -> bool:
    if not settings.admin_password:
        return False
    return hmac.compare_digest(candidate.encode(), settings.admin_password.encode())


def require_admin(authorization: str = Header(default=""), settings: Settings = Depends(get_settings)) -> None:
    token = authorization.removeprefix("Bearer ").strip()
    if not token or not verify_admin_token(token, settings):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Admin login required", headers={"WWW-Authenticate": "Bearer"})
