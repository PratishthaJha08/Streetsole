// Customer Account (Auth, Recovery, Profile, Addresses, Orders) & Order Tracking

import { api } from "./api.js";
import { navigate, showLoader } from "./components.js";
import { icon } from "./icons.js";
import { escapeHtml, inr, notify, refreshCart, refreshWishlist, state, toast } from "./state.js";

function statusBadge(status) {
  const s = String(status || "").toLowerCase();
  if (["paid", "delivered", "confirmed"].includes(s)) return `<span class="badge badge-success">${escapeHtml(s.replaceAll("_", " "))}</span>`;
  if (["shipped", "packed", "out_for_delivery"].includes(s)) return `<span class="badge badge-primary">${escapeHtml(s.replaceAll("_", " "))}</span>`;
  if (["pending", "cod_pending"].includes(s)) return `<span class="badge badge-warn">${escapeHtml(s.replaceAll("_", " "))}</span>`;
  return `<span class="badge badge-danger">${escapeHtml(s.replaceAll("_", " "))}</span>`;
}

export async function renderAccountPage(container) {
  if (!state.user) {
    renderAuthView(container);
    return;
  }

  showLoader(container);
  const [ordRes, addrRes] = await Promise.all([
    api.get("/api/orders").catch(() => ({ orders: [] })),
    api.get("/api/addresses").catch(() => ({ addresses: [] })),
  ]);
  const orders = ordRes.orders || [];
  const addresses = addrRes.addresses || [];

  container.innerHTML = `
    <section class="page-hero">
      <div class="container" style="display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap">
        <div>
          <div class="breadcrumbs"><a href="/" data-link>Home</a> / <span>My Account</span></div>
          <h1>Hey, ${escapeHtml(state.user.full_name)}!</h1>
          <p>${escapeHtml(state.user.email)} ${state.user.role === "admin" ? `• <a href="/admin" data-link style="color:var(--accent);font-weight:800">Open Admin Dashboard →</a>` : ""}</p>
        </div>
        <button class="btn btn-outline" id="btn-logout">Sign Out</button>
      </div>
    </section>

    <section class="container section" style="padding-top:28px">
      <div class="tabs">
        <button class="tab-btn active" data-acc-tab="orders">Orders (${orders.length})</button>
        <button class="tab-btn" data-acc-tab="addresses">Saved Addresses (${addresses.length})</button>
        <button class="tab-btn" data-acc-tab="profile">Profile</button>
      </div>

      <div id="acc-tab-orders">
        ${orders.length ? orders.map((o) => `
          <div class="card" style="margin-bottom:16px">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;padding-bottom:12px;border-bottom:1px solid var(--line-soft)">
              <div>
                <strong style="font-family:var(--font-display);font-size:17px">${escapeHtml(o.order_number)}</strong>
                <div style="font-size:12.5px;color:var(--muted)">Placed ${new Date(o.created_at).toLocaleDateString("en-IN", { dateStyle: "medium" })} • ${escapeHtml(o.payment_method.toUpperCase())}</div>
              </div>
              <div style="display:flex;gap:8px;align-items:center">
                ${statusBadge(o.payment_status)} ${statusBadge(o.order_status)}
                <a href="/track-order?order=${encodeURIComponent(o.order_number)}" data-link class="btn btn-outline btn-sm">Track</a>
              </div>
            </div>
            <div style="padding-top:12px">
              ${o.items.map((it) => `
                <div style="display:flex;justify-content:space-between;font-size:14px;padding:4px 0">
                  <span>${escapeHtml(it.product_name)} (${escapeHtml(it.size_label)}, ${escapeHtml(it.color_name)}) × ${it.quantity}</span>
                  <strong>${inr(it.line_total_inr)}</strong>
                </div>
              `).join("")}
              <div style="display:flex;justify-content:space-between;margin-top:8px;padding-top:8px;border-top:1px dashed var(--line);font-weight:800">
                <span>Total</span><span>${inr(o.total_inr)}</span>
              </div>
            </div>
          </div>
        `).join("") : `<div class="empty-state"><h3>No orders yet</h3><p>Your StreetSole orders will appear here after checkout.</p><a href="/shop" data-link class="btn btn-primary">Shop Now</a></div>`}
      </div>

      <div id="acc-tab-addresses" style="display:none">
        <div class="two-col">
          <div style="display:grid;gap:14px">
            ${addresses.length ? addresses.map((a) => `
              <div class="card">
                <div style="display:flex;justify-content:space-between;align-items:start">
                  <div>
                    <span class="badge badge-primary">${escapeHtml(a.label)}</span>
                    ${a.is_default ? `<span class="badge badge-success" style="margin-left:6px">Default</span>` : ""}
                    <h4 style="margin-top:8px">${escapeHtml(a.recipient_name)}</h4>
                    <p style="font-size:14px;color:var(--ink-2);margin-top:4px">${escapeHtml(a.line1)}, ${escapeHtml(a.line2 || "")} ${escapeHtml(a.city)}, ${escapeHtml(a.state)} - ${escapeHtml(a.pincode)}</p>
                    <p style="font-size:13px;color:var(--muted);margin-top:4px">${escapeHtml(a.phone)}</p>
                  </div>
                  <button class="btn btn-sm" style="background:none;color:var(--danger)" data-del-addr="${a.id}">${icon("trash", 15)}</button>
                </div>
              </div>
            `).join("") : `<p style="color:var(--muted)">No saved addresses yet.</p>`}
          </div>
          <form class="card" id="add-addr-form">
            <h3 style="margin-bottom:14px">Add New Address</h3>
            <div class="form-grid">
              <div class="form-group"><label>Label</label><input class="input" name="label" value="Home" /></div>
              <div class="form-group"><label>Recipient Name *</label><input class="input" name="recipient_name" required value="${escapeHtml(state.user.full_name)}" /></div>
            </div>
            <div class="form-group"><label>Phone *</label><input class="input" name="phone" required placeholder="+91 9876543210" /></div>
            <div class="form-group"><label>Address Line 1 *</label><input class="input" name="line1" required placeholder="House / Flat, Street" /></div>
            <div class="form-group"><label>Landmark</label><input class="input" name="line2" /></div>
            <div class="form-grid" style="grid-template-columns:1fr 1fr 1fr">
              <div class="form-group"><label>City *</label><input class="input" name="city" required /></div>
              <div class="form-group"><label>State *</label><input class="input" name="state" required /></div>
              <div class="form-group"><label>Pincode *</label><input class="input" name="pincode" required maxlength="6" /></div>
            </div>
            <label style="display:flex;align-items:center;gap:8px;font-size:13.5px;margin-bottom:14px"><input type="checkbox" name="is_default" checked /> Set as default</label>
            <button type="submit" class="btn btn-primary btn-block">Save Address</button>
          </form>
        </div>
      </div>

      <div id="acc-tab-profile" style="display:none">
        <form class="card" id="profile-form" style="max-width:520px">
          <h3 style="margin-bottom:16px">Update Profile</h3>
          <div class="form-group"><label>Full Name</label><input class="input" name="full_name" required value="${escapeHtml(state.user.full_name)}" /></div>
          <div class="form-group"><label>Email (read-only)</label><input class="input" value="${escapeHtml(state.user.email)}" disabled /></div>
          <div class="form-group"><label>Phone Number</label><input class="input" name="phone" value="${escapeHtml(state.user.phone || "")}" /></div>
          <button type="submit" class="btn btn-primary">Save Changes</button>
        </form>
      </div>
    </section>
  `;

  document.getElementById("btn-logout")?.addEventListener("click", async () => {
    await api.post("/api/auth/logout", {});
    state.user = null;
    await Promise.all([refreshCart(), refreshWishlist()]);
    notify();
    toast("Signed out safely.");
    navigate("/");
  });

  container.querySelectorAll("[data-acc-tab]").forEach((t) => t.addEventListener("click", () => {
    container.querySelectorAll("[data-acc-tab]").forEach((x) => x.classList.remove("active"));
    t.classList.add("active");
    ["orders", "addresses", "profile"].forEach((k) => {
      document.getElementById(`acc-tab-${k}`).style.display = t.dataset.accTab === k ? "block" : "none";
    });
  }));

  document.getElementById("profile-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api.put("/api/auth/profile", { full_name: fd.get("full_name"), phone: fd.get("phone") });
      state.user = res.user;
      notify();
      toast(res.message, "success");
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("add-addr-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.post("/api/addresses", {
        label: fd.get("label"), recipient_name: fd.get("recipient_name"), phone: fd.get("phone"),
        line1: fd.get("line1"), line2: fd.get("line2"), city: fd.get("city"),
        state: fd.get("state"), pincode: fd.get("pincode"), is_default: fd.get("is_default") === "on",
      });
      toast("Address saved!", "success");
      renderAccountPage(container);
    } catch (err) { toast(err.message, "error"); }
  });

  container.querySelectorAll("[data-del-addr]").forEach((b) => b.addEventListener("click", async () => {
    await api.del(`/api/addresses/${b.dataset.delAddr}`);
    toast("Address deleted.");
    renderAccountPage(container);
  }));
}

function renderAuthView(container) {
  container.innerHTML = `
    <section class="container section" style="max-width:520px">
      <div class="card">
        <h1 style="font-size:28px;margin-bottom:6px">Welcome to StreetSole</h1>
        <p style="color:var(--muted);font-size:14px;margin-bottom:20px">Sign in to manage orders, saved addresses, and wishlists.</p>

        <div class="tabs">
          <button class="tab-btn active" data-auth-tab="login">Sign In</button>
          <button class="tab-btn" data-auth-tab="register">Create Account</button>
          <button class="tab-btn" data-auth-tab="forgot">Forgot Password</button>
        </div>

        <form id="login-form">
          <div class="form-group"><label>Email</label><input class="input" type="email" name="email" required placeholder="arjun@streetsole.in" /></div>
          <div class="form-group"><label>Password</label><input class="input" type="password" name="password" required placeholder="••••••••" /></div>
          <button type="submit" class="btn btn-primary btn-block btn-lg">Sign In</button>
          <div class="alert-box alert-info" style="margin-top:16px;font-size:12.5px">
            <strong>Demo Customer:</strong> <code>arjun@streetsole.in</code> / <code>Customer@123</code><br>
            <strong>Demo Admin:</strong> <code>admin@streetsole.in</code> / <code>Admin@12345</code>
          </div>
        </form>

        <form id="register-form" style="display:none">
          <div class="form-group"><label>Full Name</label><input class="input" name="full_name" required placeholder="Priya Sharma" /></div>
          <div class="form-group"><label>Email</label><input class="input" type="email" name="email" required placeholder="priya@example.com" /></div>
          <div class="form-group"><label>Phone Number</label><input class="input" name="phone" placeholder="+91 9876543210" /></div>
          <div class="form-group"><label>Password (6+ chars)</label><input class="input" type="password" name="password" required minlength="6" /></div>
          <button type="submit" class="btn btn-accent btn-block btn-lg">Create StreetSole Account</button>
        </form>

        <div id="forgot-panel" style="display:none">
          <form id="forgot-form">
            <div class="form-group"><label>Account Email</label><input class="input" type="email" name="email" required placeholder="you@example.com" /></div>
            <button type="submit" class="btn btn-dark btn-block">Generate Reset Token</button>
          </form>
          <div id="reset-token-box" style="margin-top:12px"></div>
          <form id="reset-form" style="margin-top:16px;padding-top:16px;border-top:1px solid var(--line-soft)">
            <div class="form-group"><label>Reset Token</label><input class="input" name="token" required id="reset-token-input" /></div>
            <div class="form-group"><label>New Password</label><input class="input" type="password" name="password" required minlength="6" /></div>
            <button type="submit" class="btn btn-primary btn-block">Reset Password</button>
          </form>
        </div>
      </div>
    </section>
  `;

  container.querySelectorAll("[data-auth-tab]").forEach((t) => t.addEventListener("click", () => {
    container.querySelectorAll("[data-auth-tab]").forEach((x) => x.classList.remove("active"));
    t.classList.add("active");
    document.getElementById("login-form").style.display = t.dataset.authTab === "login" ? "block" : "none";
    document.getElementById("register-form").style.display = t.dataset.authTab === "register" ? "block" : "none";
    document.getElementById("forgot-panel").style.display = t.dataset.authTab === "forgot" ? "block" : "none";
  }));

  document.getElementById("login-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api.post("/api/auth/login", { email: fd.get("email"), password: fd.get("password") });
      state.user = res.user;
      await Promise.all([refreshCart(), refreshWishlist()]);
      notify();
      toast(res.message, "success");
      navigate(res.user.role === "admin" ? "/admin" : "/account");
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("register-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api.post("/api/auth/register", {
        full_name: fd.get("full_name"), email: fd.get("email"), phone: fd.get("phone"), password: fd.get("password"),
      });
      state.user = res.user;
      await Promise.all([refreshCart(), refreshWishlist()]);
      notify();
      toast(res.message, "success");
      navigate("/account");
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("forgot-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api.post("/api/auth/forgot-password", { email: fd.get("email") });
      toast(res.message, "success");
      if (res.demoResetToken) {
        document.getElementById("reset-token-box").innerHTML = `<div class="alert-box alert-warn">Dev Reset Token: <code>${escapeHtml(res.demoResetToken)}</code></div>`;
        document.getElementById("reset-token-input").value = res.demoResetToken;
      }
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("reset-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api.post("/api/auth/reset-password", { token: fd.get("token"), password: fd.get("password") });
      toast(res.message, "success");
      container.querySelector("[data-auth-tab='login']")?.click();
    } catch (err) { toast(err.message, "error"); }
  });
}

export async function renderTrackOrderPage(container) {
  const qs = new URLSearchParams(window.location.search);
  const initialOrder = qs.get("order") || "";

  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <span>Order Tracking</span></div>
        <h1>Track Your StreetSole Order</h1>
        <p>Enter your order ID (try demo order <code>SS-2026-1002</code> or <code>SS-2026-1001</code>) to see live dispatch progress.</p>
      </div>
    </section>
    <section class="container section" style="max-width:860px">
      <form class="card" id="track-form" style="display:flex;gap:12px;flex-wrap:wrap;margin-bottom:24px">
        <input class="input" id="track-order-input" style="flex:1;min-width:210px" placeholder="Order Number (e.g. SS-2026-1002)" value="${escapeHtml(initialOrder)}" required />
        <input class="input" id="track-email-input" type="email" style="flex:1;min-width:210px" placeholder="Email (optional for full address)" />
        <button type="submit" class="btn btn-primary">Track Order</button>
      </form>
      <div id="track-result"></div>
    </section>
  `;

  const lookup = async (orderNum, email = "") => {
    const out = document.getElementById("track-result");
    if (!orderNum) return;
    out.innerHTML = `<div class="loader-wrap"><div class="spinner"></div></div>`;
    try {
      const q = new URLSearchParams({ order: orderNum });
      if (email) q.set("email", email);
      const { order } = await api.get(`/api/track?${q.toString()}`);
      const steps = ["confirmed", "packed", "shipped", "out_for_delivery", "delivered"];
      const idx = steps.indexOf(order.order_status);
      const cancelled = ["cancelled", "refunded"].includes(order.order_status);

      out.innerHTML = `
        <div class="card">
          <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
            <div>
              <h2>${escapeHtml(order.order_number)}</h2>
              <p style="color:var(--muted);font-size:13.5px">Placed ${new Date(order.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}</p>
            </div>
            <div style="display:flex;gap:8px">${statusBadge(order.payment_status)} ${statusBadge(order.order_status)}</div>
          </div>

          ${cancelled
            ? `<div class="alert-box alert-danger" style="margin-top:20px">Order status: ${escapeHtml(order.order_status.toUpperCase())}. ${escapeHtml(order.tracking_note)}</div>`
            : `<div class="timeline">
                ${[
                  ["confirmed", "Confirmed", "Order received"],
                  ["packed", "Packed", "Quality checked"],
                  ["shipped", "Shipped", "In transit"],
                  ["out_for_delivery", "Out for Delivery", "Reaching today"],
                  ["delivered", "Delivered", "Enjoy your steps"],
                ].map(([key, label, sub], i) => `
                  <div class="tl-step ${i < idx ? "done" : i === idx ? "current" : ""}">
                    <div class="tl-dot">${i <= idx ? icon("check", 16) : i + 1}</div>
                    <div><strong>${label}</strong><span>${sub}</span></div>
                  </div>
                `).join("")}
              </div>`
          }

          <div class="alert-box alert-info">${escapeHtml(order.tracking_note || "Preparing your order for dispatch.")}</div>
          <div style="border-top:1px solid var(--line-soft);padding-top:14px">
            ${order.items.map((it) => `
              <div style="display:flex;justify-content:space-between;padding:5px 0;font-size:14px">
                <span>${escapeHtml(it.product_name)} (${escapeHtml(it.size_label)}) × ${it.quantity}</span>
                <strong>${inr(it.line_total_inr)}</strong>
              </div>
            `).join("")}
            <div class="summary-row total"><span>Order Total</span><span>${inr(order.total_inr)}</span></div>
          </div>
        </div>
      `;
    } catch (err) {
      out.innerHTML = `<div class="alert-box alert-danger">${escapeHtml(err.message)}</div>`;
    }
  };

  document.getElementById("track-form")?.addEventListener("submit", (e) => {
    e.preventDefault();
    lookup(document.getElementById("track-order-input").value.trim(), document.getElementById("track-email-input").value.trim());
  });
  if (initialOrder) lookup(initialOrder);
}
