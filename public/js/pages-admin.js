// Protected Admin Dashboard: KPIs, Revenue Chart, Products CRUD + Upload, Stock, Orders, Customers, Coupons

import { api } from "./api.js";
import { navigate, openModal, showLoader } from "./components.js";
import { icon } from "./icons.js";
import { escapeHtml, inr, state, toast } from "./state.js";

let activeAdminTab = "overview";

export async function renderAdminPage(container) {
  if (!state.user || state.user.role !== "admin") {
    container.innerHTML = `
      <section class="container section" style="max-width:520px">
        <div class="card" style="text-align:center">
          <span class="badge badge-accent">Protected Area</span>
          <h1 style="margin:12px 0 8px">Admin Access Required</h1>
          <p style="color:var(--muted);margin-bottom:20px">Only authorized StreetSole administrators can access store management, stock, orders, and revenue reports.</p>
          <a href="/account" data-link class="btn btn-primary btn-lg">Sign In as Admin</a>
          <p style="font-size:12.5px;color:var(--muted);margin-top:14px">Demo Admin: <code>admin@streetsole.in</code> / <code>Admin@12345</code></p>
        </div>
      </section>
    `;
    return;
  }

  showLoader(container);
  const [dash, prodRes, ordRes, custRes, coupRes, msgRes] = await Promise.all([
    api.get("/api/admin/dashboard"),
    api.get("/api/admin/products"),
    api.get("/api/admin/orders"),
    api.get("/api/admin/customers"),
    api.get("/api/admin/coupons"),
    api.get("/api/admin/messages"),
  ]);

  const kpis = dash.kpis;
  const maxCatRev = Math.max(1, ...dash.category_revenue.map((x) => Number(x.revenue || 0)));

  container.innerHTML = `
    <section class="page-hero">
      <div class="container" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:14px">
        <div>
          <div class="breadcrumbs"><a href="/" data-link>Storefront</a> / <span>Admin Dashboard</span></div>
          <h1>StreetSole Control Center</h1>
          <p>Manage products, uploaded photos, sizes/colours, inventory, orders, refunds, coupons &amp; revenue.</p>
        </div>
        <button class="btn btn-accent" id="btn-new-product">${icon("plus", 16)} Add Product</button>
      </div>
    </section>

    <section class="container section" style="padding-top:26px">
      <div class="tabs">
        ${[
          ["overview", "Overview & Reports"],
          ["products", `Products (${prodRes.products.length})`],
          ["orders", `Orders (${ordRes.orders.length})`],
          ["customers", `Customers (${custRes.customers.length})`],
          ["coupons", `Coupons (${coupRes.coupons.length})`],
          ["messages", `Messages (${msgRes.messages.length})`],
        ].map(([k, lbl]) => `<button class="tab-btn ${activeAdminTab === k ? "active" : ""}" data-adm-tab="${k}">${lbl}</button>`).join("")}
      </div>

      <!-- OVERVIEW -->
      <div id="adm-overview" style="display:${activeAdminTab === "overview" ? "block" : "none"}">
        <div class="kpi-grid">
          <div class="kpi-card"><span>Net Revenue</span><strong>${inr(kpis.total_revenue_inr)}</strong><small>${kpis.active_orders} paid / active orders</small></div>
          <div class="kpi-card"><span>Total Orders</span><strong>${kpis.total_orders}</strong><small>All statuses included</small></div>
          <div class="kpi-card"><span>Active Products</span><strong>${kpis.total_products}</strong><small>${state.categories.length} categories live</small></div>
          <div class="kpi-card"><span>Low Stock Alerts</span><strong style="color:${kpis.low_stock_count ? "var(--danger)" : "var(--success)"}">${kpis.low_stock_count}</strong><small>${kpis.total_customers} registered customers</small></div>
        </div>

        <div class="two-col">
          <div class="card">
            <h3 style="margin-bottom:16px">Revenue by Category (₹)</h3>
            ${dash.category_revenue.length ? `
              <div style="display:flex;flex-direction:column;gap:14px">
                ${dash.category_revenue.map((c) => {
                  const pct = Math.max(4, Math.round((Number(c.revenue) / maxCatRev) * 100));
                  return `
                    <div>
                      <div style="display:flex;justify-content:space-between;font-size:13.5px;margin-bottom:5px">
                        <strong>${escapeHtml(c.category_name || "Footwear")}</strong>
                        <span>${inr(c.revenue)} (${c.units} sold)</span>
                      </div>
                      <div style="height:10px;background:var(--bg-soft);border-radius:99px;overflow:hidden">
                        <div style="width:${pct}%;height:100%;background:linear-gradient(90deg,var(--primary),var(--accent));border-radius:99px"></div>
                      </div>
                    </div>
                  `;
                }).join("")}
              </div>
            ` : `<p style="color:var(--muted)">Orders will populate this chart automatically.</p>`}
          </div>

          <div class="card">
            <h3 style="margin-bottom:14px">Low Stock Variants (≤ 5)</h3>
            ${dash.low_stock.length ? dash.low_stock.map((ls) => `
              <div style="display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid var(--line-soft);font-size:13px">
                <div>
                  <strong>${escapeHtml(ls.product_name)}</strong>
                  <div style="color:var(--muted)">${escapeHtml(ls.size_label)} • ${escapeHtml(ls.color_name)}</div>
                </div>
                <span class="badge ${ls.stock_qty <= 2 ? "badge-danger" : "badge-warn"}">${ls.stock_qty} left</span>
              </div>
            `).join("") : `<p style="color:var(--success);font-weight:700">All variants are well stocked!</p>`}
          </div>
        </div>
      </div>

      <!-- PRODUCTS -->
      <div id="adm-products" style="display:${activeAdminTab === "products" ? "block" : "none"}">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Product</th><th>Category</th><th>MRP / Sale</th><th>Stock</th><th>Flags</th><th>Actions</th></tr></thead>
            <tbody>
              ${prodRes.products.map((p) => `
                <tr>
                  <td>
                    <div style="display:flex;align-items:center;gap:10px">
                      <img src="${escapeHtml(p.primary_image)}" alt="" style="width:44px;height:44px;border-radius:8px;object-fit:cover" />
                      <div><strong>${escapeHtml(p.name)}</strong><div style="font-size:12px;color:var(--muted)">${escapeHtml(p.sku)}</div></div>
                    </div>
                  </td>
                  <td>${escapeHtml(p.category_name)}</td>
                  <td><del style="color:var(--muted)">${inr(p.mrp_inr)}</del> <strong>${inr(p.sale_price_inr)}</strong></td>
                  <td><span class="badge ${p.total_stock < 10 ? "badge-warn" : "badge-success"}">${p.total_stock} pcs</span></td>
                  <td>
                    ${p.is_trending ? `<span class="badge badge-primary">Trend</span> ` : ""}
                    ${p.is_limited_offer ? `<span class="badge badge-accent">Deal</span>` : ""}
                  </td>
                  <td style="white-space:nowrap">
                    <button class="btn btn-outline btn-sm" data-edit-stock="${p.id}">Stock</button>
                    <button class="btn btn-outline btn-sm" data-edit-prod="${p.id}">Edit</button>
                    <button class="btn btn-sm" style="background:none;color:var(--danger)" data-del-prod="${p.id}">${icon("trash", 15)}</button>
                  </td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <!-- ORDERS -->
      <div id="adm-orders" style="display:${activeAdminTab === "orders" ? "block" : "none"}">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Order</th><th>Customer</th><th>Amount</th><th>Payment</th><th>Status & Tracking</th><th>Save</th></tr></thead>
            <tbody>
              ${ordRes.orders.map((o) => `
                <tr>
                  <td><strong>${escapeHtml(o.order_number)}</strong><div style="font-size:11.5px;color:var(--muted)">${new Date(o.created_at).toLocaleDateString("en-IN")}</div></td>
                  <td>${escapeHtml(o.customer_name)}<div style="font-size:12px;color:var(--muted)">${escapeHtml(o.customer_email)}</div></td>
                  <td><strong>${inr(o.total_inr)}</strong><div style="font-size:11.5px;color:var(--muted)">${escapeHtml(o.payment_method.toUpperCase())}</div></td>
                  <td><span class="badge ${o.payment_status === "paid" ? "badge-success" : o.payment_status === "failed" || o.payment_status === "cancelled" ? "badge-danger" : "badge-warn"}">${escapeHtml(o.payment_status)}</span></td>
                  <td>
                    <select class="input" style="padding:6px 10px;font-size:12.5px;margin-bottom:5px" data-ord-status="${o.id}">
                      ${["pending", "confirmed", "packed", "shipped", "out_for_delivery", "delivered", "cancelled", "refunded"].map((s) => `<option value="${s}" ${o.order_status === s ? "selected" : ""}>${s}</option>`).join("")}
                    </select>
                    <input class="input" style="padding:5px 8px;font-size:12px" data-ord-note="${o.id}" value="${escapeHtml(o.tracking_note)}" placeholder="AWB / tracking note" />
                  </td>
                  <td><button class="btn btn-primary btn-sm" data-save-ord="${o.id}">Update</button></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <!-- CUSTOMERS -->
      <div id="adm-customers" style="display:${activeAdminTab === "customers" ? "block" : "none"}">
        <div class="table-wrap">
          <table class="data-table">
            <thead><tr><th>Name</th><th>Email</th><th>Phone</th><th>Role</th><th>Orders</th><th>Lifetime Spend</th></tr></thead>
            <tbody>
              ${custRes.customers.map((c) => `
                <tr>
                  <td><strong>${escapeHtml(c.full_name)}</strong></td>
                  <td>${escapeHtml(c.email)}</td>
                  <td>${escapeHtml(c.phone || "—")}</td>
                  <td><span class="badge ${c.role === "admin" ? "badge-accent" : "badge-primary"}">${escapeHtml(c.role)}</span></td>
                  <td>${c.order_count}</td>
                  <td><strong>${inr(c.lifetime_spend_inr)}</strong></td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </div>

      <!-- COUPONS -->
      <div id="adm-coupons" style="display:${activeAdminTab === "coupons" ? "block" : "none"}">
        <div class="two-col">
          <div class="table-wrap">
            <table class="data-table">
              <thead><tr><th>Code</th><th>Discount</th><th>Min Order</th><th>Used</th><th></th></tr></thead>
              <tbody>
                ${coupRes.coupons.map((c) => `
                  <tr>
                    <td><strong>${escapeHtml(c.code)}</strong><div style="font-size:12px;color:var(--muted)">${escapeHtml(c.description)}</div></td>
                    <td>${c.discount_type === "percent" ? `${c.discount_value}%` : inr(c.discount_value)}</td>
                    <td>${inr(c.min_order_inr)}</td>
                    <td>${c.used_count}</td>
                    <td><button class="btn btn-sm" style="background:none;color:var(--danger)" data-del-coupon="${c.id}">${icon("trash", 15)}</button></td>
                  </tr>
                `).join("")}
              </tbody>
            </table>
          </div>
          <form class="card" id="new-coupon-form">
            <h3 style="margin-bottom:12px">Create Coupon</h3>
            <div class="form-group"><label>Code</label><input class="input" name="code" required placeholder="MONSOON250" style="text-transform:uppercase" /></div>
            <div class="form-group"><label>Description</label><input class="input" name="description" required placeholder="Flat ₹250 off monsoon picks" /></div>
            <div class="form-grid">
              <div class="form-group"><label>Type</label><select class="input" name="discount_type"><option value="percent">Percent (%)</option><option value="flat">Flat (₹)</option></select></div>
              <div class="form-group"><label>Value</label><input class="input" type="number" name="discount_value" required value="10" /></div>
            </div>
            <div class="form-group"><label>Min Order (₹)</label><input class="input" type="number" name="min_order_inr" value="1000" /></div>
            <button type="submit" class="btn btn-primary btn-block">Add Coupon</button>
          </form>
        </div>
      </div>

      <!-- MESSAGES -->
      <div id="adm-messages" style="display:${activeAdminTab === "messages" ? "block" : "none"}">
        ${msgRes.messages.length ? msgRes.messages.map((m) => `
          <div class="card" style="margin-bottom:12px">
            <strong>${escapeHtml(m.subject)}</strong>
            <div style="font-size:12.5px;color:var(--muted);margin:4px 0">From ${escapeHtml(m.name)} (${escapeHtml(m.email)}) • ${new Date(m.created_at).toLocaleString("en-IN")}</div>
            <p style="font-size:14px;color:var(--ink-2)">${escapeHtml(m.message)}</p>
          </div>
        `).join("") : `<div class="empty-state"><h3>No contact messages yet</h3></div>`}
      </div>
    </section>
  `;

  container.querySelectorAll("[data-adm-tab]").forEach((t) => t.addEventListener("click", () => {
    activeAdminTab = t.dataset.admTab;
    renderAdminPage(container);
  }));

  document.getElementById("btn-new-product")?.addEventListener("click", () => openProductModal(null, container));
  container.querySelectorAll("[data-edit-prod]").forEach((b) => b.addEventListener("click", () => {
    const p = prodRes.products.find((x) => x.id === Number(b.dataset.editProd));
    openProductModal(p, container);
  }));
  container.querySelectorAll("[data-del-prod]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("Delete this product permanently?")) return;
    await api.del(`/api/admin/products/${b.dataset.delProd}`);
    toast("Product removed.");
    renderAdminPage(container);
  }));
  container.querySelectorAll("[data-edit-stock]").forEach((b) => b.addEventListener("click", () => {
    const p = prodRes.products.find((x) => x.id === Number(b.dataset.editStock));
    const close = openModal(`Manage Stock — ${p.name}`, `
      <div class="table-wrap"><table class="data-table">
        <thead><tr><th>Size</th><th>Colour</th><th>Stock</th><th>Save</th></tr></thead>
        <tbody>
          ${p.variants.map((v) => `
            <tr>
              <td>${escapeHtml(v.size_label)}</td>
              <td>${escapeHtml(v.color_name)}</td>
              <td><input class="input" type="number" min="0" style="width:90px;padding:6px 8px" id="stk-${v.id}" value="${v.stock_qty}" /></td>
              <td><button class="btn btn-primary btn-sm" data-save-stk="${v.id}">Save</button></td>
            </tr>
          `).join("")}
        </tbody>
      </table></div>
    `, true);
    document.querySelectorAll("[data-save-stk]").forEach((sb) => sb.addEventListener("click", async () => {
      const id = sb.dataset.saveStk;
      const qty = Number(document.getElementById(`stk-${id}`).value);
      await api.put(`/api/admin/variants/${id}`, { stock_qty: qty });
      toast("Stock updated!", "success");
      close();
      renderAdminPage(container);
    }));
  }));

  container.querySelectorAll("[data-save-ord]").forEach((b) => b.addEventListener("click", async () => {
    const id = b.dataset.saveOrd;
    const status = container.querySelector(`[data-ord-status="${id}"]`).value;
    const note = container.querySelector(`[data-ord-note="${id}"]`).value;
    try {
      await api.patch(`/api/admin/orders/${id}/status`, { order_status: status, tracking_note: note });
      toast("Order status updated!", "success");
      renderAdminPage(container);
    } catch (err) { toast(err.message, "error"); }
  }));

  document.getElementById("new-coupon-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api.post("/api/admin/coupons", {
        code: fd.get("code"), description: fd.get("description"),
        discount_type: fd.get("discount_type"), discount_value: Number(fd.get("discount_value")),
        min_order_inr: Number(fd.get("min_order_inr")),
      });
      toast("Coupon created!", "success");
      renderAdminPage(container);
    } catch (err) { toast(err.message, "error"); }
  });
  container.querySelectorAll("[data-del-coupon]").forEach((b) => b.addEventListener("click", async () => {
    await api.del(`/api/admin/coupons/${b.dataset.delCoupon}`);
    toast("Coupon deleted.");
    renderAdminPage(container);
  }));
}

function openProductModal(existing, parentContainer) {
  let uploadedUrl = existing?.primary_image || "/assets/images/sneaker-cobalt.jpg";
  const close = openModal(
    existing ? `Edit: ${existing.name}` : "Add New Footwear Product",
    `
      <form id="prod-crud-form">
        <div class="form-grid">
          <div class="form-group"><label>Product Name *</label><input class="input" name="name" required value="${escapeHtml(existing?.name || "")}" /></div>
          <div class="form-group"><label>Category *</label>
            <select class="input" name="category_id">
              ${state.categories.map((c) => `<option value="${c.id}" ${existing?.category_id === c.id ? "selected" : ""}>${escapeHtml(c.name)}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="form-grid" style="grid-template-columns:1fr 1fr 1fr">
          <div class="form-group"><label>MRP (₹) *</label><input class="input" type="number" name="mrp_inr" required value="${existing?.mrp_inr || 2499}" /></div>
          <div class="form-group"><label>Sale Price (₹) *</label><input class="input" type="number" name="sale_price_inr" required value="${existing?.sale_price_inr || 1499}" /></div>
          <div class="form-group"><label>Gender</label>
            <select class="input" name="gender">
              ${["unisex", "men", "women", "kids"].map((g) => `<option value="${g}" ${existing?.gender === g ? "selected" : ""}>${g}</option>`).join("")}
            </select>
          </div>
        </div>
        <div class="form-group"><label>Short Description</label><input class="input" name="short_description" value="${escapeHtml(existing?.short_description || "")}" /></div>
        <div class="form-group"><label>Full Description</label><textarea class="input" name="description">${escapeHtml(existing?.description || "")}</textarea></div>
        <div class="form-group">
          <label>Upload Product Photograph (PNG/JPG/WEBP, max 5 MB)</label>
          <div style="display:flex;align-items:center;gap:12px">
            <img id="prod-img-preview" src="${escapeHtml(uploadedUrl)}" style="width:60px;height:60px;border-radius:10px;object-fit:cover;border:1px solid var(--line)" />
            <input type="file" id="prod-img-file" accept="image/png,image/jpeg,image/webp" />
          </div>
        </div>
        ${!existing ? `
          <div class="form-grid" style="grid-template-columns:1fr 1fr 1fr">
            <div class="form-group"><label>Sizes (comma sep)</label><input class="input" name="sizes" value="UK 7,UK 8,UK 9,UK 10" /></div>
            <div class="form-group"><label>Colour Name</label><input class="input" name="color_name" value="White Cobalt" /></div>
            <div class="form-group"><label>Initial Stock/Size</label><input class="input" type="number" name="stock_qty" value="12" /></div>
          </div>
        ` : ""}
        <div style="display:flex;gap:16px;flex-wrap:wrap;margin:10px 0 18px;font-size:13.5px">
          <label><input type="checkbox" name="is_trending" ${existing?.is_trending ? "checked" : ""} /> Trending</label>
          <label><input type="checkbox" name="is_best_seller" ${existing?.is_best_seller ? "checked" : ""} /> Best Seller</label>
          <label><input type="checkbox" name="is_new_arrival" ${existing ? (existing.is_new_arrival ? "checked" : "") : "checked"} /> New Arrival</label>
          <label><input type="checkbox" name="is_limited_offer" ${existing?.is_limited_offer ? "checked" : ""} /> Limited Deal</label>
        </div>
        <button type="submit" class="btn btn-primary btn-block btn-lg">${existing ? "Save Changes" : "Publish Product"}</button>
      </form>
    `,
    true
  );

  document.getElementById("prod-img-file")?.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.uploadImage(file);
      uploadedUrl = res.url;
      document.getElementById("prod-img-preview").src = uploadedUrl;
      toast("Photo uploaded!", "success");
    } catch (err) { toast(err.message, "error"); }
  });

  document.getElementById("prod-crud-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    const payload = {
      name: fd.get("name"),
      category_id: Number(fd.get("category_id")),
      mrp_inr: Number(fd.get("mrp_inr")),
      sale_price_inr: Number(fd.get("sale_price_inr")),
      gender: fd.get("gender"),
      short_description: fd.get("short_description"),
      description: fd.get("description"),
      images: [uploadedUrl],
      is_trending: fd.get("is_trending") === "on",
      is_best_seller: fd.get("is_best_seller") === "on",
      is_new_arrival: fd.get("is_new_arrival") === "on",
      is_limited_offer: fd.get("is_limited_offer") === "on",
    };
    if (!existing) {
      payload.sizes = String(fd.get("sizes") || "UK 7,UK 8,UK 9").split(",").map((s) => s.trim()).filter(Boolean);
      payload.color_name = fd.get("color_name") || "Classic Black";
      payload.stock_qty = Number(fd.get("stock_qty") || 10);
    }
    try {
      if (existing) await api.put(`/api/admin/products/${existing.id}`, payload);
      else await api.post("/api/admin/products", payload);
      close();
      toast(existing ? "Product updated!" : "Product created!", "success");
      renderAdminPage(parentContainer);
    } catch (err) { toast(err.message, "error"); }
  });
}
