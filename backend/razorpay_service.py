"""Official Razorpay server-side integration with Test Mode simulator fallback.

Security rules enforced:
- Secret keys NEVER leave the backend.
- Orders are always created server-side with server-calculated INR amount (paise).
- Payment signatures are verified strictly via HMAC-SHA256 using constant-time compare.
- Orders are NEVER marked paid prior to successful server verification.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import urllib.error
import urllib.request
from typing import Tuple

from backend import config

RAZORPAY_ORDERS_URL = "https://api.razorpay.com/v1/orders"


def _signing_secret() -> str:
    """Secret used strictly on the server for HMAC-SHA256 signature verification."""
    return config.RAZORPAY_KEY_SECRET if config.RAZORPAY_LIVE_CONFIGURED else config.APP_SECRET


def create_razorpay_order(*, amount_inr: int, receipt: str, notes: dict | None = None) -> dict:
    """Create a Razorpay order on the server.

    Amount is converted strictly to paise (integer INR * 100).
    """
    amount_paise = int(round(amount_inr)) * 100
    if amount_paise <= 0:
        raise ValueError("Order amount must be greater than zero.")

    if config.RAZORPAY_LIVE_CONFIGURED:
        payload = json.dumps(
            {
                "amount": amount_paise,
                "currency": config.CURRENCY,
                "receipt": receipt[:40],
                "payment_capture": 1,
                "notes": notes or {},
            }
        ).encode("utf-8")
        auth_raw = f"{config.RAZORPAY_KEY_ID}:{config.RAZORPAY_KEY_SECRET}".encode("utf-8")
        auth_b64 = base64.b64encode(auth_raw).decode("ascii")
        req = urllib.request.Request(
            RAZORPAY_ORDERS_URL,
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Basic {auth_b64}",
                "User-Agent": "StreetSole-Backend/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Razorpay order creation failed ({exc.code}): {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Unable to reach Razorpay API: {exc.reason}") from exc

        return {
            "id": data["id"],
            "amount": data["amount"],
            "currency": data["currency"],
            "receipt": data.get("receipt", receipt),
            "status": data.get("status", "created"),
            "mode": "razorpay_checkout",
            "keyId": config.RAZORPAY_KEY_ID,
        }

    # Interactive Razorpay Test Mode Simulator (when API keys are not yet configured)
    # Uses the exact same order_id / payment_id / HMAC-SHA256 verification protocol.
    sim_order_id = f"order_SS_{secrets.token_hex(7)}"
    return {
        "id": sim_order_id,
        "amount": amount_paise,
        "currency": config.CURRENCY,
        "receipt": receipt[:40],
        "status": "created",
        "mode": "demo_test",
        "keyId": None,
    }


def generate_signature(razorpay_order_id: str, razorpay_payment_id: str) -> str:
    """Compute official Razorpay HMAC-SHA256 signature."""
    body = f"{razorpay_order_id}|{razorpay_payment_id}".encode("utf-8")
    return hmac.new(_signing_secret().encode("utf-8"), body, hashlib.sha256).hexdigest()


def verify_signature(razorpay_order_id: str, razorpay_payment_id: str, signature: str) -> bool:
    """Verify official Razorpay checkout signature using constant-time HMAC compare."""
    if not razorpay_order_id or not razorpay_payment_id or not signature:
        return False
    expected = generate_signature(razorpay_order_id, razorpay_payment_id)
    return hmac.compare_digest(expected, signature.strip())


def issue_demo_payment_result(razorpay_order_id: str, method: str = "upi") -> Tuple[str, str]:
    """Server-side helper used strictly in Demo Test Mode to simulate a gateway callback.

    Returns (razorpay_payment_id, valid_hmac_signature). Only available when
    RAZORPAY_LIVE_CONFIGURED is False.
    """
    if config.RAZORPAY_LIVE_CONFIGURED:
        raise RuntimeError("Demo payment simulation is disabled when live/test Razorpay keys are configured.")
    payment_id = f"pay_SS_{secrets.token_hex(7)}"
    sig = generate_signature(razorpay_order_id, payment_id)
    return payment_id, sig


def verify_webhook_signature(raw_body: bytes, received_signature: str) -> bool:
    """Verify Razorpay webhook X-Razorpay-Signature header."""
    if not config.RAZORPAY_WEBHOOK_SECRET or not received_signature:
        return False
    expected = hmac.new(
        config.RAZORPAY_WEBHOOK_SECRET.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, received_signature.strip())
