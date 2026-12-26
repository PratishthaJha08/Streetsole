"""Security utilities: password hashing, tokens, cookies, validation, upload safety."""

from __future__ import annotations

import hashlib
import hmac
import re
import secrets
from http.cookies import SimpleCookie
from typing import Optional

from backend import config

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^[0-9+\-\s()]{10,16}$")
PINCODE_RE = re.compile(r"^[1-9][0-9]{5}$")
SLUG_RE = re.compile(r"[^a-z0-9]+")


def hash_password(password: str) -> str:
    """Hash a password with PBKDF2-HMAC-SHA256 and a random 16-byte salt."""
    salt = secrets.token_hex(16)
    iterations = 200_000
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
    return f"pbkdf2_sha256${iterations}${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Constant-time verification for PBKDF2 password hashes."""
    try:
        scheme, iter_str, salt, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def generate_token(nbytes: int = 32) -> str:
    return secrets.token_urlsafe(nbytes)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def parse_cookies(cookie_header: Optional[str]) -> dict[str, str]:
    if not cookie_header:
        return {}
    c = SimpleCookie()
    try:
        c.load(cookie_header)
    except Exception:
        return {}
    return {k: v.value for k, v in c.items()}


def build_cookie(
    name: str,
    value: str,
    *,
    max_age: int = 60 * 60 * 24 * config.SESSION_TTL_DAYS,
    http_only: bool = True,
    same_site: str = "Lax",
    path: str = "/",
) -> str:
    parts = [f"{name}={value}", f"Path={path}", f"Max-Age={max_age}", f"SameSite={same_site}"]
    if http_only:
        parts.append("HttpOnly")
    if config.APP_URL.startswith("https://"):
        parts.append("Secure")
    return "; ".join(parts)


def clear_cookie(name: str, path: str = "/") -> str:
    return f"{name}=; Path={path}; Max-Age=0; SameSite=Lax; HttpOnly"


def slugify(text: str) -> str:
    slug = SLUG_RE.sub("-", (text or "").strip().lower()).strip("-")
    return slug or f"item-{secrets.token_hex(4)}"


def valid_email(value: str) -> bool:
    return bool(EMAIL_RE.match((value or "").strip()))


def valid_phone(value: str) -> bool:
    digits = re.sub(r"\D", "", value or "")
    return 10 <= len(digits) <= 13 and bool(PHONE_RE.match((value or "").strip()))


def valid_pincode(value: str) -> bool:
    return bool(PINCODE_RE.match((value or "").strip()))


def detect_image_extension(data: bytes) -> Optional[str]:
    """Sniff magic bytes to accept only genuine PNG/JPEG/WEBP/GIF images."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return ".webp"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return ".gif"
    return None


def safe_int(val, default: int = 0, min_val: Optional[int] = None, max_val: Optional[int] = None) -> int:
    try:
        num = int(float(val))
    except (TypeError, ValueError):
        return default
    if min_val is not None and num < min_val:
        num = min_val
    if max_val is not None and num > max_val:
        num = max_val
    return num


def safe_str(val, max_len: int = 500) -> str:
    if val is None:
        return ""
    return str(val).strip()[:max_len]
