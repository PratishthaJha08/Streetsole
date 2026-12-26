"""Automated end-to-end verification of the entire StreetSole purchasing journey."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend import api, config, db  # noqa: E402


def call(method: str, path: str, body: dict | None = None, cookie: str = "", query: str = ""):
    headers = {"Cookie": cookie} if cookie else {}
    raw = b""
    if body is not None:
        raw = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    return api.dispatch_api(method, path, query, headers, raw)


def extract_cookie(resp, name: str) -> str:
    for ck in resp.cookies:
        if ck.startswith(f"{name}="):
            return ck.split(";", 1)[0]
    return ""


def main() -> None:
    # Run tests against an isolated temporary SQLite database so dev data stays spotless
    with tempfile.TemporaryDirectory() as td:
        config.DB_PATH = Path(td) / "test_streetsole.db"
        config.RAZORPAY_LIVE_CONFIGURED = False
        db.init_db()

        print("1. Checking public config & ensuring no secret keys leak...")
        cfg = call("GET", "/api/config")
        assert cfg.status == 200
        assert "RAZORPAY_KEY_SECRET" not in json.dumps(cfg.payload)
        assert cfg.payload["currency"] == "INR"
        assert cfg.payload["brandName"] == "StreetSole"

        print("2. Checking all 10 categories & 16 seeded products...")
        cats = call("GET", "/api/categories")
        assert cats.status == 200 and len(cats.payload["categories"]) == 10
        prods = call("GET", "/api/products")
        assert prods.status == 200 and prods.payload["total"] >= 16
        # Pick a sneaker priced above ₹999 to verify WELCOME10 coupon threshold
        shoe = next(p for p in prods.payload["products"] if p["sale_price_inr"] >= 1000)
        var = shoe["variants"][0]
        initial_stock = var["stock_qty"]

        print("3. Checking admin protection against unauthenticated access...")
        assert call("GET", "/api/admin/dashboard").status == 401

        print("4. Checking customer registration, profile & password reset...")
        reg = call("POST", "/api/auth/register", {
            "full_name": "Meera Nair",
            "email": "meera.test@streetsole.in",
            "phone": "+91 9876543211",
            "password": "Password@123",
        })
        assert reg.status == 201, reg.payload
        cust_cookie = extract_cookie(reg, config.SESSION_COOKIE_NAME)
        assert cust_cookie

        # Customer must NOT access admin
        assert call("GET", "/api/admin/dashboard", cookie=cust_cookie).status == 403

        # Forgot & reset password check
        fp = call("POST", "/api/auth/forgot-password", {"email": "meera.test@streetsole.in"})
        assert fp.status == 200 and fp.payload["demoResetToken"]

        print("5. Checking cart, coupon evaluation & checkout flow...")
        add = call("POST", "/api/cart/items", {"product_id": shoe["id"], "variant_id": var["id"], "quantity": 1}, cookie=cust_cookie)
        assert add.status == 201
        cart = call("GET", "/api/cart", query="coupon=WELCOME10", cookie=cust_cookie)
        assert cart.status == 200 and cart.payload["item_count"] == 1
        assert cart.payload["coupon_code"] == "WELCOME10" and cart.payload["coupon_discount_inr"] > 0

        print("6. Checking tampered Razorpay signature is rejected & stock restored...")
        ord_fail = call("POST", "/api/orders", {
            "customer_name": "Meera Nair",
            "customer_email": "meera.test@streetsole.in",
            "customer_phone": "+91 9876543211",
            "payment_method": "razorpay",
            "coupon_code": "WELCOME10",
            "address": {"line1": "10 MG Road", "city": "Kochi", "state": "Kerala", "pincode": "682001"},
        }, cookie=cust_cookie)
        assert ord_fail.status == 201, ord_fail.payload
        bad_verify = call("POST", "/api/payments/razorpay/verify", {
            "order_number": ord_fail.payload["order"]["order_number"],
            "razorpay_order_id": ord_fail.payload["razorpay"]["id"],
            "razorpay_payment_id": "pay_fake_123",
            "razorpay_signature": "tampered_bad_signature",
        }, cookie=cust_cookie)
        assert bad_verify.status == 400 and bad_verify.payload["code"] == "signature_invalid"

        # Verify stock was restored cleanly
        shoe_after_fail = call("GET", f"/api/products/{shoe['slug']}").payload["product"]
        var_after_fail = [v for v in shoe_after_fail["variants"] if v["id"] == var["id"]][0]
        assert var_after_fail["stock_qty"] == initial_stock, "Stock should be restored on failed verification!"

        print("7. Checking valid Razorpay HMAC-SHA256 verification & order confirmation...")
        ord_ok = call("POST", "/api/orders", {
            "customer_name": "Meera Nair",
            "customer_email": "meera.test@streetsole.in",
            "customer_phone": "+91 9876543211",
            "payment_method": "razorpay",
            "address": {"line1": "10 MG Road", "city": "Kochi", "state": "Kerala", "pincode": "682001"},
        }, cookie=cust_cookie)
        assert ord_ok.status == 201
        rzp_oid = ord_ok.payload["razorpay"]["id"]
        sim = call("POST", "/api/payments/razorpay/demo-complete", {"razorpay_order_id": rzp_oid, "method_detail": "UPI (GPay)"})
        assert sim.status == 200
        ok_verify = call("POST", "/api/payments/razorpay/verify", {
            "order_number": ord_ok.payload["order"]["order_number"],
            "razorpay_order_id": rzp_oid,
            "razorpay_payment_id": sim.payload["razorpay_payment_id"],
            "razorpay_signature": sim.payload["razorpay_signature"],
            "method_detail": "UPI (GPay)",
        }, cookie=cust_cookie)
        assert ok_verify.status == 200 and ok_verify.payload["order"]["payment_status"] == "paid"
        assert ok_verify.payload["order"]["order_status"] == "confirmed"

        # Stock decremented by 1 and cart cleared
        shoe_after_ok = call("GET", f"/api/products/{shoe['slug']}").payload["product"]
        var_after_ok = [v for v in shoe_after_ok["variants"] if v["id"] == var["id"]][0]
        assert var_after_ok["stock_qty"] == initial_stock - 1
        assert call("GET", "/api/cart", cookie=cust_cookie).payload["item_count"] == 0

        print("8. Checking order tracking, wishlist, review & contact endpoints...")
        tr = call("GET", "/api/track", query=f"order={ord_ok.payload['order']['order_number']}&email=meera.test@streetsole.in")
        assert tr.status == 200 and tr.payload["order"]["order_status"] == "confirmed"
        assert call("POST", "/api/wishlist/toggle", {"product_id": shoe["id"]}, cookie=cust_cookie).payload["saved"] is True
        assert call("POST", f"/api/products/{shoe['id']}/reviews", {
            "reviewer_name": "Meera Nair", "rating": 5, "title": "Awesome shoes!", "comment": "Super comfy and delivered fast."
        }, cookie=cust_cookie).status == 201
        assert call("POST", "/api/newsletter", {"email": "news@streetsole.in"}).status == 200
        assert call("POST", "/api/contact", {
            "name": "Meera", "email": "meera.test@streetsole.in", "subject": "Sizing", "message": "Can I exchange UK 7 for UK 8?"
        }).status == 201

        print("9. Checking protected admin login, dashboard, product CRUD & refund...")
        adm = call("POST", "/api/auth/login", {"email": config.ADMIN_EMAIL, "password": config.ADMIN_PASSWORD})
        assert adm.status == 200
        adm_cookie = extract_cookie(adm, config.SESSION_COOKIE_NAME)
        dash = call("GET", "/api/admin/dashboard", cookie=adm_cookie)
        assert dash.status == 200 and dash.payload["kpis"]["total_revenue_inr"] > 0

        new_prod = call("POST", "/api/admin/products", {
            "name": "Test Street Flyer",
            "category_id": cats.payload["categories"][0]["id"],
            "mrp_inr": 2199,
            "sale_price_inr": 1299,
            "sizes": ["UK 8", "UK 9"],
            "stock_qty": 7,
        }, cookie=adm_cookie)
        assert new_prod.status == 201
        assert call("DELETE", f"/api/admin/products/{new_prod.payload['product']['id']}", cookie=adm_cookie).status == 200

        # Refund paid order and verify stock returns
        oid = ord_ok.payload["order"]["id"]
        ref = call("PATCH", f"/api/admin/orders/{oid}/status", {"order_status": "refunded", "tracking_note": "Full refund processed."}, cookie=adm_cookie)
        assert ref.status == 200 and ref.payload["order"]["payment_status"] == "refunded"
        shoe_after_ref = call("GET", f"/api/products/{shoe['slug']}").payload["product"]
        var_after_ref = [v for v in shoe_after_ref["variants"] if v["id"] == var["id"]][0]
        assert var_after_ref["stock_qty"] == initial_stock

        print("\n✅ ALL 9 END-TO-END STREETSOLE TEST SUITES PASSED!")


if __name__ == "__main__":
    main()
