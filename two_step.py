"""Two-step sign-in: authenticator app codes (TOTP, RFC 6238), one-time
recovery codes and "remember this device" tokens. Standard library only."""

from __future__ import annotations

import base64
import hashlib
import hmac
import re
import secrets
import struct
import time
from urllib.parse import quote

STEP_SECONDS = 30
DIGITS = 6
# Codes from one step either side are accepted, for clocks a little out.
DRIFT_STEPS = 1
RECOVERY_COUNT = 10
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


def new_secret() -> str:
    """A random 160-bit key in the base32 form authenticator apps expect."""
    return base64.b32encode(secrets.token_bytes(20)).decode("ascii").rstrip("=")


def spaced(secret: str) -> str:
    """The key in groups of four, for typing into an app by hand."""
    return " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))


def _key(secret: str) -> bytes:
    clean = secret.strip().replace(" ", "").upper()
    return base64.b32decode(clean + "=" * (-len(clean) % 8))


def code_at(secret: str, step: int) -> str:
    digest = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 10 ** DIGITS:0{DIGITS}d}"


def clean_code(code: object) -> str:
    return re.sub(r"[\s-]", "", code).lower() if isinstance(code, str) else ""


def check_code(secret: str, code: object, last_step: int = 0, now: float | None = None) -> int:
    """The time step `code` belongs to, or 0. A step at or before `last_step`
    is refused, so a code that was already used can't be used again."""
    clean = clean_code(code)
    if not re.fullmatch(rf"\d{{{DIGITS}}}", clean):
        return 0
    current = int((time.time() if now is None else now) // STEP_SECONDS)
    for step in range(current - DRIFT_STEPS, current + DRIFT_STEPS + 1):
        if step > last_step and hmac.compare_digest(code_at(secret, step), clean):
            return step
    return 0


def otpauth_uri(secret: str, account: str, issuer: str) -> str:
    """The link an authenticator app reads from the QR code."""
    label = quote(f"{issuer}:{account}", safe="")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer, safe='')}"


def new_recovery_codes(count: int = RECOVERY_COUNT) -> list[str]:
    def one() -> str:
        letters = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(10))
        return f"{letters[:5]}-{letters[5:]}"

    return [one() for _ in range(count)]


def recovery_digest(code: object) -> str:
    return hashlib.sha256(clean_code(code).encode("utf-8")).hexdigest()


def looks_like_recovery(code: object) -> bool:
    return bool(re.fullmatch(rf"[{RECOVERY_ALPHABET}]{{10}}", clean_code(code)))


def device_cookie_name(account: str) -> str:
    return "cn_device_" + hashlib.sha256(account.encode("utf-8")).hexdigest()[:12]


def _device_sig(key: bytes, account: str, marker: str, expires: int) -> str:
    return hmac.new(key, f"{account}|{marker}|{expires}".encode("utf-8"), hashlib.sha256).hexdigest()[:40]


def device_token(key: bytes, account: str, marker: str, expires: int) -> str:
    return f"{expires}.{_device_sig(key, account, marker, expires)}"


def device_ok(key: bytes, account: str, marker: str, token: object, now: float | None = None) -> bool:
    """Whether a remembered-device token is this account's, unexpired, and
    from before nothing changed (the marker covers the password and setup)."""
    if not isinstance(token, str) or "." not in token:
        return False
    expires_text, sig = token.split(".", 1)
    if not expires_text.isdigit():
        return False
    expires = int(expires_text)
    if expires < (time.time() if now is None else now):
        return False
    return hmac.compare_digest(sig, _device_sig(key, account, marker, expires))
