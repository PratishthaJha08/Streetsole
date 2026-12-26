"""Configuration loader for StreetSole e-commerce backend."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PUBLIC_DIR = BASE_DIR / "public"
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = BASE_DIR / "uploads"
DB_PATH = DATA_DIR / "streetsole.db"


def _load_dotenv(env_path: Path) -> None:
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
    except OSError:
        pass


_load_dotenv(BASE_DIR / ".env")

PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "127.0.0.1")
APP_URL = os.environ.get("APP_URL", f"http://{HOST}:{PORT}")

# Ephemeral fallback only for local dev when APP_SECRET is omitted.
APP_SECRET = os.environ.get("APP_SECRET") or secrets.token_hex(32)

BRAND_NAME = "StreetSole"
BRAND_TAGLINE = "Your Style. Your Steps. Your Way."
CURRENCY = os.environ.get("CURRENCY", "INR")
CURRENCY_SYMBOL = "₹"

FREE_SHIPPING_THRESHOLD = int(os.environ.get("FREE_SHIPPING_THRESHOLD", "999"))
STANDARD_SHIPPING_FEE = int(os.environ.get("STANDARD_SHIPPING_FEE", "79"))
COD_ENABLED = os.environ.get("COD_ENABLED", "true").lower() in ("1", "true", "yes", "on")
GUEST_CHECKOUT_ENABLED = os.environ.get("GUEST_CHECKOUT_ENABLED", "true").lower() in ("1", "true", "yes", "on")

# Razorpay server-only credentials
RAZORPAY_KEY_ID = os.environ.get("RAZORPAY_KEY_ID", "").strip()
RAZORPAY_KEY_SECRET = os.environ.get("RAZORPAY_KEY_SECRET", "").strip()
RAZORPAY_WEBHOOK_SECRET = os.environ.get("RAZORPAY_WEBHOOK_SECRET", "").strip()
RAZORPAY_LIVE_CONFIGURED = bool(RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET)

# Seed admin defaults (for initial DB bootstrap)
ADMIN_NAME = os.environ.get("ADMIN_NAME", "StreetSole Admin")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@streetsole.in").lower()
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@12345")

# Session / upload policies
SESSION_COOKIE_NAME = "ss_session"
GUEST_COOKIE_NAME = "ss_guest"
SESSION_TTL_DAYS = 14
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


def public_config() -> dict:
    """Return strictly non-sensitive config safe to expose to the browser."""
    return {
        "brandName": BRAND_NAME,
        "tagline": BRAND_TAGLINE,
        "currency": CURRENCY,
        "currencySymbol": CURRENCY_SYMBOL,
        "freeShippingThreshold": FREE_SHIPPING_THRESHOLD,
        "standardShippingFee": STANDARD_SHIPPING_FEE,
        "codEnabled": COD_ENABLED,
        "guestCheckoutEnabled": GUEST_CHECKOUT_ENABLED,
        "razorpay": {
            "configured": RAZORPAY_LIVE_CONFIGURED,
            "mode": "razorpay_checkout" if RAZORPAY_LIVE_CONFIGURED else "demo_test",
            "keyId": RAZORPAY_KEY_ID if RAZORPAY_LIVE_CONFIGURED else None,
        },
        "supportEmail": "support@streetsole.in",
        "supportPhone": "+91 80 4567 8910",
        "warehouseAddress": "StreetSole Fulfillment Hub, Indiranagar, Bengaluru, Karnataka 560038",
    }
