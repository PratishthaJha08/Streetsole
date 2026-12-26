// Shopping Cart, Wishlist, Checkout, Razorpay Payment, Success & Failure Pages

import { api } from "./api.js";
import { bindProductCardActions, launchRazorpayCheckout, navigate, productCardHtml, showLoader } from "./components.js";
import { icon } from "./icons.js";
import { escapeHtml, inr, notify, refreshCart, refreshWishlist, setCoupon, state, toast } from "./state.js";

function renderOrderSummaryCard(cart, extraHtml = "") {
  const pct = Math.min(100, Math.round(((cart.free_shipping_threshold_inr - cart.free_shipping_remaining_inr) / cart.free_shipping_threshold_inr) * 100));
  return `
    <div class="card" style="position:sticky;top:90px">
      <h3 style="margin-bottom:14px">Order Summary</h3>
      ${cart.item_count ? `
        <div style="background:var(--bg-soft);padding:12px;border-radius:12px;margin-bottom:14px;font-size:13px">
          ${cart.free_shipping_remaining_inr > 0
            ? `Add <strong>${inr(cart.free_shipping_remaining_inr)}</strong> more for <strong>FREE Shipping!</strong>`
            : `<strong style="color:var(--success)">🎉 You unlocked FREE pan-India shipping!</strong>`
          }
          <div class="free-ship-bar"><div style="width:${cart.free_shipping_remaining_inr > 0 ? pct : 100}%"></div></div>
        </div>
      ` : ""}
      <div class="summary-row"><span>Total MRP (${cart.item_count} item${cart.item_count === 1 ? "" : "s"})</span><span>${inr(cart.mrp_subtotal_inr)}</span></div>
      <div class="summary-row" style="color:var(--success)"><span>StreetSole Discount</span><span>− ${inr(cart.product_discount_inr)}</span></div>
      ${cart.coupon_discount_inr > 0 ? `
        <div class="summary-row" style="color:var(--success)">
          <span>Coupon (${escapeHtml(cart.coupon_code)})</span><span>− ${inr(cart.coupon_discount_inr)}</span>
        </div>` : ""}
      <div class="summary-row"><span>Delivery Charges</span><span>${cart.shipping_fee_inr === 0 ? `<strong style="color:var(--success)">FREE</strong>` : inr(cart.shipping_fee_inr)}</span></div>
      <div class="summary-row" style="font-size:12.5px;color:var(--muted)"><span>Incl. GST (12%)</span><span>${inr(cart.gst_included_inr)}</span></div>
      <div class="summary-row total"><span>Payable Amount</span><span>${inr(cart.total_inr)}</span></div>
      ${cart.total_savings_inr > 0 ? `<p style="font-size:12.5px;color:var(--success);font-weight:700;margin-top:6px">You save ${inr(cart.total_savings_inr)} on this order!</p>` : ""}
      ${extraHtml}
    </div>
  `;
}

export async function renderCartPage(container) {
  showLoader(container);
  const [cart, couponsRes] = await Promise.all([
    refreshCart(),
    api.get("/api/coupons/public").catch(() => ({ coupons: [] })),
  ]);
  const coupons = couponsRes.coupons || [];

  if (!cart.items.length) {
    container.innerHTML = `
      <section class="container section">
        <div class="empty-state">
          <div style="font-size:44px">🛍️</div>
          <h3>Your StreetSole bag is empty</h3>
          <p>Fresh sneakers, runners, and summer slides are waiting for you. Explore our latest drops starting at ₹599.</p>
          <a href="/shop" data-link class="btn btn-accent btn-lg">Start Shopping ${icon("arrowRight", 18)}</a>
        </div>
      </section>
    `;
    return;
  }

  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <span>Shopping Cart</span></div>
        <h1>Your Shopping Bag (${cart.item_count})</h1>
      </div>
    </section>
    <section class="container section" style="padding-top:32px">
      <div class="two-col">
        <div class="card">
          ${cart.items.map((it) => `
            <div class="cart-item">
              <a href="/product/${escapeHtml(it.slug)}" data-link>
                <img src="${escapeHtml(it.image_url)}" alt="${escapeHtml(it.name)}" />
              </a>
              <div>
                <a href="/product/${escapeHtml(it.slug)}" data-link style="font-weight:700;font-size:15.5px">${escapeHtml(it.name)}</a>
                <div style="font-size:13px;color:var(--muted);margin:4px 0">
                  Size: <strong>${escapeHtml(it.size_label)}</strong> • Colour: <strong>${escapeHtml(it.color_name)}</strong>
                </div>
                <div style="font-size:13px;margin-bottom:8px">
                  <strong>${inr(it.unit_price_inr)}</strong>
                  ${it.unit_mrp_inr > it.unit_price_inr ? `<span class="price-mrp" style="margin-left:6px">${inr(it.unit_mrp_inr)}</span>` : ""}
                  ${!it.available ? `<span class="badge badge-danger" style="margin-left:8px">Low Stock (${it.stock_qty} left)</span>` : ""}
                </div>
                <div style="display:flex;align-items:center;gap:12px">
                  <div class="qty-stepper">
                    <button data-cart-dec="${it.id}" data-qty="${it.quantity}">−</button>
                    <span>${it.quantity}</span>
                    <button data-cart-inc="${it.id}" data-qty="${it.quantity}" data-max="${it.stock_qty}">+</button>
                  </div>
                  <button class="btn btn-sm" style="background:none;color:var(--danger);padding:4px 8px" data-cart-del="${it.id}">
                    ${icon("trash", 14)} Remove
                  </button>
                </div>
              </div>
              <div class="cart-item-total" style="text-align:right">
                <strong style="font-family:var(--font-display);font-size:18px">${inr(it.line_total_inr)}</strong>
              </div>
            </div>
          `).join("")}
        </div>

        ${renderOrderSummaryCard(cart, `
          <form id="coupon-form" style="margin-top:16px;padding-top:16px;border-top:1px solid var(--line-soft)">
            <label style="font-size:13px;font-weight:700;display:block;margin-bottom:8px">Have a promo code?</label>
            <div style="display:flex;gap:8px">
              <input class="input" id="coupon-input" placeholder="WELCOME10" value="${escapeHtml(cart.coupon_code || state.activeCoupon)}" style="text-transform:uppercase" />
              <button type="submit" class="btn btn-dark btn-sm">Apply</button>
            </div>
            ${cart.coupon_code ? `<button type="button" id="remove-coupon" class="btn btn-sm" style="padding:4px 0;background:none;color:var(--danger);margin-top:6px">Remove ${escapeHtml(cart.coupon_code)}</button>` : ""}
            <div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:10px">
              ${coupons.map((c) => `<button type="button" class="coupon-pill" data-pick-coupon="${escapeHtml(c.code)}">${escapeHtml(c.code)}</button>`).join("")}
            </div>
          </form>
          <a href="/checkout" data-link class="btn btn-accent btn-lg btn-block" style="margin-top:18px">Proceed to Checkout ${icon("arrowRight", 18)}</a>
          <a href="/shop" data-link class="btn btn-outline btn-block" style="margin-top:10px">Continue Shopping</a>
        `)}
      </div>
    </section>
  `;

  container.querySelectorAll("[data-cart-dec]").forEach((b) => b.addEventListener("click", async () => {
    const id = b.dataset.cartDec;
    const next = Math.max(0, Number(b.dataset.qty) - 1);
    try { await api.patch(`/api/cart/items/${id}`, { quantity: next, coupon: state.activeCoupon }); renderCartPage(container); } catch (err) { toast(err.message, "error"); }
  }));
  container.querySelectorAll("[data-cart-inc]").forEach((b) => b.addEventListener("click", async () => {
    const id = b.dataset.cartInc;
    const next = Number(b.dataset.qty) + 1;
    try { await api.patch(`/api/cart/items/${id}`, { quantity: next, coupon: state.activeCoupon }); renderCartPage(container); } catch (err) { toast(err.message, "error"); }
  }));
  container.querySelectorAll("[data-cart-del]").forEach((b) => b.addEventListener("click", async () => {
    await api.del(`/api/cart/items/${b.dataset.cartDel}`);
    toast("Removed from bag.");
    renderCartPage(container);
  }));
  container.querySelectorAll("[data-pick-coupon]").forEach((b) => b.addEventListener("click", async () => {
    document.getElementById("coupon-input").value = b.dataset.pickCoupon;
    try {
      await api.post("/api/cart/apply-coupon", { code: b.dataset.pickCoupon });
      setCoupon(b.dataset.pickCoupon);
      toast(`Coupon ${b.dataset.pickCoupon} applied!`, "success");
      renderCartPage(container);
    } catch (err) { toast(err.message, "error"); }
  }));
  document.getElementById("coupon-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const code = document.getElementById("coupon-input").value.trim().toUpperCase();
    try {
      await api.post("/api/cart/apply-coupon", { code });
      setCoupon(code);
      toast(code ? `Coupon ${code} applied!` : "Coupon cleared.", "success");
      renderCartPage(container);
    } catch (err) { toast(err.message, "error"); }
  });
  document.getElementById("remove-coupon")?.addEventListener("click", () => {
    setCoupon("");
    renderCartPage(container);
  });
}

export async function renderWishlistPage(container) {
  showLoader(container);
  const data = await refreshWishlist();
  const items = data.items || [];
  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <span>Wishlist</span></div>
        <h1>Saved Wishlist (${items.length})</h1>
        <p>Keep track of your favourite pairs and add them to your bag whenever you're ready.</p>
      </div>
    </section>
    <section class="container section">
      ${items.length
        ? `<div class="product-grid">${items.map(productCardHtml).join("")}</div>`
        : `<div class="empty-state">
            <div style="font-size:44px">❤️</div>
            <h3>Nothing saved yet</h3>
            <p>Tap the heart icon on any StreetSole pair to build your dream lineup.</p>
            <a href="/shop" data-link class="btn btn-primary">Explore Footwear</a>
           </div>`
      }
    </section>
  `;
  bindProductCardActions(container);
}

export async function renderCheckoutPage(container) {
  showLoader(container);
  const cart = await refreshCart();
  if (!cart.items.length) {
    container.innerHTML = `
      <section class="container section">
        <div class="empty-state">
          <h3>Your cart is empty</h3>
          <p>Add a pair before heading to checkout.</p>
          <a href="/shop" data-link class="btn btn-primary">Shop Footwear</a>
        </div>
      </section>
    `;
    return;
  }

  let savedAddresses = [];
  if (state.user) {
    const ar = await api.get("/api/addresses").catch(() => ({ addresses: [] }));
    savedAddresses = ar.addresses || [];
  }
  const defAddr = savedAddresses.find((a) => a.is_default) || savedAddresses[0] || {};
  const isLiveRzp = state.config.razorpay?.mode === "razorpay_checkout";

  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <a href="/cart" data-link>Cart</a> / <span>Checkout</span></div>
        <h1>Secure Checkout</h1>
        <p>${state.user ? `Signed in as ${escapeHtml(state.user.email)}` : `Checking out as Guest • <a href="/account" data-link style="color:var(--primary);font-weight:700">Sign in</a> for saved addresses`}</p>
      </div>
    </section>
    <section class="container section" style="padding-top:32px">
      <form id="checkout-form" class="two-col">
        <div>
          ${savedAddresses.length ? `
            <div class="card" style="margin-bottom:20px">
              <h3 style="margin-bottom:12px">Saved Delivery Addresses</h3>
              <div style="display:grid;gap:10px">
                ${savedAddresses.map((a) => `
                  <label class="pay-option ${a.id === defAddr.id ? "active" : ""}" style="margin:0">
                    <input type="radio" name="saved_addr" value="${a.id}" ${a.id === defAddr.id ? "checked" : ""} />
                    <div>
                      <strong>${escapeHtml(a.label)} — ${escapeHtml(a.recipient_name)}</strong>
                      <div style="font-size:13px;color:var(--muted)">${escapeHtml(a.line1)}, ${escapeHtml(a.line2 || "")} ${escapeHtml(a.city)}, ${escapeHtml(a.state)} - ${escapeHtml(a.pincode)}</div>
                      <div style="font-size:12.5px;color:var(--muted)">Phone: ${escapeHtml(a.phone)}</div>
                    </div>
                  </label>
                `).join("")}
              </div>
            </div>
          ` : ""}

          <div class="card" style="margin-bottom:20px">
            <h3 style="margin-bottom:16px">1. Contact & Delivery Details</h3>
            <div class="form-grid">
              <div class="form-group">
                <label for="co-name">Full Name *</label>
                <input class="input" id="co-name" required value="${escapeHtml(defAddr.recipient_name || state.user?.full_name || "")}" placeholder="e.g. Rohan Sharma" />
              </div>
              <div class="form-group">
                <label for="co-phone">Indian Phone Number *</label>
                <input class="input" id="co-phone" required value="${escapeHtml(defAddr.phone || state.user?.phone || "")}" placeholder="+91 9876543210" />
              </div>
            </div>
            <div class="form-group">
              <label for="co-email">Email Address *</label>
              <input class="input" id="co-email" type="email" required value="${escapeHtml(state.user?.email || "")}" placeholder="you@example.com" />
            </div>
            <div class="form-group">
              <label for="co-line1">Flat / House No., Street, Area *</label>
              <input class="input" id="co-line1" required value="${escapeHtml(defAddr.line1 || "")}" placeholder="42, 12th Main Road, Indiranagar" />
            </div>
            <div class="form-group">
              <label for="co-line2">Landmark (Optional)</label>
              <input class="input" id="co-line2" value="${escapeHtml(defAddr.line2 || "")}" placeholder="Near Metro Station" />
            </div>
            <div class="form-grid" style="grid-template-columns:1fr 1fr 1fr">
              <div class="form-group">
                <label for="co-city">City *</label>
                <input class="input" id="co-city" required value="${escapeHtml(defAddr.city || "")}" placeholder="Bengaluru" />
              </div>
              <div class="form-group">
                <label for="co-state">State *</label>
                <input class="input" id="co-state" required value="${escapeHtml(defAddr.state || "")}" placeholder="Karnataka" />
              </div>
              <div class="form-group">
                <label for="co-pin">Pincode *</label>
                <input class="input" id="co-pin" required maxlength="6" pattern="[1-9][0-9]{5}" value="${escapeHtml(defAddr.pincode || "")}" placeholder="560038" />
              </div>
            </div>
          </div>

          <div class="card">
            <h3 style="margin-bottom:14px">2. Payment Method</h3>
            <label class="pay-option active" id="opt-rzp">
              <input type="radio" name="payment_method" value="razorpay" checked />
              <div>
                <strong>Razorpay Secure Online Payment ${isLiveRzp ? "" : `<span class="badge badge-volt" style="margin-left:6px">Test Mode</span>`}</strong>
                <div style="font-size:13px;color:var(--muted);margin-top:3px">Pay securely via UPI (GPay, PhonePe, Paytm), Debit/Credit Card, NetBanking, or Wallets. Verified server-side via HMAC-SHA256.</div>
              </div>
            </label>
            ${state.config.codEnabled ? `
              <label class="pay-option" id="opt-cod">
                <input type="radio" name="payment_method" value="cod" />
                <div>
                  <strong>Cash on Delivery (COD)</strong>
                  <div style="font-size:13px;color:var(--muted);margin-top:3px">Pay cash or UPI directly to the courier at your doorstep. Zero extra COD charge.</div>
                </div>
              </label>
            ` : ""}
          </div>
        </div>

        ${renderOrderSummaryCard(cart, `
          <div style="margin-top:16px;padding-top:14px;border-top:1px solid var(--line-soft);max-height:220px;overflow-y:auto">
            ${cart.items.map((it) => `
              <div style="display:flex;justify-content:space-between;gap:10px;font-size:13px;margin-bottom:8px">
                <span>${escapeHtml(it.name)} <small style="color:var(--muted)">(${escapeHtml(it.size_label)} × ${it.quantity})</small></span>
                <strong>${inr(it.line_total_inr)}</strong>
              </div>
            `).join("")}
          </div>
          <button type="submit" id="place-order-btn" class="btn btn-accent btn-lg btn-block" style="margin-top:16px">
            ${icon("shield", 18)} Pay ${inr(cart.total_inr)} Securely
          </button>
          <p style="font-size:11.5px;color:var(--muted);text-align:center;margin-top:10px">
            Orders are only marked paid after server-side Razorpay signature verification.
          </p>
        `)}
      </form>
    </section>
  `;

  // Saved address switcher
  container.querySelectorAll("input[name='saved_addr']").forEach((radio) => {
    radio.addEventListener("change", () => {
      const a = savedAddresses.find((x) => String(x.id) === radio.value);
      if (!a) return;
      document.getElementById("co-name").value = a.recipient_name;
      document.getElementById("co-phone").value = a.phone;
      document.getElementById("co-line1").value = a.line1;
      document.getElementById("co-line2").value = a.line2 || "";
      document.getElementById("co-city").value = a.city;
      document.getElementById("co-state").value = a.state;
      document.getElementById("co-pin").value = a.pincode;
    });
  });

  // Payment option highlighting
  const btn = document.getElementById("place-order-btn");
  container.querySelectorAll("input[name='payment_method']").forEach((r) => {
    r.addEventListener("change", () => {
      document.getElementById("opt-rzp")?.classList.toggle("active", r.value === "razorpay");
      document.getElementById("opt-cod")?.classList.toggle("active", r.value === "cod");
      btn.innerHTML = r.value === "cod"
        ? `${icon("check", 18)} Place COD Order (${inr(cart.total_inr)})`
        : `${icon("shield", 18)} Pay ${inr(cart.total_inr)} Securely`;
    });
  });

  document.getElementById("checkout-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const paymentMethod = container.querySelector("input[name='payment_method']:checked")?.value || "razorpay";
    btn.disabled = true;
    btn.textContent = "Creating secure order...";

    try {
      const created = await api.post("/api/orders", {
        customer_name: document.getElementById("co-name").value.trim(),
        customer_email: document.getElementById("co-email").value.trim(),
        customer_phone: document.getElementById("co-phone").value.trim(),
        payment_method: paymentMethod,
        coupon_code: state.activeCoupon || undefined,
        address: {
          line1: document.getElementById("co-line1").value.trim(),
          line2: document.getElementById("co-line2").value.trim(),
          city: document.getElementById("co-city").value.trim(),
          state: document.getElementById("co-state").value.trim(),
          pincode: document.getElementById("co-pin").value.trim(),
        },
      });

      if (paymentMethod === "cod") {
        setCoupon("");
        await refreshCart();
        state.lastOrder = created.order;
        toast("Order confirmed via Cash on Delivery!", "success");
        navigate(`/payment-success?order=${encodeURIComponent(created.order.order_number)}`);
        return;
      }

      btn.disabled = false;
      btn.innerHTML = `${icon("shield", 18)} Pay ${inr(cart.total_inr)} Securely`;
      launchRazorpayCheckout({
        order: created.order,
        razorpay: created.razorpay,
        onSuccess: async (verifiedOrder) => {
          setCoupon("");
          await refreshCart();
          state.lastOrder = verifiedOrder;
          notify();
          navigate(`/payment-success?order=${encodeURIComponent(verifiedOrder.order_number)}`);
        },
        onFailure: (failedOrder, reason, cancelled) => {
          state.lastOrder = failedOrder;
          sessionStorage.setItem("ss_fail_reason", reason || "Payment could not be completed.");
          navigate(`/payment-failure?order=${encodeURIComponent(failedOrder.order_number)}&cancelled=${cancelled ? "1" : "0"}`);
        },
      });
    } catch (err) {
      btn.disabled = false;
      btn.innerHTML = `${icon("shield", 18)} Pay ${inr(cart.total_inr)} Securely`;
      toast(err.message, "error");
    }
  });
}

export async function renderPaymentSuccessPage(container) {
  const qs = new URLSearchParams(window.location.search);
  const orderNum = qs.get("order") || state.lastOrder?.order_number;
  if (!orderNum) { navigate("/"); return; }
  showLoader(container);
  let order = state.lastOrder;
  try {
    const res = await api.get(`/api/orders/${encodeURIComponent(orderNum)}`);
    order = res.order;
  } catch {}
  if (!order) { navigate("/"); return; }

  const addr = order.shipping_address || {};
  const pay = order.payments?.[0] || {};
  container.innerHTML = `
    <section class="container section" style="max-width:820px">
      <div class="card" style="text-align:center;padding:40px 28px">
        <div style="width:68px;height:68px;border-radius:50%;background:var(--success-bg);color:var(--success);display:flex;align-items:center;justify-content:center;margin:0 auto 16px">
          ${icon("check", 34)}
        </div>
        <span class="badge badge-success">${order.payment_method === "cod" ? "COD Order Confirmed" : "Payment Verified"}</span>
        <h1 style="margin:12px 0 8px">Thank you, ${escapeHtml(order.customer_name.split(" ")[0])}!</h1>
        <p style="color:var(--muted);max-width:520px;margin:0 auto">
          Your StreetSole order <strong>${escapeHtml(order.order_number)}</strong> is confirmed and being prepped at our Bengaluru hub.
        </p>

        <div style="text-align:left;background:var(--bg-soft);border-radius:16px;padding:22px;margin:26px 0">
          <div class="form-grid" style="font-size:13.5px;margin-bottom:16px">
            <div>
              <strong>Shipping Address</strong>
              <div style="color:var(--ink-2);margin-top:4px">${escapeHtml(addr.recipient_name || order.customer_name)}<br>${escapeHtml(addr.line1 || "")}, ${escapeHtml(addr.city || "")}, ${escapeHtml(addr.state || "")} - ${escapeHtml(addr.pincode || "")}</div>
            </div>
            <div>
              <strong>Payment Details</strong>
              <div style="color:var(--ink-2);margin-top:4px">
                Method: ${escapeHtml(order.payment_method === "cod" ? "Cash on Delivery" : (pay.method_detail || "Razorpay"))}<br>
                Status: <strong style="color:var(--success)">${escapeHtml(order.payment_status.toUpperCase())}</strong>
                ${pay.razorpay_payment_id ? `<br>Ref: <code>${escapeHtml(pay.razorpay_payment_id)}</code>` : ""}
              </div>
            </div>
          </div>
          <div style="border-top:1px solid var(--line);padding-top:14px">
            ${order.items.map((it) => `
              <div style="display:flex;justify-content:space-between;padding:6px 0;font-size:14px">
                <span>${escapeHtml(it.product_name)} (${escapeHtml(it.size_label)}, ${escapeHtml(it.color_name)}) × ${it.quantity}</span>
                <strong>${inr(it.line_total_inr)}</strong>
              </div>
            `).join("")}
            <div class="summary-row total"><span>Total Paid / Payable</span><span>${inr(order.total_inr)}</span></div>
          </div>
        </div>

        <div style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap" class="no-print">
          <a href="/track-order?order=${encodeURIComponent(order.order_number)}" data-link class="btn btn-primary">Track Order</a>
          <button type="button" class="btn btn-outline" onclick="window.print()">Print Invoice</button>
          <a href="/shop" data-link class="btn btn-accent">Continue Shopping</a>
        </div>
      </div>
    </section>
  `;
}

export async function renderPaymentFailurePage(container) {
  const qs = new URLSearchParams(window.location.search);
  const orderNum = qs.get("order") || "";
  const cancelled = qs.get("cancelled") === "1";
  const reason = sessionStorage.getItem("ss_fail_reason") || (cancelled ? "You cancelled the payment window." : "The transaction was declined by the payment gateway.");

  container.innerHTML = `
    <section class="container section" style="max-width:680px">
      <div class="card" style="text-align:center;padding:42px 28px">
        <div style="width:68px;height:68px;border-radius:50%;background:var(--danger-bg);color:var(--danger);display:flex;align-items:center;justify-content:center;margin:0 auto 16px">
          ${icon("x", 34)}
        </div>
        <span class="badge badge-danger">${cancelled ? "Payment Cancelled" : "Payment Failed"}</span>
        <h1 style="margin:12px 0 8px">Order Not Charged</h1>
        <p style="color:var(--ink-2);max-width:480px;margin:0 auto">
          ${escapeHtml(reason)} ${orderNum ? `Order <strong>${escapeHtml(orderNum)}</strong> was NOT marked paid and any reserved stock has been released.` : ""}
        </p>
        <div style="display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-top:26px">
          <a href="/checkout" data-link class="btn btn-accent">Retry Checkout</a>
          ${orderNum && state.config.codEnabled ? `<button class="btn btn-dark" id="btn-switch-cod">Switch to Cash on Delivery</button>` : ""}
          <a href="/cart" data-link class="btn btn-outline">Back to Cart</a>
        </div>
      </div>
    </section>
  `;

  document.getElementById("btn-switch-cod")?.addEventListener("click", async () => {
    try {
      const res = await api.post(`/api/orders/${encodeURIComponent(orderNum)}/switch-cod`, {});
      await refreshCart();
      state.lastOrder = res.order;
      toast("Order switched to Cash on Delivery!", "success");
      navigate(`/payment-success?order=${encodeURIComponent(orderNum)}`);
    } catch (err) {
      toast(err.message, "error");
    }
  });
}
