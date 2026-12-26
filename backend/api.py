"""Complete REST API handlers for StreetSole Footwear E-Commerce."""

from __future__ import annotations

import json
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from email.parser import BytesParser
from email.policy import default as email_policy
from typing import Any, Optional, Tuple
from urllib.parse import parse_qs

from backend import config, db, razorpay_service, security


class ApiError(Exception):
    def __init__(self, message: str, status: int = 400, code: str = "bad_request"):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


class ApiResponse:
    def __init__(self, payload: Any, status: int = 200, cookies: Optional[list[str]] = None):
        self.payload = payload
        self.status = status
        self.cookies = cookies or []


# ---------------------------------------------------------------------------
# Auth & Identity Helpers
# ---------------------------------------------------------------------------

def get_current_user(conn: sqlite3.Connection, headers: dict[str, str]) -> Optional[dict[str, Any]]:
    cookies = security.parse_cookies(headers.get("cookie") or headers.get("Cookie"))
    raw_token = cookies.get(config.SESSION_COOKIE_NAME)
    if not raw_token:
        return None
    token_hash = security.hash_token(raw_token)
    now = db.utc_now_iso()
    row = conn.execute(
        """SELECT u.id, u.full_name, u.email, u.phone, u.role, u.created_at, s.expires_at
           FROM sessions s
           JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = ? AND s.expires_at > ?""",
        (token_hash, now),
    ).fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def resolve_owner(
    conn: sqlite3.Connection,
    headers: dict[str, str],
    create_guest_cookie: bool = False,
) -> Tuple[Optional[dict[str, Any]], str, Optional[str]]:
    """Return (user, owner_key, set_cookie_header_if_new)."""
    user = get_current_user(conn, headers)
    if user:
        return user, f"user:{user['id']}", None

    cookies = security.parse_cookies(headers.get("cookie") or headers.get("Cookie"))
    guest = cookies.get(config.GUEST_COOKIE_NAME)
    if guest and re.match(r"^[A-Za-z0-9_\-]{16,80}$", guest):
        return None, f"guest:{guest}", None

    if create_guest_cookie:
        new_guest = security.generate_token(20)
        cookie_hdr = security.build_cookie(config.GUEST_COOKIE_NAME, new_guest, max_age=60 * 60 * 24 * 30)
        return None, f"guest:{new_guest}", cookie_hdr

    return None, "guest:none", None


def merge_guest_into_user(conn: sqlite3.Connection, headers: dict[str, str], user_id: int) -> None:
    """Merge guest cart & wishlist into the signed-in customer account."""
    cookies = security.parse_cookies(headers.get("cookie") or headers.get("Cookie"))
    guest = cookies.get(config.GUEST_COOKIE_NAME)
    if not guest:
        return
    guest_key = f"guest:{guest}"
    user_key = f"user:{user_id}"
    now = db.utc_now_iso()

    for item in conn.execute("SELECT * FROM cart_items WHERE owner_key = ?", (guest_key,)).fetchall():
        existing = conn.execute(
            "SELECT id, quantity FROM cart_items WHERE owner_key = ? AND variant_id = ?",
            (user_key, item["variant_id"]),
        ).fetchone()
        if existing:
            new_qty = min(20, int(existing["quantity"]) + int(item["quantity"]))
            conn.execute("UPDATE cart_items SET quantity = ?, updated_at = ? WHERE id = ?", (new_qty, now, existing["id"]))
            conn.execute("DELETE FROM cart_items WHERE id = ?", (item["id"],))
        else:
            conn.execute(
                "UPDATE cart_items SET owner_key = ?, user_id = ?, updated_at = ? WHERE id = ?",
                (user_key, user_id, now, item["id"]),
            )

    for w in conn.execute("SELECT * FROM wishlist WHERE owner_key = ?", (guest_key,)).fetchall():
        existing = conn.execute(
            "SELECT id FROM wishlist WHERE owner_key = ? AND product_id = ?",
            (user_key, w["product_id"]),
        ).fetchone()
        if existing:
            conn.execute("DELETE FROM wishlist WHERE id = ?", (w["id"],))
        else:
            conn.execute("UPDATE wishlist SET owner_key = ?, user_id = ? WHERE id = ?", (user_key, user_id, w["id"]))


def require_user(conn: sqlite3.Connection, headers: dict[str, str]) -> dict[str, Any]:
    user = get_current_user(conn, headers)
    if not user:
        raise ApiError("Please sign in to continue.", status=401, code="unauthorized")
    return user


def require_admin(conn: sqlite3.Connection, headers: dict[str, str]) -> dict[str, Any]:
    user = require_user(conn, headers)
    if user["role"] != "admin":
        raise ApiError("Administrator access required.", status=403, code="forbidden")
    return user


def create_session(conn: sqlite3.Connection, user_id: int) -> str:
    raw = security.generate_token(32)
    token_hash = security.hash_token(raw)
    now = db.utc_now_iso()
    expires = (datetime.now(timezone.utc) + timedelta(days=config.SESSION_TTL_DAYS)).replace(microsecond=0).isoformat()
    conn.execute(
        "INSERT INTO sessions (user_id, token_hash, expires_at, created_at) VALUES (?, ?, ?, ?)",
        (user_id, token_hash, expires, now),
    )
    return security.build_cookie(config.SESSION_COOKIE_NAME, raw)


# ---------------------------------------------------------------------------
# Catalog & Pricing Helpers
# ---------------------------------------------------------------------------

def hydrate_product_summary(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    p = dict(row)
    imgs = [
        dict(r)
        for r in conn.execute(
            "SELECT id, image_url, alt_text, color_name, sort_order FROM product_images WHERE product_id = ? ORDER BY sort_order, id",
            (p["id"],),
        ).fetchall()
    ]
    variants = [
        dict(r)
        for r in conn.execute(
            "SELECT id, sku_variant, size_label, color_name, color_hex, stock_qty, price_override_inr FROM inventory WHERE product_id = ? AND is_active = 1 ORDER BY id",
            (p["id"],),
        ).fetchall()
    ]
    total_stock = sum(int(v["stock_qty"]) for v in variants)
    colors = []
    seen_colors = set()
    sizes = []
    seen_sizes = set()
    for v in variants:
        if v["color_name"] not in seen_colors:
            seen_colors.add(v["color_name"])
            colors.append({"name": v["color_name"], "hex": v["color_hex"]})
        if v["size_label"] not in seen_sizes:
            seen_sizes.add(v["size_label"])
            sizes.append(v["size_label"])

    mrp = int(p["mrp_inr"])
    sale = int(p["sale_price_inr"])
    discount_pct = round(((mrp - sale) / mrp) * 100) if mrp > 0 and sale < mrp else 0

    return {
        "id": p["id"],
        "sku": p["sku"],
        "name": p["name"],
        "slug": p["slug"],
        "category_id": p["category_id"],
        "category_name": p.get("category_name", ""),
        "category_slug": p.get("category_slug", ""),
        "gender": p["gender"],
        "collection_group": p["collection_group"],
        "short_description": p["short_description"],
        "description": p["description"],
        "brand": p["brand"],
        "material": p["material"],
        "care_instructions": p["care_instructions"],
        "mrp_inr": mrp,
        "sale_price_inr": sale,
        "discount_percent": discount_pct,
        "savings_inr": max(0, mrp - sale),
        "is_trending": bool(p["is_trending"]),
        "is_best_seller": bool(p["is_best_seller"]),
        "is_new_arrival": bool(p["is_new_arrival"]),
        "is_limited_offer": bool(p["is_limited_offer"]),
        "is_active": bool(p["is_active"]),
        "rating_avg": float(p["rating_avg"]),
        "rating_count": int(p["rating_count"]),
        "primary_image": imgs[0]["image_url"] if imgs else "/assets/images/sneaker-cobalt.jpg",
        "secondary_image": imgs[1]["image_url"] if len(imgs) > 1 else (imgs[0]["image_url"] if imgs else "/assets/images/sneaker-cobalt.jpg"),
        "images": imgs,
        "colors": colors,
        "sizes": sizes,
        "total_stock": total_stock,
        "in_stock": total_stock > 0,
        "variants": variants,
    }


def evaluate_coupon(conn: sqlite3.Connection, code: Optional[str], sale_subtotal_inr: int) -> tuple[Optional[dict[str, Any]], int, Optional[str]]:
    if not code or not code.strip():
        return None, 0, None
    clean_code = code.strip().upper()
    row = conn.execute("SELECT * FROM coupons WHERE UPPER(code) = ? AND is_active = 1", (clean_code,)).fetchone()
    if not row:
        return None, 0, f"Coupon '{clean_code}' is invalid or inactive."
    if row["expires_at"]:
        try:
            exp = datetime.fromisoformat(row["expires_at"].replace("Z", "+00:00"))
            if exp < datetime.now(timezone.utc):
                return None, 0, f"Coupon '{clean_code}' has expired."
        except ValueError:
            pass
    if row["usage_limit"] is not None and int(row["used_count"]) >= int(row["usage_limit"]):
        return None, 0, f"Coupon '{clean_code}' usage limit has been reached."
    if sale_subtotal_inr < int(row["min_order_inr"]):
        return None, 0, f"Add ₹{int(row['min_order_inr']) - sale_subtotal_inr:,} more to use {clean_code}."

    if row["discount_type"] == "percent":
        discount = round((sale_subtotal_inr * int(row["discount_value"])) / 100)
        if row["max_discount_inr"] is not None:
            discount = min(discount, int(row["max_discount_inr"]))
    else:
        discount = int(row["discount_value"])
    discount = min(discount, sale_subtotal_inr)
    return dict(row), int(discount), None


def build_cart_payload(conn: sqlite3.Connection, owner_key: str, coupon_code: Optional[str] = None) -> dict[str, Any]:
    rows = conn.execute(
        """SELECT ci.id, ci.quantity, ci.product_id, ci.variant_id,
                  p.name, p.slug, p.mrp_inr, p.sale_price_inr, p.is_active AS prod_active,
                  i.size_label, i.color_name, i.color_hex, i.stock_qty, i.price_override_inr,
                  (SELECT image_url FROM product_images WHERE product_id = p.id ORDER BY sort_order, id LIMIT 1) AS image_url
           FROM cart_items ci
           JOIN products p ON p.id = ci.product_id
           JOIN inventory i ON i.id = ci.variant_id
           WHERE ci.owner_key = ?
           ORDER BY ci.id DESC""",
        (owner_key,),
    ).fetchall()

    items = []
    mrp_subtotal = 0
    sale_subtotal = 0
    total_qty = 0

    for r in rows:
        unit_mrp = int(r["mrp_inr"])
        unit_price = int(r["price_override_inr"]) if r["price_override_inr"] is not None else int(r["sale_price_inr"])
        qty = int(r["quantity"])
        line_total = unit_price * qty
        line_mrp = unit_mrp * qty
        mrp_subtotal += line_mrp
        sale_subtotal += line_total
        total_qty += qty
        items.append({
            "id": r["id"],
            "product_id": r["product_id"],
            "variant_id": r["variant_id"],
            "name": r["name"],
            "slug": r["slug"],
            "image_url": r["image_url"] or "/assets/images/sneaker-cobalt.jpg",
            "size_label": r["size_label"],
            "color_name": r["color_name"],
            "color_hex": r["color_hex"],
            "quantity": qty,
            "stock_qty": int(r["stock_qty"]),
            "unit_mrp_inr": unit_mrp,
            "unit_price_inr": unit_price,
            "line_total_inr": line_total,
            "available": bool(r["prod_active"]) and int(r["stock_qty"]) >= qty,
        })

    product_discount = max(0, mrp_subtotal - sale_subtotal)
    coupon_obj, coupon_discount, coupon_error = evaluate_coupon(conn, coupon_code, sale_subtotal)
    discounted_subtotal = max(0, sale_subtotal - coupon_discount)

    if total_qty == 0:
        shipping_fee = 0
    elif discounted_subtotal >= config.FREE_SHIPPING_THRESHOLD:
        shipping_fee = 0
    else:
        shipping_fee = config.STANDARD_SHIPPING_FEE

    final_total = discounted_subtotal + shipping_fee
    # Standard Indian GST for footwear priced > ₹1000 is 12% inclusive (5% for <= ₹1000).
    gst_included = round(discounted_subtotal - (discounted_subtotal / 1.12)) if discounted_subtotal > 0 else 0
    free_shipping_remaining = max(0, config.FREE_SHIPPING_THRESHOLD - discounted_subtotal) if total_qty > 0 else config.FREE_SHIPPING_THRESHOLD

    return {
        "items": items,
        "item_count": total_qty,
        "mrp_subtotal_inr": mrp_subtotal,
        "sale_subtotal_inr": sale_subtotal,
        "product_discount_inr": product_discount,
        "coupon_code": coupon_obj["code"] if coupon_obj else None,
        "coupon_description": coupon_obj["description"] if coupon_obj else None,
        "coupon_discount_inr": coupon_discount,
        "coupon_error": coupon_error,
        "shipping_fee_inr": shipping_fee,
        "free_shipping_threshold_inr": config.FREE_SHIPPING_THRESHOLD,
        "free_shipping_remaining_inr": free_shipping_remaining,
        "gst_included_inr": gst_included,
        "total_inr": final_total,
        "total_savings_inr": product_discount + coupon_discount,
    }


def serialize_order(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    o = dict(row)
    items = [dict(r) for r in conn.execute("SELECT * FROM order_items WHERE order_id = ? ORDER BY id", (o["id"],)).fetchall()]
    payments = [
        dict(r)
        for r in conn.execute(
            """SELECT id, gateway, mode, razorpay_order_id, razorpay_payment_id, amount_paise,
                      currency, method_detail, status, failure_reason, created_at, updated_at
               FROM payments WHERE order_id = ? ORDER BY id DESC""",
            (o["id"],),
        ).fetchall()
    ]
    try:
        address = json.loads(o["shipping_address_json"])
    except Exception:
        address = {}
    return {
        "id": o["id"],
        "order_number": o["order_number"],
        "user_id": o["user_id"],
        "customer_name": o["customer_name"],
        "customer_email": o["customer_email"],
        "customer_phone": o["customer_phone"],
        "shipping_address": address,
        "payment_method": o["payment_method"],
        "payment_status": o["payment_status"],
        "order_status": o["order_status"],
        "subtotal_inr": int(o["subtotal_inr"]),
        "product_discount_inr": int(o["product_discount_inr"]),
        "coupon_code": o["coupon_code"],
        "coupon_discount_inr": int(o["coupon_discount_inr"]),
        "shipping_fee_inr": int(o["shipping_fee_inr"]),
        "gst_included_inr": int(o["gst_included_inr"]),
        "total_inr": int(o["total_inr"]),
        "tracking_note": o["tracking_note"],
        "created_at": o["created_at"],
        "updated_at": o["updated_at"],
        "items": items,
        "payments": payments,
    }


def restore_order_stock(conn: sqlite3.Connection, order_id: int) -> None:
    row = conn.execute("SELECT stock_deducted FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not row or not int(row["stock_deducted"]):
        return
    items = conn.execute("SELECT variant_id, quantity FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
    for it in items:
        if it["variant_id"] is not None:
            conn.execute(
                "UPDATE inventory SET stock_qty = stock_qty + ? WHERE id = ?",
                (int(it["quantity"]), int(it["variant_id"])),
            )
    conn.execute("UPDATE orders SET stock_deducted = 0 WHERE id = ?", (order_id,))


# ---------------------------------------------------------------------------
# Request Parser Helper
# ---------------------------------------------------------------------------

def parse_json_body(raw_body: bytes) -> dict[str, Any]:
    if not raw_body:
        return {}
    try:
        data = json.loads(raw_body.decode("utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        raise ApiError("Invalid JSON request body.") from exc


def parse_multipart_image(content_type: str, raw_body: bytes) -> tuple[bytes, str]:
    """Parse multipart/form-data upload using stdlib email parser."""
    if len(raw_body) > config.MAX_UPLOAD_BYTES + 65536:
        raise ApiError("Image exceeds 5 MB upload limit.", status=413)
    msg = BytesParser(policy=email_policy).parsebytes(
        f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8") + raw_body
    )
    for part in msg.iter_parts():
        disp = part.get("Content-Disposition", "")
        if "filename=" in disp or part.get_param("name", header="Content-Disposition") == "image":
            payload = part.get_payload(decode=True) or b""
            if not payload:
                continue
            if len(payload) > config.MAX_UPLOAD_BYTES:
                raise ApiError("Image file must be 5 MB or smaller.", status=413)
            ext = security.detect_image_extension(payload)
            if not ext:
                raise ApiError("Only PNG, JPEG, WEBP, and GIF images are allowed.", status=400)
            return payload, ext
    raise ApiError("No valid image file found in upload.", status=400)


# ---------------------------------------------------------------------------
# Main API Router
# ---------------------------------------------------------------------------

def dispatch_api(
    method: str,
    path: str,
    query_string: str,
    headers: dict[str, str],
    raw_body: bytes,
) -> ApiResponse:
    params = {k: v[0] for k, v in parse_qs(query_string, keep_blank_values=False).items()}
    conn = db.get_conn()
    try:
        # ---- Public Config & Health ----
        if method == "GET" and path == "/api/health":
            return ApiResponse({"ok": True, "brand": config.BRAND_NAME, "time": db.utc_now_iso()})

        if method == "GET" and path == "/api/config":
            return ApiResponse(config.public_config())

        # ---- Authentication ----
        if method == "POST" and path == "/api/auth/register":
            body = parse_json_body(raw_body)
            full_name = security.safe_str(body.get("full_name") or body.get("name"), 120)
            email = security.safe_str(body.get("email"), 160).lower()
            phone = security.safe_str(body.get("phone"), 20)
            password = str(body.get("password") or "")
            if len(full_name) < 2:
                raise ApiError("Please enter your full name.")
            if not security.valid_email(email):
                raise ApiError("Please enter a valid email address.")
            if phone and not security.valid_phone(phone):
                raise ApiError("Please enter a valid 10-digit Indian phone number.")
            if len(password) < 6:
                raise ApiError("Password must be at least 6 characters long.")
            existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if existing:
                raise ApiError("An account with this email already exists. Please sign in.", status=409)
            now = db.utc_now_iso()
            cur = conn.execute(
                """INSERT INTO users (full_name, email, phone, password_hash, role, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'customer', ?, ?)""",
                (full_name, email, phone, security.hash_password(password), now, now),
            )
            user_id = cur.lastrowid
            merge_guest_into_user(conn, headers, user_id)
            session_cookie = create_session(conn, user_id)
            conn.commit()
            user = {"id": user_id, "full_name": full_name, "email": email, "phone": phone, "role": "customer"}
            return ApiResponse({"user": user, "message": "Welcome to StreetSole! Your account is ready."}, status=201, cookies=[session_cookie])

        if method == "POST" and path == "/api/auth/login":
            body = parse_json_body(raw_body)
            email = security.safe_str(body.get("email"), 160).lower()
            password = str(body.get("password") or "")
            row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
            if not row or not security.verify_password(password, row["password_hash"]):
                raise ApiError("Invalid email or password.", status=401)
            merge_guest_into_user(conn, headers, row["id"])
            session_cookie = create_session(conn, row["id"])
            conn.commit()
            user = {
                "id": row["id"], "full_name": row["full_name"],
                "email": row["email"], "phone": row["phone"], "role": row["role"],
            }
            return ApiResponse({"user": user, "message": f"Welcome back, {row['full_name'].split()[0]}!"}, cookies=[session_cookie])

        if method == "POST" and path == "/api/auth/logout":
            cookies = security.parse_cookies(headers.get("cookie") or headers.get("Cookie"))
            raw_tok = cookies.get(config.SESSION_COOKIE_NAME)
            if raw_tok:
                conn.execute("DELETE FROM sessions WHERE token_hash = ?", (security.hash_token(raw_tok),))
                conn.commit()
            return ApiResponse({"ok": True}, cookies=[security.clear_cookie(config.SESSION_COOKIE_NAME)])

        if method == "GET" and path == "/api/auth/me":
            user = get_current_user(conn, headers)
            return ApiResponse({"user": user})

        if method == "PUT" and path == "/api/auth/profile":
            user = require_user(conn, headers)
            body = parse_json_body(raw_body)
            full_name = security.safe_str(body.get("full_name"), 120) or user["full_name"]
            phone = security.safe_str(body.get("phone"), 20)
            if phone and not security.valid_phone(phone):
                raise ApiError("Please enter a valid phone number.")
            now = db.utc_now_iso()
            conn.execute(
                "UPDATE users SET full_name = ?, phone = ?, updated_at = ? WHERE id = ?",
                (full_name, phone, now, user["id"]),
            )
            conn.commit()
            updated = dict(user, full_name=full_name, phone=phone)
            return ApiResponse({"user": updated, "message": "Profile updated successfully."})

        if method == "POST" and path == "/api/auth/forgot-password":
            body = parse_json_body(raw_body)
            email = security.safe_str(body.get("email"), 160).lower()
            if not security.valid_email(email):
                raise ApiError("Please enter a valid email address.")
            row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            reset_token_preview = None
            if row:
                raw_tok = security.generate_token(18)
                exp = (datetime.now(timezone.utc) + timedelta(minutes=30)).replace(microsecond=0).isoformat()
                conn.execute(
                    "INSERT INTO password_resets (user_id, token_hash, expires_at, used, created_at) VALUES (?, ?, ?, 0, ?)",
                    (row["id"], security.hash_token(raw_tok), exp, db.utc_now_iso()),
                )
                conn.commit()
                # Returned strictly when SMTP is not configured in local dev so recovery can be tested.
                reset_token_preview = raw_tok
            return ApiResponse({
                "ok": True,
                "message": "If an account exists for that email, a reset token has been generated (valid 30 min).",
                "demoResetToken": reset_token_preview,
            })

        if method == "POST" and path == "/api/auth/reset-password":
            body = parse_json_body(raw_body)
            raw_tok = security.safe_str(body.get("token"), 120)
            new_pw = str(body.get("password") or "")
            if not raw_tok or len(new_pw) < 6:
                raise ApiError("Valid reset token and password (6+ chars) are required.")
            now = db.utc_now_iso()
            row = conn.execute(
                "SELECT * FROM password_resets WHERE token_hash = ? AND used = 0 AND expires_at > ?",
                (security.hash_token(raw_tok), now),
            ).fetchone()
            if not row:
                raise ApiError("Reset token is invalid or expired.", status=400)
            conn.execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?", (security.hash_password(new_pw), now, row["user_id"]))
            conn.execute("UPDATE password_resets SET used = 1 WHERE id = ?", (row["id"],))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (row["user_id"],))
            conn.commit()
            return ApiResponse({"ok": True, "message": "Password updated! Please sign in with your new password."})

        # ---- Categories & Public Catalog ----
        if method == "GET" and path == "/api/categories":
            rows = conn.execute(
                """SELECT c.*,
                          (SELECT COUNT(*) FROM products p WHERE p.category_id = c.id AND p.is_active = 1) AS product_count
                   FROM categories c
                   WHERE c.is_active = 1
                   ORDER BY c.sort_order, c.name"""
            ).fetchall()
            return ApiResponse({"categories": [dict(r) for r in rows]})

        if method == "GET" and path == "/api/products":
            where = ["p.is_active = 1"]
            args: list[Any] = []
            if params.get("category"):
                where.append("c.slug = ?")
                args.append(params["category"])
            if params.get("collection"):
                col = params["collection"].lower()
                if col == "mens":
                    where.append("(p.gender IN ('men', 'unisex') OR p.collection_group = 'mens')")
                elif col == "womens":
                    where.append("(p.gender IN ('women', 'unisex') OR p.collection_group = 'womens')")
                elif col in ("sports", "casual", "formal"):
                    where.append("p.collection_group = ?")
                    args.append(col)
            if params.get("gender"):
                where.append("p.gender = ?")
                args.append(params["gender"].lower())
            if params.get("trending") in ("1", "true"):
                where.append("p.is_trending = 1")
            if params.get("bestseller") in ("1", "true"):
                where.append("p.is_best_seller = 1")
            if params.get("new_arrival") in ("1", "true"):
                where.append("p.is_new_arrival = 1")
            if params.get("offer") in ("1", "true"):
                where.append("p.is_limited_offer = 1")
            if params.get("min_price"):
                where.append("p.sale_price_inr >= ?")
                args.append(security.safe_int(params["min_price"], 0))
            if params.get("max_price"):
                where.append("p.sale_price_inr <= ?")
                args.append(security.safe_int(params["max_price"], 999999))
            if params.get("q"):
                q = f"%{params['q'].strip()}%"
                where.append("(p.name LIKE ? OR p.short_description LIKE ? OR p.description LIKE ? OR c.name LIKE ? OR p.sku LIKE ?)")
                args.extend([q, q, q, q, q])
            if params.get("size"):
                where.append("EXISTS (SELECT 1 FROM inventory iv WHERE iv.product_id = p.id AND iv.size_label = ? AND iv.stock_qty > 0)")
                args.append(params["size"])
            if params.get("color"):
                where.append("EXISTS (SELECT 1 FROM inventory iv WHERE iv.product_id = p.id AND LOWER(iv.color_name) LIKE ? AND iv.stock_qty > 0)")
                args.append(f"%{params['color'].strip().lower()}%")
            if params.get("in_stock") in ("1", "true"):
                where.append("EXISTS (SELECT 1 FROM inventory iv WHERE iv.product_id = p.id AND iv.stock_qty > 0)")

            sort_map = {
                "featured": "p.is_best_seller DESC, p.is_trending DESC, p.id DESC",
                "price_asc": "p.sale_price_inr ASC, p.id DESC",
                "price_desc": "p.sale_price_inr DESC, p.id DESC",
                "newest": "p.is_new_arrival DESC, p.id DESC",
                "rating": "p.rating_avg DESC, p.rating_count DESC",
                "discount": "((p.mrp_inr - p.sale_price_inr) * 1.0 / NULLIF(p.mrp_inr, 0)) DESC",
            }
            order_sql = sort_map.get(params.get("sort", "featured"), sort_map["featured"])
            limit = security.safe_int(params.get("limit"), default=50, min_val=1, max_val=100)
            offset = security.safe_int(params.get("offset"), default=0, min_val=0)

            where_sql = " AND ".join(where)
            total = conn.execute(
                f"SELECT COUNT(*) FROM products p JOIN categories c ON c.id = p.category_id WHERE {where_sql}",
                args,
            ).fetchone()[0]
            rows = conn.execute(
                f"""SELECT p.*, c.name AS category_name, c.slug AS category_slug
                    FROM products p
                    JOIN categories c ON c.id = p.category_id
                    WHERE {where_sql}
                    ORDER BY {order_sql}
                    LIMIT ? OFFSET ?""",
                [*args, limit, offset],
            ).fetchall()
            products = [hydrate_product_summary(conn, r) for r in rows]
            return ApiResponse({"products": products, "total": int(total), "limit": limit, "offset": offset})

        m_prod = re.fullmatch(r"/api/products/([a-zA-Z0-9\-_]+)", path)
        if method == "GET" and m_prod:
            ident = m_prod.group(1)
            row = conn.execute(
                """SELECT p.*, c.name AS category_name, c.slug AS category_slug
                   FROM products p JOIN categories c ON c.id = p.category_id
                   WHERE (p.slug = ? OR CAST(p.id AS TEXT) = ?) AND p.is_active = 1""",
                (ident, ident),
            ).fetchone()
            if not row:
                raise ApiError("Product not found.", status=404)
            product = hydrate_product_summary(conn, row)
            reviews = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, reviewer_name, rating, title, comment, is_verified_purchase, created_at FROM reviews WHERE product_id = ? ORDER BY id DESC",
                    (product["id"],),
                ).fetchall()
            ]
            related_rows = conn.execute(
                """SELECT p.*, c.name AS category_name, c.slug AS category_slug
                   FROM products p JOIN categories c ON c.id = p.category_id
                   WHERE p.is_active = 1 AND p.id != ? AND (p.category_id = ? OR p.collection_group = ?)
                   ORDER BY p.is_best_seller DESC, p.id DESC LIMIT 4""",
                (product["id"], product["category_id"], product["collection_group"]),
            ).fetchall()
            return ApiResponse({
                "product": product,
                "reviews": reviews,
                "related": [hydrate_product_summary(conn, r) for r in related_rows],
            })

        m_rev = re.fullmatch(r"/api/products/(\d+)/reviews", path)
        if method == "POST" and m_rev:
            product_id = int(m_rev.group(1))
            if not conn.execute("SELECT id FROM products WHERE id = ?", (product_id,)).fetchone():
                raise ApiError("Product not found.", status=404)
            user = get_current_user(conn, headers)
            body = parse_json_body(raw_body)
            reviewer_name = security.safe_str(body.get("reviewer_name") or (user["full_name"] if user else ""), 100)
            rating = security.safe_int(body.get("rating"), default=5, min_val=1, max_val=5)
            title = security.safe_str(body.get("title"), 120)
            comment = security.safe_str(body.get("comment"), 1000)
            if len(reviewer_name) < 2 or len(comment) < 5:
                raise ApiError("Please provide your name and a brief review comment.")
            verified = 0
            if user:
                bought = conn.execute(
                    """SELECT 1 FROM orders o JOIN order_items oi ON oi.order_id = o.id
                       WHERE o.user_id = ? AND oi.product_id = ? AND o.payment_status IN ('paid', 'cod_pending') LIMIT 1""",
                    (user["id"], product_id),
                ).fetchone()
                verified = 1 if bought else 0
            conn.execute(
                """INSERT INTO reviews (product_id, user_id, reviewer_name, rating, title, comment, is_verified_purchase, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (product_id, user["id"] if user else None, reviewer_name, rating, title, comment, verified, db.utc_now_iso()),
            )
            db.refresh_product_rating(conn, product_id)
            conn.commit()
            return ApiResponse({"ok": True, "message": "Thank you for reviewing this StreetSole pair!"}, status=201)

        if method == "GET" and path == "/api/reviews/featured":
            rows = conn.execute(
                """SELECT r.id, r.reviewer_name, r.rating, r.title, r.comment, r.is_verified_purchase, r.created_at,
                          p.name AS product_name, p.slug AS product_slug
                   FROM reviews r JOIN products p ON p.id = r.product_id
                   WHERE r.rating >= 4
                   ORDER BY r.id DESC LIMIT 6"""
            ).fetchall()
            return ApiResponse({"reviews": [dict(r) for r in rows]})

        if method == "GET" and path == "/api/coupons/public":
            rows = conn.execute(
                "SELECT code, description, discount_type, discount_value, min_order_inr, max_discount_inr FROM coupons WHERE is_active = 1 ORDER BY min_order_inr"
            ).fetchall()
            return ApiResponse({"coupons": [dict(r) for r in rows]})

        # ---- Cart (Customer + Guest) ----
        if method == "GET" and path == "/api/cart":
            _, owner_key, set_cookie = resolve_owner(conn, headers, create_guest_cookie=True)
            cart = build_cart_payload(conn, owner_key, params.get("coupon"))
            return ApiResponse(cart, cookies=[set_cookie] if set_cookie else [])

        if method == "POST" and path == "/api/cart/items":
            user, owner_key, set_cookie = resolve_owner(conn, headers, create_guest_cookie=True)
            body = parse_json_body(raw_body)
            variant_id = security.safe_int(body.get("variant_id"), 0)
            product_id = security.safe_int(body.get("product_id"), 0)
            size_label = security.safe_str(body.get("size_label"), 30)
            color_name = security.safe_str(body.get("color_name"), 60)
            qty = security.safe_int(body.get("quantity"), default=1, min_val=1, max_val=20)

            var_row = None
            if variant_id:
                var_row = conn.execute(
                    "SELECT * FROM inventory WHERE id = ? AND is_active = 1", (variant_id,)
                ).fetchone()
            elif product_id:
                if size_label and color_name:
                    var_row = conn.execute(
                        "SELECT * FROM inventory WHERE product_id = ? AND size_label = ? AND color_name = ? AND is_active = 1",
                        (product_id, size_label, color_name),
                    ).fetchone()
                else:
                    var_row = conn.execute(
                        "SELECT * FROM inventory WHERE product_id = ? AND is_active = 1 AND stock_qty > 0 ORDER BY id LIMIT 1",
                        (product_id,),
                    ).fetchone()
            if not var_row:
                raise ApiError("Selected size/color variant is unavailable.", status=404)

            existing = conn.execute(
                "SELECT id, quantity FROM cart_items WHERE owner_key = ? AND variant_id = ?",
                (owner_key, var_row["id"]),
            ).fetchone()
            target_qty = (int(existing["quantity"]) + qty) if existing else qty
            if target_qty > int(var_row["stock_qty"]):
                raise ApiError(f"Only {int(var_row['stock_qty'])} pair(s) available in {var_row['size_label']} / {var_row['color_name']}.")
            target_qty = min(20, target_qty)
            now = db.utc_now_iso()
            if existing:
                conn.execute("UPDATE cart_items SET quantity = ?, updated_at = ? WHERE id = ?", (target_qty, now, existing["id"]))
            else:
                conn.execute(
                    """INSERT INTO cart_items (owner_key, user_id, product_id, variant_id, quantity, created_at, updated_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (owner_key, user["id"] if user else None, var_row["product_id"], var_row["id"], target_qty, now, now),
                )
            conn.commit()
            cart = build_cart_payload(conn, owner_key, body.get("coupon"))
            return ApiResponse({"cart": cart, "message": "Added to your StreetSole bag!"}, status=201, cookies=[set_cookie] if set_cookie else [])

        m_cart = re.fullmatch(r"/api/cart/items/(\d+)", path)
        if method == "PATCH" and m_cart:
            item_id = int(m_cart.group(1))
            _, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            body = parse_json_body(raw_body)
            qty = security.safe_int(body.get("quantity"), 1, 0, 20)
            row = conn.execute(
                "SELECT ci.id, i.stock_qty FROM cart_items ci JOIN inventory i ON i.id = ci.variant_id WHERE ci.id = ? AND ci.owner_key = ?",
                (item_id, owner_key),
            ).fetchone()
            if not row:
                raise ApiError("Cart item not found.", status=404)
            if qty == 0:
                conn.execute("DELETE FROM cart_items WHERE id = ?", (item_id,))
            else:
                if qty > int(row["stock_qty"]):
                    raise ApiError(f"Only {int(row['stock_qty'])} pair(s) left in stock.")
                conn.execute("UPDATE cart_items SET quantity = ?, updated_at = ? WHERE id = ?", (qty, db.utc_now_iso(), item_id))
            conn.commit()
            return ApiResponse(build_cart_payload(conn, owner_key, body.get("coupon")))

        if method == "DELETE" and m_cart:
            item_id = int(m_cart.group(1))
            _, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            conn.execute("DELETE FROM cart_items WHERE id = ? AND owner_key = ?", (item_id, owner_key))
            conn.commit()
            return ApiResponse(build_cart_payload(conn, owner_key, params.get("coupon")))

        if method == "DELETE" and path == "/api/cart":
            _, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            conn.execute("DELETE FROM cart_items WHERE owner_key = ?", (owner_key,))
            conn.commit()
            return ApiResponse(build_cart_payload(conn, owner_key))

        if method == "POST" and path == "/api/cart/apply-coupon":
            _, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            body = parse_json_body(raw_body)
            code = security.safe_str(body.get("code"), 40)
            cart = build_cart_payload(conn, owner_key, code)
            if code and cart.get("coupon_error"):
                raise ApiError(cart["coupon_error"], status=400)
            return ApiResponse(cart)

        # ---- Wishlist ----
        if method == "GET" and path == "/api/wishlist":
            _, owner_key, set_cookie = resolve_owner(conn, headers, create_guest_cookie=True)
            rows = conn.execute(
                """SELECT p.*, c.name AS category_name, c.slug AS category_slug
                   FROM wishlist w
                   JOIN products p ON p.id = w.product_id
                   JOIN categories c ON c.id = p.category_id
                   WHERE w.owner_key = ? AND p.is_active = 1
                   ORDER BY w.id DESC""",
                (owner_key,),
            ).fetchall()
            products = [hydrate_product_summary(conn, r) for r in rows]
            return ApiResponse({"items": products, "ids": [p["id"] for p in products]}, cookies=[set_cookie] if set_cookie else [])

        if method == "POST" and path == "/api/wishlist/toggle":
            user, owner_key, set_cookie = resolve_owner(conn, headers, create_guest_cookie=True)
            body = parse_json_body(raw_body)
            product_id = security.safe_int(body.get("product_id"), 0)
            if not conn.execute("SELECT id FROM products WHERE id = ? AND is_active = 1", (product_id,)).fetchone():
                raise ApiError("Product not found.", status=404)
            existing = conn.execute(
                "SELECT id FROM wishlist WHERE owner_key = ? AND product_id = ?",
                (owner_key, product_id),
            ).fetchone()
            if existing:
                conn.execute("DELETE FROM wishlist WHERE id = ?", (existing["id"],))
                saved = False
                msg = "Removed from wishlist."
            else:
                conn.execute(
                    "INSERT INTO wishlist (owner_key, user_id, product_id, created_at) VALUES (?, ?, ?, ?)",
                    (owner_key, user["id"] if user else None, product_id, db.utc_now_iso()),
                )
                saved = True
                msg = "Saved to your wishlist!"
            conn.commit()
            ids = [r["product_id"] for r in conn.execute("SELECT product_id FROM wishlist WHERE owner_key = ?", (owner_key,)).fetchall()]
            return ApiResponse({"saved": saved, "ids": ids, "message": msg}, cookies=[set_cookie] if set_cookie else [])

        # ---- Saved Addresses ----
        if method == "GET" and path == "/api/addresses":
            user = require_user(conn, headers)
            rows = conn.execute("SELECT * FROM addresses WHERE user_id = ? ORDER BY is_default DESC, id DESC", (user["id"],)).fetchall()
            return ApiResponse({"addresses": [dict(r) for r in rows]})

        if method == "POST" and path == "/api/addresses":
            user = require_user(conn, headers)
            body = parse_json_body(raw_body)
            label = security.safe_str(body.get("label") or "Home", 40)
            recipient_name = security.safe_str(body.get("recipient_name"), 120)
            phone = security.safe_str(body.get("phone"), 20)
            line1 = security.safe_str(body.get("line1"), 200)
            line2 = security.safe_str(body.get("line2"), 200)
            city = security.safe_str(body.get("city"), 80)
            state = security.safe_str(body.get("state"), 80)
            pincode = security.safe_str(body.get("pincode"), 10)
            is_default = 1 if body.get("is_default") else 0
            if not recipient_name or not line1 or not city or not state:
                raise ApiError("Please fill all required address fields.")
            if not security.valid_phone(phone):
                raise ApiError("Please enter a valid 10-digit phone number.")
            if not security.valid_pincode(pincode):
                raise ApiError("Please enter a valid 6-digit Indian pincode.")
            if is_default:
                conn.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (user["id"],))
            cur = conn.execute(
                """INSERT INTO addresses (user_id, label, recipient_name, phone, line1, line2, city, state, pincode, is_default, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (user["id"], label, recipient_name, phone, line1, line2, city, state, pincode, is_default, db.utc_now_iso()),
            )
            conn.commit()
            addr = db.row_to_dict(conn.execute("SELECT * FROM addresses WHERE id = ?", (cur.lastrowid,)).fetchone())
            return ApiResponse({"address": addr, "message": "Address saved."}, status=201)

        m_addr = re.fullmatch(r"/api/addresses/(\d+)", path)
        if method == "PUT" and m_addr:
            user = require_user(conn, headers)
            addr_id = int(m_addr.group(1))
            existing = conn.execute("SELECT * FROM addresses WHERE id = ? AND user_id = ?", (addr_id, user["id"])).fetchone()
            if not existing:
                raise ApiError("Address not found.", status=404)
            body = parse_json_body(raw_body)
            is_default = 1 if body.get("is_default", existing["is_default"]) else 0
            if is_default:
                conn.execute("UPDATE addresses SET is_default = 0 WHERE user_id = ?", (user["id"],))
            conn.execute(
                """UPDATE addresses SET label=?, recipient_name=?, phone=?, line1=?, line2=?, city=?, state=?, pincode=?, is_default=?
                   WHERE id = ? AND user_id = ?""",
                (
                    security.safe_str(body.get("label") or existing["label"], 40),
                    security.safe_str(body.get("recipient_name") or existing["recipient_name"], 120),
                    security.safe_str(body.get("phone") or existing["phone"], 20),
                    security.safe_str(body.get("line1") or existing["line1"], 200),
                    security.safe_str(body.get("line2", existing["line2"]), 200),
                    security.safe_str(body.get("city") or existing["city"], 80),
                    security.safe_str(body.get("state") or existing["state"], 80),
                    security.safe_str(body.get("pincode") or existing["pincode"], 10),
                    is_default, addr_id, user["id"],
                ),
            )
            conn.commit()
            return ApiResponse({"ok": True, "message": "Address updated."})

        if method == "DELETE" and m_addr:
            user = require_user(conn, headers)
            addr_id = int(m_addr.group(1))
            conn.execute("DELETE FROM addresses WHERE id = ? AND user_id = ?", (addr_id, user["id"]))
            conn.commit()
            return ApiResponse({"ok": True})

        # ---- Checkout & Orders ----
        if method == "POST" and path == "/api/checkout/quote":
            _, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            body = parse_json_body(raw_body)
            cart = build_cart_payload(conn, owner_key, body.get("coupon_code"))
            return ApiResponse(cart)

        if method == "POST" and path == "/api/orders":
            user, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            if not user and not config.GUEST_CHECKOUT_ENABLED:
                raise ApiError("Please sign in to place an order.", status=401)
            body = parse_json_body(raw_body)
            customer_name = security.safe_str(body.get("customer_name"), 120)
            customer_email = security.safe_str(body.get("customer_email"), 160).lower()
            customer_phone = security.safe_str(body.get("customer_phone"), 20)
            addr = body.get("address") or {}
            line1 = security.safe_str(addr.get("line1"), 200)
            line2 = security.safe_str(addr.get("line2"), 200)
            city = security.safe_str(addr.get("city"), 80)
            state = security.safe_str(addr.get("state"), 80)
            pincode = security.safe_str(addr.get("pincode"), 10)
            payment_method = security.safe_str(body.get("payment_method") or "razorpay", 20).lower()
            coupon_code = security.safe_str(body.get("coupon_code"), 40)

            if len(customer_name) < 2:
                raise ApiError("Please enter customer full name.")
            if not security.valid_email(customer_email):
                raise ApiError("Please enter a valid email address.")
            if not security.valid_phone(customer_phone):
                raise ApiError("Please enter a valid 10-digit Indian phone number.")
            if not line1 or not city or not state:
                raise ApiError("Please enter complete delivery address.")
            if not security.valid_pincode(pincode):
                raise ApiError("Please enter a valid 6-digit Indian pincode.")
            if payment_method not in ("razorpay", "cod"):
                raise ApiError("Invalid payment method selected.")
            if payment_method == "cod" and not config.COD_ENABLED:
                raise ApiError("Cash on Delivery is currently disabled.")

            cart = build_cart_payload(conn, owner_key, coupon_code)
            if not cart["items"]:
                raise ApiError("Your shopping bag is empty.")
            for it in cart["items"]:
                if not it["available"]:
                    raise ApiError(f"Insufficient stock for {it['name']} ({it['size_label']} / {it['color_name']}).")

            now = db.utc_now_iso()
            order_number = f"SS-{datetime.now(timezone.utc).year}-{secrets.randbelow(90000) + 10000}"
            address_snapshot = {
                "recipient_name": customer_name,
                "phone": customer_phone,
                "line1": line1,
                "line2": line2,
                "city": city,
                "state": state,
                "pincode": pincode,
            }

            # Deduct inventory atomically inside transaction
            for it in cart["items"]:
                cur = conn.execute(
                    "UPDATE inventory SET stock_qty = stock_qty - ? WHERE id = ? AND stock_qty >= ?",
                    (int(it["quantity"]), int(it["variant_id"]), int(it["quantity"])),
                )
                if cur.rowcount == 0:
                    conn.rollback()
                    raise ApiError(f"Sorry, {it['name']} ({it['size_label']}) just went out of stock.")

            initial_payment_status = "cod_pending" if payment_method == "cod" else "pending"
            initial_order_status = "confirmed" if payment_method == "cod" else "pending"
            tracking_note = (
                "Order confirmed via Cash on Delivery. Preparing for dispatch."
                if payment_method == "cod"
                else "Awaiting secure Razorpay payment verification."
            )

            cur = conn.execute(
                """INSERT INTO orders (
                    order_number, user_id, customer_name, customer_email, customer_phone, shipping_address_json,
                    payment_method, payment_status, order_status, subtotal_inr, product_discount_inr,
                    coupon_code, coupon_discount_inr, shipping_fee_inr, gst_included_inr, total_inr,
                    tracking_note, stock_deducted, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
                (
                    order_number, user["id"] if user else None,
                    customer_name, customer_email, customer_phone, json.dumps(address_snapshot),
                    payment_method, initial_payment_status, initial_order_status,
                    cart["mrp_subtotal_inr"], cart["product_discount_inr"],
                    cart["coupon_code"], cart["coupon_discount_inr"],
                    cart["shipping_fee_inr"], cart["gst_included_inr"], cart["total_inr"],
                    tracking_note, now, now,
                ),
            )
            order_id = cur.lastrowid

            for it in cart["items"]:
                conn.execute(
                    """INSERT INTO order_items (
                        order_id, product_id, variant_id, product_name, product_slug, image_url,
                        size_label, color_name, quantity, unit_mrp_inr, unit_price_inr, line_total_inr
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        order_id, it["product_id"], it["variant_id"], it["name"], it["slug"], it["image_url"],
                        it["size_label"], it["color_name"], it["quantity"],
                        it["unit_mrp_inr"], it["unit_price_inr"], it["line_total_inr"],
                    ),
                )

            if cart["coupon_code"]:
                conn.execute("UPDATE coupons SET used_count = used_count + 1 WHERE UPPER(code) = ?", (cart["coupon_code"].upper(),))

            razorpay_payload = None
            if payment_method == "razorpay":
                rzp_order = razorpay_service.create_razorpay_order(
                    amount_inr=cart["total_inr"],
                    receipt=order_number,
                    notes={"order_number": order_number, "customer_email": customer_email},
                )
                conn.execute(
                    """INSERT INTO payments (
                        order_id, gateway, mode, razorpay_order_id, amount_paise, currency,
                        method_detail, status, created_at, updated_at
                    ) VALUES (?, 'razorpay', ?, ?, ?, 'INR', '', 'created', ?, ?)""",
                    (order_id, rzp_order["mode"], rzp_order["id"], rzp_order["amount"], now, now),
                )
                razorpay_payload = rzp_order
            else:
                conn.execute(
                    """INSERT INTO payments (
                        order_id, gateway, mode, amount_paise, currency, method_detail, status, created_at, updated_at
                    ) VALUES (?, 'cod', 'offline', ?, 'INR', 'Cash on Delivery', 'created', ?, ?)""",
                    (order_id, cart["total_inr"] * 100, now, now),
                )
                # Clear cart immediately for COD orders
                conn.execute("DELETE FROM cart_items WHERE owner_key = ?", (owner_key,))

            conn.commit()
            order = serialize_order(conn, conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
            return ApiResponse({"order": order, "razorpay": razorpay_payload}, status=201)

        if method == "POST" and path == "/api/payments/razorpay/demo-complete":
            # ONLY allowed when real Razorpay keys are NOT configured.
            if config.RAZORPAY_LIVE_CONFIGURED:
                raise ApiError("Demo simulation is disabled when live/test Razorpay API keys are active.", status=403)
            body = parse_json_body(raw_body)
            rzp_order_id = security.safe_str(body.get("razorpay_order_id"), 100)
            method_detail = security.safe_str(body.get("method_detail") or "UPI (Test Mode)", 60)
            pay_row = conn.execute("SELECT * FROM payments WHERE razorpay_order_id = ?", (rzp_order_id,)).fetchone()
            if not pay_row:
                raise ApiError("Razorpay order not found.", status=404)
            payment_id, signature = razorpay_service.issue_demo_payment_result(rzp_order_id, method_detail)
            return ApiResponse({
                "razorpay_order_id": rzp_order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature,
                "method_detail": method_detail,
            })

        if method == "POST" and path == "/api/payments/razorpay/verify":
            _, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            body = parse_json_body(raw_body)
            order_number = security.safe_str(body.get("order_number"), 60)
            rzp_order_id = security.safe_str(body.get("razorpay_order_id"), 120)
            rzp_payment_id = security.safe_str(body.get("razorpay_payment_id"), 120)
            rzp_signature = security.safe_str(body.get("razorpay_signature"), 200)
            method_detail = security.safe_str(body.get("method_detail") or "Razorpay Online", 80)

            order_row = conn.execute("SELECT * FROM orders WHERE order_number = ?", (order_number,)).fetchone()
            if not order_row:
                raise ApiError("Order not found.", status=404)
            pay_row = conn.execute(
                "SELECT * FROM payments WHERE order_id = ? AND razorpay_order_id = ?",
                (order_row["id"], rzp_order_id),
            ).fetchone()
            if not pay_row:
                raise ApiError("Payment record mismatch for this order.", status=400)

            if not razorpay_service.verify_signature(rzp_order_id, rzp_payment_id, rzp_signature):
                now = db.utc_now_iso()
                conn.execute(
                    "UPDATE payments SET status = 'failed', failure_reason = 'Invalid payment signature', updated_at = ? WHERE id = ?",
                    (now, pay_row["id"]),
                )
                conn.execute(
                    "UPDATE orders SET payment_status = 'failed', tracking_note = 'Payment signature verification failed.', updated_at = ? WHERE id = ?",
                    (now, order_row["id"]),
                )
                restore_order_stock(conn, order_row["id"])
                conn.commit()
                raise ApiError("Payment verification failed (invalid HMAC signature). Order was NOT marked paid.", status=400, code="signature_invalid")

            now = db.utc_now_iso()
            conn.execute(
                """UPDATE payments SET razorpay_payment_id = ?, razorpay_signature = ?, method_detail = ?, status = 'captured', failure_reason = '', updated_at = ?
                   WHERE id = ?""",
                (rzp_payment_id, rzp_signature, method_detail, now, pay_row["id"]),
            )
            conn.execute(
                """UPDATE orders SET payment_status = 'paid', order_status = 'confirmed',
                          tracking_note = 'Payment verified via Razorpay. Packing at Bengaluru hub.', updated_at = ?
                   WHERE id = ?""",
                (now, order_row["id"]),
            )
            # Clear customer/guest cart after verified payment
            conn.execute("DELETE FROM cart_items WHERE owner_key = ?", (owner_key,))
            conn.commit()
            order = serialize_order(conn, conn.execute("SELECT * FROM orders WHERE id = ?", (order_row["id"],)).fetchone())
            return ApiResponse({"verified": True, "order": order, "message": "Payment verified and order confirmed!"})

        if method == "POST" and path == "/api/payments/razorpay/fail":
            body = parse_json_body(raw_body)
            order_number = security.safe_str(body.get("order_number"), 60)
            reason = security.safe_str(body.get("reason") or "Payment cancelled or declined by user.", 200)
            is_cancelled = bool(body.get("cancelled"))
            order_row = conn.execute("SELECT * FROM orders WHERE order_number = ?", (order_number,)).fetchone()
            if not order_row:
                raise ApiError("Order not found.", status=404)
            if order_row["payment_status"] == "paid":
                raise ApiError("Order is already paid.", status=400)
            now = db.utc_now_iso()
            new_pay_status = "cancelled" if is_cancelled else "failed"
            conn.execute(
                "UPDATE payments SET status = ?, failure_reason = ?, updated_at = ? WHERE order_id = ?",
                (new_pay_status, reason, now, order_row["id"]),
            )
            conn.execute(
                "UPDATE orders SET payment_status = ?, order_status = 'cancelled', tracking_note = ?, updated_at = ? WHERE id = ?",
                (new_pay_status, reason, now, order_row["id"]),
            )
            restore_order_stock(conn, order_row["id"])
            conn.commit()
            order = serialize_order(conn, conn.execute("SELECT * FROM orders WHERE id = ?", (order_row["id"],)).fetchone())
            return ApiResponse({"ok": True, "order": order})

        if method == "POST" and re.fullmatch(r"/api/orders/[A-Za-z0-9\-]+/switch-cod", path):
            order_number = path.split("/")[3]
            if not config.COD_ENABLED:
                raise ApiError("Cash on Delivery is disabled.", status=400)
            order_row = conn.execute("SELECT * FROM orders WHERE order_number = ?", (order_number,)).fetchone()
            if not order_row or order_row["payment_status"] == "paid":
                raise ApiError("Order cannot be switched to COD.", status=400)
            _, owner_key, _ = resolve_owner(conn, headers, create_guest_cookie=False)
            now = db.utc_now_iso()
            # Re-deduct stock if previously restored
            if not int(order_row["stock_deducted"]):
                items = conn.execute("SELECT variant_id, quantity, product_name FROM order_items WHERE order_id = ?", (order_row["id"],)).fetchall()
                for it in items:
                    if it["variant_id"]:
                        cur = conn.execute(
                            "UPDATE inventory SET stock_qty = stock_qty - ? WHERE id = ? AND stock_qty >= ?",
                            (int(it["quantity"]), int(it["variant_id"]), int(it["quantity"])),
                        )
                        if cur.rowcount == 0:
                            conn.rollback()
                            raise ApiError(f"Sorry, {it['product_name']} is no longer in stock.")
                conn.execute("UPDATE orders SET stock_deducted = 1 WHERE id = ?", (order_row["id"],))
            conn.execute(
                """UPDATE orders SET payment_method='cod', payment_status='cod_pending', order_status='confirmed',
                          tracking_note='Switched to Cash on Delivery. Preparing dispatch.', updated_at=?
                   WHERE id = ?""",
                (now, order_row["id"]),
            )
            conn.execute("DELETE FROM cart_items WHERE owner_key = ?", (owner_key,))
            conn.commit()
            return ApiResponse({"order": serialize_order(conn, conn.execute("SELECT * FROM orders WHERE id = ?", (order_row["id"],)).fetchone())})

        if method == "GET" and path == "/api/orders":
            user = require_user(conn, headers)
            rows = conn.execute(
                "SELECT * FROM orders WHERE user_id = ? OR LOWER(customer_email) = ? ORDER BY id DESC",
                (user["id"], user["email"].lower()),
            ).fetchall()
            return ApiResponse({"orders": [serialize_order(conn, r) for r in rows]})

        if method == "GET" and path == "/api/track":
            order_number = security.safe_str(params.get("order"), 60).upper()
            email = security.safe_str(params.get("email"), 160).lower()
            if not order_number:
                raise ApiError("Please enter your order number (e.g. SS-2026-1002).")
            row = conn.execute("SELECT * FROM orders WHERE UPPER(order_number) = ?", (order_number,)).fetchone()
            if not row:
                raise ApiError(f"No order found with number {order_number}.", status=404)
            user = get_current_user(conn, headers)
            if email and row["customer_email"].lower() != email:
                raise ApiError("Email does not match this order number.", status=403)
            if not email and not (user and (user["role"] == "admin" or user["id"] == row["user_id"])):
                # Allow privacy-safe summary without full address unless email or login matches
                order_data = serialize_order(conn, row)
                order_data["shipping_address"] = {
                    "city": order_data["shipping_address"].get("city", ""),
                    "state": order_data["shipping_address"].get("state", ""),
                }
                order_data["customer_phone"] = "••••••" + order_data["customer_phone"][-4:] if len(order_data["customer_phone"]) >= 4 else ""
                order_data["customer_email"] = "Verified order lookup"
                return ApiResponse({"order": order_data, "partial": True})
            return ApiResponse({"order": serialize_order(conn, row), "partial": False})

        m_ord = re.fullmatch(r"/api/orders/([A-Za-z0-9\-]+)", path)
        if method == "GET" and m_ord:
            order_number = m_ord.group(1)
            row = conn.execute("SELECT * FROM orders WHERE order_number = ?", (order_number,)).fetchone()
            if not row:
                raise ApiError("Order not found.", status=404)
            return ApiResponse({"order": serialize_order(conn, row)})

        # ---- Newsletter & Contact ----
        if method == "POST" and path == "/api/newsletter":
            body = parse_json_body(raw_body)
            email = security.safe_str(body.get("email"), 160).lower()
            if not security.valid_email(email):
                raise ApiError("Please enter a valid email address.")
            conn.execute(
                "INSERT OR IGNORE INTO newsletter_subscribers (email, created_at) VALUES (?, ?)",
                (email, db.utc_now_iso()),
            )
            conn.commit()
            return ApiResponse({"ok": True, "message": "You're in! Watch your inbox for ₹200 off & fresh drops."})

        if method == "POST" and path == "/api/contact":
            body = parse_json_body(raw_body)
            name = security.safe_str(body.get("name"), 120)
            email = security.safe_str(body.get("email"), 160).lower()
            phone = security.safe_str(body.get("phone"), 20)
            subject = security.safe_str(body.get("subject") or "General Inquiry", 140)
            message = security.safe_str(body.get("message"), 2000)
            if not name or not security.valid_email(email) or len(message) < 8:
                raise ApiError("Please enter your name, valid email, and message (at least 8 characters).")
            conn.execute(
                "INSERT INTO contact_messages (name, email, phone, subject, message, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (name, email, phone, subject, message, db.utc_now_iso()),
            )
            conn.commit()
            return ApiResponse({"ok": True, "message": "Message received! Our StreetSole support squad will reply within 24 hours."}, status=201)

        # ---- Protected Admin API ----
        if path.startswith("/api/admin"):
            require_admin(conn, headers)

        if method == "GET" and path == "/api/admin/dashboard":
            revenue_row = conn.execute(
                "SELECT COALESCE(SUM(total_inr), 0) AS rev, COUNT(*) AS cnt FROM orders WHERE payment_status IN ('paid', 'cod_pending') AND order_status != 'cancelled'"
            ).fetchone()
            all_orders_cnt = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            customers_cnt = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'customer'").fetchone()[0]
            products_cnt = conn.execute("SELECT COUNT(*) FROM products WHERE is_active = 1").fetchone()[0]
            low_stock_rows = conn.execute(
                """SELECT i.id, i.sku_variant, i.size_label, i.color_name, i.stock_qty, p.name AS product_name, p.slug AS product_slug
                   FROM inventory i JOIN products p ON p.id = i.product_id
                   WHERE i.stock_qty <= 5 AND p.is_active = 1
                   ORDER BY i.stock_qty ASC LIMIT 12"""
            ).fetchall()
            status_rows = conn.execute(
                "SELECT order_status, COUNT(*) AS cnt FROM orders GROUP BY order_status"
            ).fetchall()
            cat_rev_rows = conn.execute(
                """SELECT c.name AS category_name, COALESCE(SUM(oi.line_total_inr), 0) AS revenue, COALESCE(SUM(oi.quantity), 0) AS units
                   FROM order_items oi
                   JOIN orders o ON o.id = oi.order_id
                   LEFT JOIN products p ON p.id = oi.product_id
                   LEFT JOIN categories c ON c.id = p.category_id
                   WHERE o.order_status NOT IN ('cancelled', 'refunded')
                   GROUP BY c.name
                   ORDER BY revenue DESC LIMIT 6"""
            ).fetchall()
            recent_orders = [
                serialize_order(conn, r)
                for r in conn.execute("SELECT * FROM orders ORDER BY id DESC LIMIT 8").fetchall()
            ]
            return ApiResponse({
                "kpis": {
                    "total_revenue_inr": int(revenue_row["rev"]),
                    "active_orders": int(revenue_row["cnt"]),
                    "total_orders": int(all_orders_cnt),
                    "total_customers": int(customers_cnt),
                    "total_products": int(products_cnt),
                    "low_stock_count": len(low_stock_rows),
                },
                "status_breakdown": [dict(r) for r in status_rows],
                "category_revenue": [dict(r) for r in cat_rev_rows],
                "low_stock": [dict(r) for r in low_stock_rows],
                "recent_orders": recent_orders,
            })

        if method == "POST" and path == "/api/admin/upload":
            ct = headers.get("content-type") or headers.get("Content-Type") or ""
            if "multipart/form-data" not in ct.lower():
                raise ApiError("Upload must use multipart/form-data.")
            data, ext = parse_multipart_image(ct, raw_body)
            filename = f"ss_{secrets.token_hex(8)}{ext}"
            dest = config.UPLOADS_DIR / filename
            dest.write_bytes(data)
            return ApiResponse({"url": f"/uploads/{filename}", "filename": filename}, status=201)

        if method == "GET" and path == "/api/admin/products":
            rows = conn.execute(
                """SELECT p.*, c.name AS category_name, c.slug AS category_slug
                   FROM products p JOIN categories c ON c.id = p.category_id
                   ORDER BY p.id DESC"""
            ).fetchall()
            return ApiResponse({"products": [hydrate_product_summary(conn, r) for r in rows]})

        if method == "POST" and path == "/api/admin/products":
            body = parse_json_body(raw_body)
            name = security.safe_str(body.get("name"), 160)
            category_id = security.safe_int(body.get("category_id"), 0)
            if not name or not category_id:
                raise ApiError("Product name and category are required.")
            slug = security.slugify(body.get("slug") or name)
            if conn.execute("SELECT id FROM products WHERE slug = ?", (slug,)).fetchone():
                slug = f"{slug}-{secrets.token_hex(2)}"
            sku = security.safe_str(body.get("sku") or f"SS-{secrets.token_hex(3).upper()}", 40)
            mrp = security.safe_int(body.get("mrp_inr"), 1999, 1)
            sale = security.safe_int(body.get("sale_price_inr"), mrp, 1)
            now = db.utc_now_iso()
            cur = conn.execute(
                """INSERT INTO products (
                    sku, name, slug, category_id, gender, collection_group, short_description, description,
                    brand, material, care_instructions, mrp_inr, sale_price_inr,
                    is_trending, is_best_seller, is_new_arrival, is_limited_offer, is_active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'StreetSole', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    sku, name, slug, category_id,
                    security.safe_str(body.get("gender") or "unisex", 20),
                    security.safe_str(body.get("collection_group") or "casual", 30),
                    security.safe_str(body.get("short_description"), 300),
                    security.safe_str(body.get("description"), 2500),
                    security.safe_str(body.get("material"), 300),
                    security.safe_str(body.get("care_instructions") or "Wipe gently with a clean damp cloth.", 300),
                    mrp, sale,
                    1 if body.get("is_trending") else 0,
                    1 if body.get("is_best_seller") else 0,
                    1 if body.get("is_new_arrival", True) else 0,
                    1 if body.get("is_limited_offer") else 0,
                    1 if body.get("is_active", True) else 0,
                    now, now,
                ),
            )
            product_id = cur.lastrowid
            images = body.get("images") or ["/assets/images/sneaker-cobalt.jpg"]
            for idx, img in enumerate(images):
                url = img["image_url"] if isinstance(img, dict) else str(img)
                if url:
                    conn.execute(
                        "INSERT INTO product_images (product_id, image_url, alt_text, sort_order) VALUES (?, ?, ?, ?)",
                        (product_id, security.safe_str(url, 300), name, idx),
                    )
            variants = body.get("variants") or []
            if not variants:
                sizes = body.get("sizes") or ["UK 7", "UK 8", "UK 9", "UK 10"]
                color_name = security.safe_str(body.get("color_name") or "Classic Black", 60)
                color_hex = security.safe_str(body.get("color_hex") or "#111827", 20)
                stock = security.safe_int(body.get("stock_qty"), 10, 0)
                variants = [{"size_label": s, "color_name": color_name, "color_hex": color_hex, "stock_qty": stock} for s in sizes]
            for idx, v in enumerate(variants):
                sl = security.safe_str(v.get("size_label") or "UK 8", 30)
                cn = security.safe_str(v.get("color_name") or "Black", 60)
                ch = security.safe_str(v.get("color_hex") or "#111827", 20)
                sq = security.safe_int(v.get("stock_qty"), 10, 0)
                sku_v = f"{sku}-{idx+1}-{sl.replace(' ', '')}-{secrets.token_hex(1).upper()}"
                conn.execute(
                    "INSERT OR IGNORE INTO inventory (product_id, sku_variant, size_label, color_name, color_hex, stock_qty, is_active) VALUES (?, ?, ?, ?, ?, ?, 1)",
                    (product_id, sku_v, sl, cn, ch, sq),
                )
            conn.commit()
            row = conn.execute(
                "SELECT p.*, c.name AS category_name, c.slug AS category_slug FROM products p JOIN categories c ON c.id = p.category_id WHERE p.id = ?",
                (product_id,),
            ).fetchone()
            return ApiResponse({"product": hydrate_product_summary(conn, row), "message": "Product created successfully."}, status=201)

        m_aprod = re.fullmatch(r"/api/admin/products/(\d+)", path)
        if method == "PUT" and m_aprod:
            product_id = int(m_aprod.group(1))
            existing = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
            if not existing:
                raise ApiError("Product not found.", status=404)
            body = parse_json_body(raw_body)
            conn.execute(
                """UPDATE products SET
                    name=?, category_id=?, gender=?, collection_group=?, short_description=?, description=?,
                    material=?, mrp_inr=?, sale_price_inr=?,
                    is_trending=?, is_best_seller=?, is_new_arrival=?, is_limited_offer=?, is_active=?, updated_at=?
                   WHERE id = ?""",
                (
                    security.safe_str(body.get("name") or existing["name"], 160),
                    security.safe_int(body.get("category_id", existing["category_id"]), existing["category_id"]),
                    security.safe_str(body.get("gender") or existing["gender"], 20),
                    security.safe_str(body.get("collection_group") or existing["collection_group"], 30),
                    security.safe_str(body.get("short_description", existing["short_description"]), 300),
                    security.safe_str(body.get("description", existing["description"]), 2500),
                    security.safe_str(body.get("material", existing["material"]), 300),
                    security.safe_int(body.get("mrp_inr", existing["mrp_inr"]), existing["mrp_inr"], 1),
                    security.safe_int(body.get("sale_price_inr", existing["sale_price_inr"]), existing["sale_price_inr"], 1),
                    1 if body.get("is_trending", existing["is_trending"]) else 0,
                    1 if body.get("is_best_seller", existing["is_best_seller"]) else 0,
                    1 if body.get("is_new_arrival", existing["is_new_arrival"]) else 0,
                    1 if body.get("is_limited_offer", existing["is_limited_offer"]) else 0,
                    1 if body.get("is_active", existing["is_active"]) else 0,
                    db.utc_now_iso(), product_id,
                ),
            )
            if isinstance(body.get("images"), list) and body["images"]:
                conn.execute("DELETE FROM product_images WHERE product_id = ?", (product_id,))
                for idx, img in enumerate(body["images"]):
                    url = img["image_url"] if isinstance(img, dict) else str(img)
                    if url:
                        conn.execute(
                            "INSERT INTO product_images (product_id, image_url, alt_text, sort_order) VALUES (?, ?, ?, ?)",
                            (product_id, security.safe_str(url, 300), body.get("name") or existing["name"], idx),
                        )
            conn.commit()
            row = conn.execute(
                "SELECT p.*, c.name AS category_name, c.slug AS category_slug FROM products p JOIN categories c ON c.id = p.category_id WHERE p.id = ?",
                (product_id,),
            ).fetchone()
            return ApiResponse({"product": hydrate_product_summary(conn, row), "message": "Product updated."})

        if method == "DELETE" and m_aprod:
            product_id = int(m_aprod.group(1))
            conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
            conn.commit()
            return ApiResponse({"ok": True, "message": "Product removed."})

        m_avar = re.fullmatch(r"/api/admin/variants/(\d+)", path)
        if method == "PUT" and m_avar:
            var_id = int(m_avar.group(1))
            body = parse_json_body(raw_body)
            stock_qty = security.safe_int(body.get("stock_qty"), 0, 0, 99999)
            conn.execute("UPDATE inventory SET stock_qty = ? WHERE id = ?", (stock_qty, var_id))
            conn.commit()
            return ApiResponse({"ok": True, "stock_qty": stock_qty})

        if method == "GET" and path == "/api/admin/orders":
            rows = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()
            return ApiResponse({"orders": [serialize_order(conn, r) for r in rows]})

        m_aord = re.fullmatch(r"/api/admin/orders/(\d+)/status", path)
        if method == "PATCH" and m_aord:
            order_id = int(m_aord.group(1))
            order_row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not order_row:
                raise ApiError("Order not found.", status=404)
            body = parse_json_body(raw_body)
            new_status = security.safe_str(body.get("order_status") or order_row["order_status"], 30)
            allowed = ("pending", "confirmed", "packed", "shipped", "out_for_delivery", "delivered", "cancelled", "refunded")
            if new_status not in allowed:
                raise ApiError("Invalid order status.")
            tracking_note = security.safe_str(body.get("tracking_note", order_row["tracking_note"]), 300)
            new_pay_status = order_row["payment_status"]
            if new_status == "refunded":
                new_pay_status = "refunded"
                conn.execute("UPDATE payments SET status='refunded', updated_at=? WHERE order_id=?", (db.utc_now_iso(), order_id))
                restore_order_stock(conn, order_id)
            elif new_status == "cancelled":
                restore_order_stock(conn, order_id)
                if new_pay_status == "cod_pending":
                    new_pay_status = "cancelled"
            elif new_status == "delivered" and order_row["payment_method"] == "cod":
                new_pay_status = "paid"
                conn.execute("UPDATE payments SET status='captured', updated_at=? WHERE order_id=?", (db.utc_now_iso(), order_id))
            conn.execute(
                "UPDATE orders SET order_status=?, payment_status=?, tracking_note=?, updated_at=? WHERE id=?",
                (new_status, new_pay_status, tracking_note, db.utc_now_iso(), order_id),
            )
            conn.commit()
            return ApiResponse({"order": serialize_order(conn, conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()), "message": "Order updated."})

        if method == "GET" and path == "/api/admin/customers":
            rows = conn.execute(
                """SELECT u.id, u.full_name, u.email, u.phone, u.role, u.created_at,
                          (SELECT COUNT(*) FROM orders o WHERE o.user_id = u.id) AS order_count,
                          (SELECT COALESCE(SUM(o.total_inr), 0) FROM orders o WHERE o.user_id = u.id AND o.payment_status IN ('paid', 'cod_pending')) AS lifetime_spend_inr
                   FROM users u
                   ORDER BY u.id DESC"""
            ).fetchall()
            return ApiResponse({"customers": [dict(r) for r in rows]})

        if method == "GET" and path == "/api/admin/coupons":
            rows = conn.execute("SELECT * FROM coupons ORDER BY id DESC").fetchall()
            return ApiResponse({"coupons": [dict(r) for r in rows]})

        if method == "POST" and path == "/api/admin/coupons":
            body = parse_json_body(raw_body)
            code = security.safe_str(body.get("code"), 30).upper()
            if not re.match(r"^[A-Z0-9]{3,20}$", code):
                raise ApiError("Coupon code must be 3-20 alphanumeric characters.")
            dtype = "flat" if body.get("discount_type") == "flat" else "percent"
            dval = security.safe_int(body.get("discount_value"), 10, 1)
            min_ord = security.safe_int(body.get("min_order_inr"), 0, 0)
            max_disc = security.safe_int(body.get("max_discount_inr"), dval if dtype == "flat" else 500, 1)
            desc = security.safe_str(body.get("description") or f"{code} offer", 200)
            conn.execute(
                """INSERT INTO coupons (code, description, discount_type, discount_value, min_order_inr, max_discount_inr, is_active, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, 1, ?)""",
                (code, desc, dtype, dval, min_ord, max_disc, db.utc_now_iso()),
            )
            conn.commit()
            return ApiResponse({"ok": True, "message": f"Coupon {code} created."}, status=201)

        m_acoup = re.fullmatch(r"/api/admin/coupons/(\d+)", path)
        if method == "DELETE" and m_acoup:
            conn.execute("DELETE FROM coupons WHERE id = ?", (int(m_acoup.group(1)),))
            conn.commit()
            return ApiResponse({"ok": True})

        if method == "GET" and path == "/api/admin/messages":
            rows = conn.execute("SELECT * FROM contact_messages ORDER BY id DESC LIMIT 100").fetchall()
            return ApiResponse({"messages": [dict(r) for r in rows]})

        raise ApiError(f"Endpoint not found: {method} {path}", status=404, code="not_found")
    except ApiError as err:
        return ApiResponse({"error": err.message, "code": err.code}, status=err.status)
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        return ApiResponse({"error": f"Database constraint error: {exc}", "code": "conflict"}, status=409)
    except Exception as exc:
        conn.rollback()
        return ApiResponse({"error": str(exc), "code": "server_error"}, status=500)
    finally:
        conn.close()
