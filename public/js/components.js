// Shared reusable UI components: Header, Footer, Product Card, Modal, Razorpay Sheet

import { api } from "./api.js";
import { icon, streetSoleLogo, tintClass } from "./icons.js";
import { escapeHtml, inr, quickAddToCart, state, toast, toggleWishlist } from "./state.js";

export function navigate(path) {
  if (window.location.pathname + window.location.search === path) {
    window.scrollTo({ top: 0, behavior: "smooth" });
    return;
  }
  window.history.pushState({}, "", path);
  window.dispatchEvent(new CustomEvent("ss:navigate"));
}

export function renderHeader(currentPath = "/") {
  const el = document.getElementById("app-header");
  if (!el) return;
  const wishCount = state.wishlistIds.length;
  const cartCount = state.cart.item_count || 0;
  const isActive = (p) => (p === "/" ? currentPath === "/" : currentPath.startsWith(p));
  const searchVal = new URLSearchParams(window.location.search).get("q") || "";

  el.innerHTML = `
    <div class="promo-bar">
      <span>⚡ <strong>FREE SHIPPING</strong> across India on orders above ${inr(state.config.freeShippingThreshold)}</span>
      <span>• Use code <strong>WELCOME10</strong> for 10% off your first pair</span>
      <span>• Easy 7-Day Returns</span>
    </div>
    <header class="site-header">
      <div class="container header-inner">
        <button class="icon-btn mobile-menu-btn" id="open-mobile-nav" aria-label="Open menu">${icon("menu", 22)}</button>
        <a href="/" data-link>${streetSoleLogo(false)}</a>
        <nav class="nav-links" aria-label="Primary navigation">
          <a href="/shop" data-link class="${isActive("/shop") ? "active" : ""}">Shop All</a>
          <a href="/collections/mens" data-link class="${isActive("/collections/mens") ? "active" : ""}">Men</a>
          <a href="/collections/womens" data-link class="${isActive("/collections/womens") ? "active" : ""}">Women</a>
          <a href="/collections/sports" data-link class="${isActive("/collections/sports") ? "active" : ""}">Sports</a>
          <a href="/collections/casual" data-link class="${isActive("/collections/casual") ? "active" : ""}">Casual</a>
          <a href="/collections/formal" data-link class="${isActive("/collections/formal") ? "active" : ""}">Formal</a>
          <a href="/track-order" data-link class="${isActive("/track-order") ? "active" : ""}">Track Order</a>
          ${state.user?.role === "admin" ? `<a href="/admin" data-link class="nav-admin ${isActive("/admin") ? "active" : ""}">Admin</a>` : ""}
        </nav>
        <form class="search-wrap desktop-only" id="header-search-form" role="search">
          <span class="s-icon">${icon("search", 16)}</span>
          <input type="search" id="header-search-input" placeholder="Search sneakers, running..." value="${escapeHtml(searchVal)}" aria-label="Search footwear" />
        </form>
        <div class="header-actions">
          <a href="/account" data-link class="icon-btn" title="${state.user ? escapeHtml(state.user.full_name) : "Sign in / Account"}" aria-label="My account">
            ${icon("user", 20)}
          </a>
          <a href="/wishlist" data-link class="icon-btn" title="Wishlist" aria-label="Wishlist">
            ${icon("heart", 20)}
            ${wishCount ? `<span class="badge-count">${wishCount}</span>` : ""}
          </a>
          <a href="/cart" data-link class="icon-btn" title="Shopping Cart" aria-label="Shopping cart">
            ${icon("bag", 20)}
            ${cartCount ? `<span class="badge-count">${cartCount}</span>` : ""}
          </a>
        </div>
      </div>
    </header>
    <div class="mobile-drawer" id="mobile-drawer" aria-hidden="true">
      <div class="mobile-drawer-panel">
        <div style="display:flex;justify-content:space-between;align-items:center">
          <a href="/" data-link>${streetSoleLogo(false)}</a>
          <button class="icon-btn" id="close-mobile-nav" aria-label="Close menu">${icon("x", 22)}</button>
        </div>
        <form class="search-wrap" style="max-width:none" id="mobile-search-form" role="search">
          <span class="s-icon">${icon("search", 16)}</span>
          <input type="search" id="mobile-search-input" placeholder="Search StreetSole..." value="${escapeHtml(searchVal)}" />
        </form>
        <nav>
          <a href="/" data-link>Home</a>
          <a href="/shop" data-link>Shop All Footwear</a>
          <a href="/collections/mens" data-link>Men's Collection</a>
          <a href="/collections/womens" data-link>Women's Collection</a>
          <a href="/collections/sports" data-link>Sports Collection</a>
          <a href="/collections/casual" data-link>Casual Collection</a>
          <a href="/collections/formal" data-link>Formal Collection</a>
          <a href="/wishlist" data-link>Wishlist (${wishCount})</a>
          <a href="/cart" data-link>Shopping Cart (${cartCount})</a>
          <a href="/account" data-link>${state.user ? "My Account" : "Login / Register"}</a>
          <a href="/track-order" data-link>Order Tracking</a>
          <a href="/about" data-link>About Us</a>
          <a href="/contact" data-link>Contact Us</a>
          ${state.user?.role === "admin" ? `<a href="/admin" data-link style="color:var(--accent);font-weight:800">Admin Dashboard</a>` : ""}
        </nav>
      </div>
    </div>
  `;

  const drawer = document.getElementById("mobile-drawer");
  document.getElementById("open-mobile-nav")?.addEventListener("click", () => drawer?.classList.add("open"));
  document.getElementById("close-mobile-nav")?.addEventListener("click", () => drawer?.classList.remove("open"));
  drawer?.addEventListener("click", (e) => { if (e.target === drawer) drawer.classList.remove("open"); });

  const bindSearch = (formId, inputId) => {
    document.getElementById(formId)?.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = document.getElementById(inputId)?.value.trim() || "";
      drawer?.classList.remove("open");
      navigate(q ? `/shop?q=${encodeURIComponent(q)}` : "/shop");
    });
  };
  bindSearch("header-search-form", "header-search-input");
  bindSearch("mobile-search-form", "mobile-search-input");
}

export function renderFooter() {
  const el = document.getElementById("app-footer");
  if (!el) return;
  el.innerHTML = `
    <footer class="site-footer">
      <div class="container">
        <div class="footer-grid">
          <div class="footer-col">
            <a href="/" data-link>${streetSoleLogo(true)}</a>
            <p style="margin-top:14px;font-size:14px;color:rgba(255,255,255,0.72);max-width:300px">
              ${escapeHtml(state.config.tagline)} Affordable, energetic, thoughtfully crafted footwear built for Indian students, creators, and families.
            </p>
            <div style="margin-top:16px;font-size:13px;display:flex;flex-direction:column;gap:6px">
              <span>${icon("mail", 14)} &nbsp;${escapeHtml(state.config.supportEmail)}</span>
              <span>${icon("phone", 14)} &nbsp;${escapeHtml(state.config.supportPhone)}</span>
              <span>${icon("mapPin", 14)} &nbsp;Indiranagar, Bengaluru 560038</span>
            </div>
          </div>
          <div class="footer-col">
            <h4>Collections</h4>
            <ul>
              <li><a href="/shop" data-link>Shop All Footwear</a></li>
              <li><a href="/collections/mens" data-link>Men's Collection</a></li>
              <li><a href="/collections/womens" data-link>Women's Collection</a></li>
              <li><a href="/collections/sports" data-link>Sports & Running</a></li>
              <li><a href="/collections/casual" data-link>Casual & Sneakers</a></li>
              <li><a href="/collections/formal" data-link>Formal Classics</a></li>
            </ul>
          </div>
          <div class="footer-col">
            <h4>Customer Care</h4>
            <ul>
              <li><a href="/account" data-link>My Account</a></li>
              <li><a href="/track-order" data-link>Track Your Order</a></li>
              <li><a href="/wishlist" data-link>Wishlist</a></li>
              <li><a href="/about" data-link>About StreetSole</a></li>
              <li><a href="/contact" data-link>Contact Us</a></li>
              <li><a href="/admin" data-link>Admin Portal</a></li>
            </ul>
          </div>
          <div class="footer-col">
            <h4>Policies</h4>
            <ul>
              <li><a href="/privacy-policy" data-link>Privacy Policy</a></li>
              <li><a href="/terms" data-link>Terms & Conditions</a></li>
              <li><a href="/returns-policy" data-link>Return & Refund Policy</a></li>
            </ul>
            <h4 style="margin-top:20px">Secure Payments</h4>
            <div class="pay-pills">
              <span class="pay-pill">UPI</span>
              <span class="pay-pill">Visa / MC</span>
              <span class="pay-pill">RuPay</span>
              <span class="pay-pill">NetBanking</span>
              <span class="pay-pill">COD</span>
            </div>
          </div>
        </div>
        <div class="footer-bottom">
          <span>© ${new Date().getFullYear()} StreetSole Footwear India Pvt. Ltd. All rights reserved.</span>
          <span>Prices inclusive of GST • Powered by Razorpay (Test Mode)</span>
        </div>
      </div>
    </footer>
  `;
}

export function productCardHtml(p) {
  const wishActive = state.wishlistIds.includes(p.id);
  const imgTint = tintClass(p.primary_image || p.slug);
  let tagBadge = "";
  if (p.is_limited_offer) tagBadge = `<span class="badge badge-accent">Limited Deal</span>`;
  else if (p.is_new_arrival) tagBadge = `<span class="badge badge-primary">New</span>`;
  else if (p.is_best_seller) tagBadge = `<span class="badge badge-volt">Best Seller</span>`;
  const offBadge = p.discount_percent > 0 ? `<span class="badge badge-dark">${p.discount_percent}% OFF</span>` : "";

  return `
    <article class="product-card" data-product-id="${p.id}">
      <div class="pc-media">
        <a href="/product/${escapeHtml(p.slug)}" data-link aria-label="View ${escapeHtml(p.name)}">
          <img src="${escapeHtml(p.primary_image)}" alt="${escapeHtml(p.name)}" class="${imgTint}" loading="lazy" />
        </a>
        <div class="pc-badges">${tagBadge}${offBadge}</div>
        <button class="pc-wish ${wishActive ? "active" : ""}" data-wish-id="${p.id}" aria-label="Toggle wishlist for ${escapeHtml(p.name)}">
          ${icon("heart", 17, wishActive)}
        </button>
        <div class="pc-quick-add">
          <button class="btn btn-dark btn-sm btn-block" data-quick-add="${p.id}" ${!p.in_stock ? "disabled" : ""}>
            ${p.in_stock ? `${icon("bag", 15)} Quick Add` : "Out of Stock"}
          </button>
        </div>
      </div>
      <div class="pc-body">
        <div class="pc-cat-row">
          <span>${escapeHtml(p.category_name)}</span>
          <span class="pc-rating">${icon("star", 13, true)} <span>${Number(p.rating_avg || 4.6).toFixed(1)}</span></span>
        </div>
        <a href="/product/${escapeHtml(p.slug)}" data-link class="pc-title">${escapeHtml(p.name)}</a>
        <div class="pc-colors">
          ${(p.colors || []).slice(0, 4).map((c) => `<span class="swatch-dot" style="background:${escapeHtml(c.hex)}" title="${escapeHtml(c.name)}"></span>`).join("")}
          <span style="font-size:11.5px;color:var(--muted);margin-left:2px">${(p.sizes || []).length} sizes</span>
        </div>
        <div class="pc-price-row">
          <span class="price-now">${inr(p.sale_price_inr)}</span>
          ${p.mrp_inr > p.sale_price_inr ? `<span class="price-mrp">${inr(p.mrp_inr)}</span><span class="price-off">Save ${inr(p.savings_inr)}</span>` : ""}
        </div>
      </div>
    </article>
  `;
}

export function bindProductCardActions(container) {
  if (!container) return;
  container.querySelectorAll("[data-wish-id]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.preventDefault();
      e.stopPropagation();
      const id = Number(btn.dataset.wishId);
      const saved = await toggleWishlist(id);
      btn.classList.toggle("active", saved);
      btn.innerHTML = icon("heart", 17, saved);
    });
  });
  container.querySelectorAll("[data-quick-add]").forEach((btn) => {
    btn.addEventListener("click", async (e) => {
      e.preventDefault();
      e.stopPropagation();
      const id = Number(btn.dataset.quickAdd);
      btn.disabled = true;
      await quickAddToCart(id, null, 1);
      btn.disabled = false;
    });
  });
}

export function openModal(title, bodyHtml, wide = false) {
  const root = document.getElementById("modal-root");
  if (!root) return () => {};
  root.innerHTML = `
    <div class="modal-backdrop" id="active-modal-backdrop" role="dialog" aria-modal="true" aria-label="${escapeHtml(title)}">
      <div class="modal-box ${wide ? "wide" : ""}">
        <div class="modal-head">
          <h3>${escapeHtml(title)}</h3>
          <button class="icon-btn" id="close-active-modal" aria-label="Close modal">${icon("x", 20)}</button>
        </div>
        <div id="active-modal-body">${bodyHtml}</div>
      </div>
    </div>
  `;
  const close = () => { root.innerHTML = ""; };
  document.getElementById("close-active-modal")?.addEventListener("click", close);
  document.getElementById("active-modal-backdrop")?.addEventListener("click", (e) => {
    if (e.target.id === "active-modal-backdrop") close();
  });
  return close;
}

export function showLoader(container) {
  container.innerHTML = `<div class="loader-wrap"><div class="spinner"></div><p>Stepping up your view...</p></div>`;
}

// ---------------------------------------------------------------------------
// Razorpay Checkout Launcher (Real SDK when configured, Test Simulator fallback)
// ---------------------------------------------------------------------------

function loadRazorpayScript() {
  return new Promise((resolve, reject) => {
    if (window.Razorpay) return resolve(true);
    const s = document.createElement("script");
    s.src = "https://checkout.razorpay.com/v1/checkout.js";
    s.onload = () => resolve(true);
    s.onerror = () => reject(new Error("Could not load Razorpay Checkout SDK."));
    document.head.appendChild(s);
  });
}

export async function launchRazorpayCheckout({ order, razorpay, onSuccess, onFailure }) {
  if (razorpay.mode === "razorpay_checkout" && razorpay.keyId) {
    try {
      await loadRazorpayScript();
      const rzp = new window.Razorpay({
        key: razorpay.keyId,
        amount: razorpay.amount,
        currency: razorpay.currency,
        name: "StreetSole",
        description: `Order ${order.order_number}`,
        order_id: razorpay.id,
        prefill: {
          name: order.customer_name,
          email: order.customer_email,
          contact: order.customer_phone,
        },
        theme: { color: "#2563EB" },
        handler: async (response) => {
          try {
            const verified = await api.post("/api/payments/razorpay/verify", {
              order_number: order.order_number,
              razorpay_order_id: response.razorpay_order_id,
              razorpay_payment_id: response.razorpay_payment_id,
              razorpay_signature: response.razorpay_signature,
              method_detail: "Razorpay Checkout",
            });
            onSuccess(verified.order);
          } catch (err) {
            onFailure(order, err.message, false);
          }
        },
        modal: {
          ondismiss: async () => {
            await api.post("/api/payments/razorpay/fail", {
              order_number: order.order_number,
              reason: "Checkout window closed by customer.",
              cancelled: true,
            }).catch(() => {});
            onFailure(order, "Payment cancelled before completion.", true);
          },
        },
      });
      rzp.on("payment.failed", async (resp) => {
        const msg = resp.error?.description || "Payment declined by bank.";
        await api.post("/api/payments/razorpay/fail", {
          order_number: order.order_number,
          reason: msg,
          cancelled: false,
        }).catch(() => {});
        onFailure(order, msg, false);
      });
      rzp.open();
      return;
    } catch (err) {
      onFailure(order, err.message, false);
      return;
    }
  }

  // Interactive Razorpay Test Mode Simulator (still strictly HMAC-SHA256 verified on server!)
  const close = openModal(
    "Razorpay Secure Checkout (Test Mode)",
    `
      <div class="rzp-header">
        <div>
          <div style="font-size:12px;opacity:.82;letter-spacing:.04em">STREETSOLE INDIA</div>
          <div style="font-size:22px;font-weight:800;font-family:var(--font-display)">${inr(order.total_inr)}</div>
          <div style="font-size:12px;opacity:.85">Order: ${escapeHtml(order.order_number)}</div>
        </div>
        <span class="badge badge-volt">TEST MODE</span>
      </div>
      <p style="font-size:13px;color:var(--muted);margin-bottom:14px">
        Choose a payment method below. Your transaction uses the exact server-side <strong>HMAC-SHA256 signature verification</strong> flow before marking the order paid.
      </p>
      <button class="rzp-method" data-rzp-method="UPI (Google Pay / PhonePe)">
        <span>⚡ UPI — GPay, PhonePe, Paytm, BHIM</span><span style="color:var(--primary)">Pay →</span>
      </button>
      <button class="rzp-method" data-rzp-method="Credit / Debit Card (Visa)">
        <span>💳 Debit / Credit Card (Visa, MC, RuPay)</span><span style="color:var(--primary)">Pay →</span>
      </button>
      <button class="rzp-method" data-rzp-method="NetBanking (HDFC / SBI / ICICI)">
        <span>🏦 NetBanking — All Major Indian Banks</span><span style="color:var(--primary)">Pay →</span>
      </button>
      <button class="rzp-method" data-rzp-method="Wallet (Amazon Pay / Paytm)">
        <span>👛 Wallets & Pay Later</span><span style="color:var(--primary)">Pay →</span>
      </button>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:16px;padding-top:14px;border-top:1px solid var(--line-soft)">
        <button class="btn btn-outline btn-sm" id="rzp-sim-fail" style="color:var(--danger);border-color:#fecaca">Simulate Failed</button>
        <button class="btn btn-outline btn-sm" id="rzp-sim-cancel">Cancel Payment</button>
      </div>
      <p style="font-size:11.5px;color:var(--muted);margin-top:12px;text-align:center">
        Add <code>RAZORPAY_KEY_ID</code> &amp; <code>RAZORPAY_KEY_SECRET</code> in <code>.env</code> to switch to live Razorpay popup.
      </p>
    `
  );

  document.querySelectorAll("[data-rzp-method]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const method = btn.dataset.rzpMethod;
      btn.disabled = true;
      btn.innerHTML = `<span>Verifying with StreetSole server...</span>`;
      try {
        const sim = await api.post("/api/payments/razorpay/demo-complete", {
          razorpay_order_id: razorpay.id,
          method_detail: method,
        });
        const verified = await api.post("/api/payments/razorpay/verify", {
          order_number: order.order_number,
          razorpay_order_id: sim.razorpay_order_id,
          razorpay_payment_id: sim.razorpay_payment_id,
          razorpay_signature: sim.razorpay_signature,
          method_detail: method,
        });
        close();
        toast("Payment verified & order confirmed!", "success");
        onSuccess(verified.order);
      } catch (err) {
        close();
        onFailure(order, err.message, false);
      }
    });
  });

  document.getElementById("rzp-sim-fail")?.addEventListener("click", async () => {
    await api.post("/api/payments/razorpay/fail", {
      order_number: order.order_number,
      reason: "Simulated bank decline during test checkout.",
      cancelled: false,
    }).catch(() => {});
    close();
    onFailure(order, "Payment declined by issuing bank (Test Mode simulation).", false);
  });

  document.getElementById("rzp-sim-cancel")?.addEventListener("click", async () => {
    await api.post("/api/payments/razorpay/fail", {
      order_number: order.order_number,
      reason: "Payment cancelled by customer.",
      cancelled: true,
    }).catch(() => {});
    close();
    onFailure(order, "Payment cancelled before confirmation.", true);
  });
}
