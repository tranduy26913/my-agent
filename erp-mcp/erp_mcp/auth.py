"""Xác thực người đang chat: access token Zitadel trong header Authorization (như knowledge-mcp).

erp-mcp là hệ thống riêng nên tự kiểm token, không gọi sang backend. Token chỉ cho biết "người này là ai" (email
đã xác minh). "Được xem gì" do authz.py quyết định từ danh bạ của ERP, tra lại ở MỖI lời gọi tool.
"""

from __future__ import annotations

import threading
import time
from functools import lru_cache

import httpx
import jwt

from erp_mcp.config import settings

LEEWAY_SECONDS = 10
JWKS_MIN_REFRESH_SECONDS = 30
USERINFO_TTL_SECONDS = 300


class AuthError(Exception):
    pass


class OidcVerifier:
    def __init__(self, issuer: str, project_id: str, base_url: str, host_header: str = "") -> None:
        self.issuer, self.project_id, self.base = issuer.rstrip("/"), project_id, base_url.rstrip("/")
        self.headers = {"Host": host_header} if host_header else {}
        self._keys: dict[str, object] = {}
        self._last_fetch = float("-inf")
        self._lock = threading.Lock()
        self._userinfo: dict[str, tuple[float, str]] = {}

    def _key(self, kid: str | None):
        with self._lock:
            if kid not in self._keys and time.monotonic() - self._last_fetch >= JWKS_MIN_REFRESH_SECONDS:
                try:
                    r = httpx.get(f"{self.base}/oauth/v2/keys", headers=self.headers, timeout=5)
                    r.raise_for_status()
                    self._keys = {k["kid"]: jwt.PyJWK.from_dict(k).key for k in r.json().get("keys", [])
                                  if k.get("kty") == "RSA" and k.get("use", "sig") == "sig" and k.get("kid")}
                except (httpx.HTTPError, ValueError, jwt.PyJWTError) as e:
                    raise AuthError("không lấy được khoá xác thực của Zitadel") from e
                finally:
                    self._last_fetch = time.monotonic()
            if kid not in self._keys:
                raise AuthError("token ký bằng khoá không rõ")
            return self._keys[kid]

    def email(self, token: str) -> str:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as e:
            raise AuthError("token không hợp lệ") from e
        if header.get("alg") != "RS256":  # không nhận `none`, HS256
            raise AuthError("token không hợp lệ")
        try:
            claims = jwt.decode(token, self._key(header.get("kid")), algorithms=["RS256"], issuer=self.issuer,
                                audience=self.project_id, leeway=LEEWAY_SECONDS,
                                options={"require": ["exp", "iss", "aud", "sub"]})
        except jwt.ExpiredSignatureError as e:
            raise AuthError("token đã hết hạn") from e
        except jwt.PyJWTError as e:
            raise AuthError("token không hợp lệ") from e
        if claims.get("email"):
            if claims.get("email_verified") is not True:
                raise AuthError("email chưa được xác minh")
            return str(claims["email"]).strip().lower()
        return self._email_from_userinfo(claims["sub"], token)

    def _email_from_userinfo(self, sub: str, token: str) -> str:
        hit = self._userinfo.get(sub)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        try:
            r = httpx.get(f"{self.base}/oidc/v1/userinfo",
                          headers={**self.headers, "Authorization": f"Bearer {token}"}, timeout=5)
        except httpx.HTTPError as e:
            raise AuthError("không hỏi được userinfo của Zitadel") from e
        if r.status_code >= 400:
            raise AuthError("token không còn hiệu lực")
        info = r.json()
        if info.get("sub") != sub or not info.get("email") or info.get("email_verified") is not True:
            raise AuthError("không xác định được email đã xác minh")
        email = str(info["email"]).strip().lower()
        self._userinfo[sub] = (time.monotonic() + USERINFO_TTL_SECONDS, email)
        return email


@lru_cache
def get_verifier() -> OidcVerifier | None:
    if not settings.oidc_issuer or not settings.oidc_project_id:
        return None
    return OidcVerifier(settings.oidc_issuer, settings.oidc_project_id,
                        settings.oidc_internal_url or settings.oidc_issuer, settings.oidc_host_header)


def dev_token_map() -> dict[str, str]:
    if settings.env != "dev" or not settings.dev_tokens.strip():
        return {}
    out = {}
    for pair in settings.dev_tokens.split(","):
        token, _, email = pair.partition("=")
        if token.strip() and email.strip():
            out[token.strip()] = email.strip().lower()
    return out


def email_from_headers(headers: dict[str, str] | None, verifier: OidcVerifier | None,
                       dev_tokens: dict[str, str] | None = None) -> str:
    """Email đã xác thực, hoặc AuthError. Không có token hợp lệ thì từ chối (fail closed)."""
    h = {k.lower(): v for k, v in (headers or {}).items()}
    auth = h.get("authorization", "").strip()
    if not auth.lower().startswith("bearer ") or "{{" in auth or not auth[7:].strip():
        raise AuthError("thiếu Bearer token (hãy đăng nhập LibreChat bằng Zitadel)")
    token = auth[7:].strip()
    if dev_tokens and token in dev_tokens:
        return dev_tokens[token]
    if verifier is None:
        raise AuthError("chưa cấu hình OIDC để kiểm token")
    return verifier.email(token)
