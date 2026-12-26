// Shop All, Collections, Category Views, and Product Details Page (PDP)

import { api } from "./api.js";
import { bindProductCardActions, navigate, openModal, productCardHtml, showLoader } from "./components.js";
import { icon, tintClass } from "./icons.js";
import { escapeHtml, inr, quickAddToCart, state, toast, toggleWishlist } from "./state.js";

const COLLECTION_META = {
  all: { title: "Shop All Footwear", desc: "Explore every sneaker, runner, formal derby, sandal, and kid's pair at honest Indian prices." },
  mens: { title: "Men's Collection", desc: "Built for everyday grit, campus style, workouts, and boardroom polish." },
  womens: { title: "Women's Collection", desc: "Featherlight sneakers, soft pastel tones, and cushioned everyday sandals." },
  sports: { title: "Sports & Running Collection", desc: "Engineered mesh runners, high-grip court shoes, and gym stability trainers." },
  casual: { title: "Casual & Sneaker Collection", desc: "Effortless chunky sneakers, canvas essentials, recovery slides, and kids' picks." },
  formal: { title: "Formal Collection", desc: "Sharp derbies and cushioned penny loafers ready for offices and celebrations." },
};

export async function renderShopPage(container, { collection = "all", categorySlug = "" } = {}) {
  showLoader(container);
  const qs = new URLSearchParams(window.location.search);
  const activeCat = categorySlug || qs.get("category") || "";
  const search = qs.get("q") || "";
  const sort = qs.get("sort") || "featured";
  const maxPrice = qs.get("max_price") || "";
  const size = qs.get("size") || "";
  const offer = qs.get("offer") || "";
  const inStock = qs.get("in_stock") || "";

  const apiQs = new URLSearchParams();
  if (collection !== "all" && !activeCat) apiQs.set("collection", collection);
  if (activeCat) apiQs.set("category", activeCat);
  if (search) apiQs.set("q", search);
  if (sort) apiQs.set("sort", sort);
  if (maxPrice) apiQs.set("max_price", maxPrice);
  if (size) apiQs.set("size", size);
  if (offer) apiQs.set("offer", offer);
  if (inStock) apiQs.set("in_stock", inStock);

  const res = await api.get(`/api/products?${apiQs.toString()}`);
  const products = res.products || [];
  const catObj = state.categories.find((c) => c.slug === activeCat);
  const meta = catObj ? { title: catObj.name, desc: catObj.description } : (COLLECTION_META[collection] || COLLECTION_META.all);

  const applyFilter = (updates) => {
    const next = new URLSearchParams(window.location.search);
    Object.entries(updates).forEach(([k, v]) => {
      if (v === "" || v == null) next.delete(k);
      else next.set(k, v);
    });
    const base = categorySlug ? `/category/${categorySlug}` : (collection !== "all" ? `/collections/${collection}` : "/shop");
    navigate(next.toString() ? `${base}?${next.toString()}` : base);
  };

  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <a href="/shop" data-link>Shop</a> / <span>${escapeHtml(meta.title)}</span></div>
        <h1>${escapeHtml(search ? `Search: "${search}"` : meta.title)}</h1>
        <p>${escapeHtml(meta.desc)}</p>
      </div>
    </section>

    <section class="section" style="padding-top:34px">
      <div class="container shop-layout">
        <aside class="filter-panel" aria-label="Product filters">
          <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:6px">
            <strong style="display:flex;align-items:center;gap:6px">${icon("filter", 16)} Filters</strong>
            <button class="btn btn-sm" style="padding:4px 8px;background:none;color:var(--primary)" id="clear-all-filters">Reset</button>
          </div>
          <div class="filter-group">
            <h4>Category</h4>
            <div class="filter-list">
              <a href="/shop" data-link class="chip ${!activeCat && collection === "all" ? "active" : ""}" style="text-align:left">All Footwear</a>
              ${state.categories.map((c) => `
                <a href="/category/${escapeHtml(c.slug)}" data-link class="chip ${activeCat === c.slug ? "active" : ""}" style="text-align:left;display:flex;justify-content:space-between">
                  <span>${escapeHtml(c.name)}</span><span style="opacity:.65">${c.product_count}</span>
                </a>
              `).join("")}
            </div>
          </div>
          <div class="filter-group">
            <h4>Price (₹)</h4>
            <div class="filter-chip-row">
              ${[["", "Any"], ["1000", "Under ₹1,000"], ["1500", "Under ₹1,500"], ["2000", "Under ₹2,000"], ["2500", "Under ₹2,500"]].map(([val, lbl]) => `
                <button class="chip ${maxPrice === val ? "active" : ""}" data-filter-price="${val}">${lbl}</button>
              `).join("")}
            </div>
          </div>
          <div class="filter-group">
            <h4>UK Size</h4>
            <div class="filter-chip-row">
              ${["UK 3", "UK 4", "UK 5", "UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"].map((sz) => `
                <button class="chip ${size === sz ? "active" : ""}" data-filter-size="${sz}">${sz}</button>
              `).join("")}
            </div>
          </div>
          <div class="filter-group">
            <h4>Availability</h4>
            <label style="display:flex;align-items:center;gap:8px;font-size:13.5px;cursor:pointer">
              <input type="checkbox" id="filter-instock" ${inStock === "1" ? "checked" : ""} /> In Stock Only
            </label>
            <label style="display:flex;align-items:center;gap:8px;font-size:13.5px;cursor:pointer;margin-top:8px">
              <input type="checkbox" id="filter-offer" ${offer === "1" ? "checked" : ""} /> Limited-Time Deals
            </label>
          </div>
        </aside>

        <div>
          <div class="shop-toolbar">
            <span style="font-size:14px;color:var(--muted)"><strong>${products.length}</strong> pair(s) found</span>
            <div style="display:flex;align-items:center;gap:10px">
              <label for="sort-select" style="font-size:13px;font-weight:700;color:var(--muted)">Sort:</label>
              <select id="sort-select" class="input" style="width:auto;padding:8px 12px">
                <option value="featured" ${sort === "featured" ? "selected" : ""}>Featured</option>
                <option value="price_asc" ${sort === "price_asc" ? "selected" : ""}>Price: Low to High</option>
                <option value="price_desc" ${sort === "price_desc" ? "selected" : ""}>Price: High to Low</option>
                <option value="newest" ${sort === "newest" ? "selected" : ""}>New Arrivals</option>
                <option value="rating" ${sort === "rating" ? "selected" : ""}>Top Rated</option>
                <option value="discount" ${sort === "discount" ? "selected" : ""}>Biggest Discount</option>
              </select>
            </div>
          </div>

          ${products.length
            ? `<div class="shop-grid">${products.map(productCardHtml).join("")}</div>`
            : `<div class="empty-state">
                <h3>No pairs matched your filters</h3>
                <p>Try clearing a size or price filter, or explore all our trending StreetSole drops.</p>
                <a href="/shop" data-link class="btn btn-primary">Reset Filters</a>
               </div>`
          }
        </div>
      </div>
    </section>
  `;

  bindProductCardActions(container);
  document.getElementById("sort-select")?.addEventListener("change", (e) => applyFilter({ sort: e.target.value }));
  document.getElementById("clear-all-filters")?.addEventListener("click", () => navigate("/shop"));
  document.getElementById("filter-instock")?.addEventListener("change", (e) => applyFilter({ in_stock: e.target.checked ? "1" : "" }));
  document.getElementById("filter-offer")?.addEventListener("change", (e) => applyFilter({ offer: e.target.checked ? "1" : "" }));
  container.querySelectorAll("[data-filter-price]").forEach((b) => b.addEventListener("click", () => applyFilter({ max_price: b.dataset.filterPrice })));
  container.querySelectorAll("[data-filter-size]").forEach((b) => b.addEventListener("click", () => applyFilter({ size: size === b.dataset.filterSize ? "" : b.dataset.filterSize })));
}

export async function renderProductDetailPage(container, slug) {
  showLoader(container);
  let data;
  try {
    data = await api.get(`/api/products/${encodeURIComponent(slug)}`);
  } catch (err) {
    container.innerHTML = `<div class="container section"><div class="empty-state"><h3>Pair Not Found</h3><p>${escapeHtml(err.message)}</p><a href="/shop" data-link class="btn btn-primary">Back to Shop</a></div></div>`;
    return;
  }

  const p = data.product;
  const reviews = data.reviews || [];
  const related = data.related || [];
  document.title = `${p.name} — StreetSole`;

  let selectedColor = p.colors[0]?.name || "";
  let selectedSize = p.variants.find((v) => v.color_name === selectedColor && v.stock_qty > 0)?.size_label || p.sizes[0] || "";
  let qty = 1;
  let activeImgIdx = 0;

  const findVariant = () => p.variants.find((v) => v.color_name === selectedColor && v.size_label === selectedSize) || null;

  const render = () => {
    const activeVariant = findVariant();
    const stock = activeVariant ? Number(activeVariant.stock_qty) : 0;
    const wishSaved = state.wishlistIds.includes(p.id);
    const activeImg = p.images[activeImgIdx] || { image_url: p.primary_image, alt_text: p.name };
    const sizesForColor = p.sizes.map((sz) => {
      const v = p.variants.find((x) => x.color_name === selectedColor && x.size_label === sz);
      return { size: sz, stock: v ? Number(v.stock_qty) : 0 };
    });

    container.innerHTML = `
      <section class="container" style="padding:22px 24px 64px">
        <div class="breadcrumbs">
          <a href="/" data-link>Home</a> /
          <a href="/category/${escapeHtml(p.category_slug)}" data-link>${escapeHtml(p.category_name)}</a> /
          <span>${escapeHtml(p.name)}</span>
        </div>

        <div class="pdp-grid">
          <div class="pdp-gallery">
            <div class="pdp-main-img">
              <img src="${escapeHtml(activeImg.image_url)}" alt="${escapeHtml(activeImg.alt_text || p.name)}" class="${tintClass(activeImg.image_url)}" />
              <div class="pc-badges">
                ${p.discount_percent > 0 ? `<span class="badge badge-accent">${p.discount_percent}% OFF</span>` : ""}
                ${p.is_best_seller ? `<span class="badge badge-volt">Best Seller</span>` : ""}
              </div>
            </div>
            <div class="pdp-thumbs">
              ${p.images.map((im, idx) => `
                <button class="pdp-thumb ${idx === activeImgIdx ? "active" : ""}" data-thumb="${idx}" aria-label="View image ${idx + 1}">
                  <img src="${escapeHtml(im.image_url)}" alt="${escapeHtml(im.alt_text || p.name)}" class="${tintClass(im.image_url)}" />
                </button>
              `).join("")}
            </div>
          </div>

          <div class="pdp-info">
            <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
              <span class="badge badge-primary">${escapeHtml(p.category_name)}</span>
              <span class="pc-rating" style="font-size:14px">${icon("star", 15, true)} <span>${Number(p.rating_avg || 0).toFixed(1)} (${p.rating_count} reviews)</span></span>
              <span style="font-size:12.5px;color:var(--muted)">SKU: ${escapeHtml(p.sku)}</span>
            </div>
            <h1>${escapeHtml(p.name)}</h1>
            <p style="color:var(--ink-2);font-size:15.5px">${escapeHtml(p.short_description)}</p>

            <div class="pdp-price-card">
              <span class="pdp-price">${inr(p.sale_price_inr)}</span>
              ${p.mrp_inr > p.sale_price_inr ? `
                <span class="pdp-mrp">${inr(p.mrp_inr)}</span>
                <span class="pdp-save">You save ${inr(p.savings_inr)} (${p.discount_percent}% off)</span>
              ` : ""}
              <div style="width:100%;font-size:12.5px;color:var(--muted)">Inclusive of all taxes (GST)</div>
            </div>

            <!-- Color Selector -->
            <div style="margin-bottom:16px">
              <div class="option-label"><span>Colour: <strong>${escapeHtml(selectedColor)}</strong></span></div>
              <div style="display:flex;gap:8px;flex-wrap:wrap">
                ${p.colors.map((c) => `
                  <button class="color-btn ${c.name === selectedColor ? "active" : ""}" data-color="${escapeHtml(c.name)}">
                    <span class="swatch-dot" style="background:${escapeHtml(c.hex)}"></span>
                    ${escapeHtml(c.name)}
                  </button>
                `).join("")}
              </div>
            </div>

            <!-- Size Selector -->
            <div>
              <div class="option-label">
                <span>Select Size (India / UK)</span>
                <button type="button" id="open-size-chart" style="background:none;border:none;color:var(--primary);font-weight:700;font-size:13px;text-decoration:underline">Size Chart</button>
              </div>
              <div class="size-grid">
                ${sizesForColor.map((s) => `
                  <button class="size-btn ${s.size === selectedSize ? "active" : ""}" data-size="${escapeHtml(s.size)}" ${s.stock <= 0 ? "disabled" : ""}>
                    ${escapeHtml(s.size)}
                  </button>
                `).join("")}
              </div>
            </div>

            <!-- Availability & Quantity -->
            <div style="display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap;margin-top:6px">
              <div>
                ${stock > 5
                  ? `<span class="badge badge-success">● In Stock (${stock} pairs ready)</span>`
                  : stock > 0
                    ? `<span class="badge badge-warn">● Hurry! Only ${stock} left</span>`
                    : `<span class="badge badge-danger">● Out of Stock</span>`
                }
              </div>
              <div style="display:flex;align-items:center;gap:10px">
                <span style="font-size:13px;font-weight:700">Qty:</span>
                <div class="qty-stepper">
                  <button type="button" id="qty-minus" aria-label="Decrease quantity">−</button>
                  <span>${qty}</span>
                  <button type="button" id="qty-plus" aria-label="Increase quantity">+</button>
                </div>
              </div>
            </div>

            <!-- Action Buttons -->
            <div class="pdp-actions">
              <button class="btn btn-primary btn-lg" id="btn-add-cart" style="flex:1" ${stock <= 0 ? "disabled" : ""}>
                ${icon("bag", 18)} Add to Bag
              </button>
              <button class="btn btn-accent btn-lg" id="btn-buy-now" style="flex:1" ${stock <= 0 ? "disabled" : ""}>
                Buy Now →
              </button>
              <button class="btn btn-outline btn-lg" id="btn-wish-pdp" aria-label="Save to wishlist" style="${wishSaved ? "color:var(--accent);border-color:#fecbba;background:#fff1ed" : ""}">
                ${icon("heart", 19, wishSaved)}
              </button>
            </div>

            <!-- Pincode Delivery Checker -->
            <form class="pincode-box" id="pincode-form">
              <input class="input" id="pincode-input" placeholder="Enter 6-digit pincode" maxlength="6" pattern="[1-9][0-9]{5}" />
              <button class="btn btn-dark btn-sm" type="submit">Check Delivery</button>
            </form>
            <div id="pincode-result" style="font-size:13px;margin-top:6px;color:var(--success);font-weight:600"></div>

            <div class="pdp-perks">
              <div class="perk-box">${icon("truck", 18)} <span><strong>Free Delivery</strong> above ₹999</span></div>
              <div class="perk-box">${icon("refresh", 18)} <span><strong>7-Day Returns</strong> & easy swap</span></div>
              <div class="perk-box">${icon("shield", 18)} <span><strong>Razorpay & COD</strong> supported</span></div>
              <div class="perk-box">${icon("check", 18)} <span><strong>100% Authentic</strong> StreetSole</span></div>
            </div>
          </div>
        </div>

        <!-- Tabs: Description, Material & Care, Reviews -->
        <div class="card" style="margin-top:46px">
          <div class="tabs">
            <button class="tab-btn active" data-pdp-tab="desc">Description & Care</button>
            <button class="tab-btn" data-pdp-tab="reviews">Customer Reviews (${reviews.length})</button>
          </div>
          <div id="pdp-tab-desc">
            <h3 style="margin-bottom:10px">Built for comfort, styled for India.</h3>
            <p style="color:var(--ink-2);line-height:1.75;margin-bottom:18px">${escapeHtml(p.description)}</p>
            <div class="form-grid">
              <div style="background:var(--bg-soft);padding:16px;border-radius:12px">
                <strong>Material & Construction</strong>
                <p style="font-size:14px;color:var(--ink-2);margin-top:6px">${escapeHtml(p.material)}</p>
              </div>
              <div style="background:var(--bg-soft);padding:16px;border-radius:12px">
                <strong>Care Instructions</strong>
                <p style="font-size:14px;color:var(--ink-2);margin-top:6px">${escapeHtml(p.care_instructions)}</p>
              </div>
            </div>
          </div>
          <div id="pdp-tab-reviews" style="display:none">
            <div class="two-col">
              <div>
                ${reviews.length ? reviews.map((r) => `
                  <div style="padding:16px 0;border-bottom:1px solid var(--line-soft)">
                    <div class="review-stars">${Array.from({ length: r.rating }).map(() => icon("star", 14, true)).join("")}</div>
                    <strong style="display:block;margin-top:4px">${escapeHtml(r.title || "Customer Review")}</strong>
                    <p style="color:var(--ink-2);font-size:14px;margin:6px 0">${escapeHtml(r.comment)}</p>
                    <span style="font-size:12px;color:var(--muted)">By ${escapeHtml(r.reviewer_name)} ${r.is_verified_purchase ? "• <b style='color:var(--success)'>Verified Buyer</b>" : ""}</span>
                  </div>
                `).join("") : `<p style="color:var(--muted)">No reviews yet. Be the first to review this pair!</p>`}
              </div>
              <form id="review-form" style="background:var(--bg-soft);padding:20px;border-radius:14px">
                <h4 style="margin-bottom:12px">Write a Review</h4>
                <div class="form-group">
                  <label>Your Name</label>
                  <input class="input" name="reviewer_name" required value="${escapeHtml(state.user?.full_name || "")}" placeholder="e.g. Priya Sharma" />
                </div>
                <div class="form-group">
                  <label>Rating</label>
                  <select class="input" name="rating">
                    <option value="5">★★★★★ — Loved it!</option>
                    <option value="4">★★★★ — Really good</option>
                    <option value="3">★★★ — Decent</option>
                    <option value="2">★★ — Needs work</option>
                    <option value="1">★ — Disappointed</option>
                  </select>
                </div>
                <div class="form-group">
                  <label>Headline</label>
                  <input class="input" name="title" placeholder="Short summary" />
                </div>
                <div class="form-group">
                  <label>Your Experience</label>
                  <textarea class="input" name="comment" required placeholder="How was the fit, comfort, and style?"></textarea>
                </div>
                <button class="btn btn-primary btn-block" type="submit">Submit Review</button>
              </form>
            </div>
          </div>
        </div>

        ${related.length ? `
          <div style="margin-top:54px">
            <div class="section-head"><div><span class="eyebrow">You may also like</span><h2>Related Pairs</h2></div></div>
            <div class="product-grid">${related.map(productCardHtml).join("")}</div>
          </div>
        ` : ""}
      </section>
    `;

    container.querySelectorAll("[data-thumb]").forEach((b) => b.addEventListener("click", () => {
      activeImgIdx = Number(b.dataset.thumb);
      render();
    }));
    container.querySelectorAll("[data-color]").forEach((b) => b.addEventListener("click", () => {
      selectedColor = b.dataset.color;
      const matchImg = p.images.findIndex((i) => i.color_name === selectedColor);
      if (matchImg >= 0) activeImgIdx = matchImg;
      qty = 1;
      render();
    }));
    container.querySelectorAll("[data-size]").forEach((b) => b.addEventListener("click", () => {
      selectedSize = b.dataset.size;
      qty = 1;
      render();
    }));
    document.getElementById("qty-minus")?.addEventListener("click", () => { if (qty > 1) { qty--; render(); } });
    document.getElementById("qty-plus")?.addEventListener("click", () => { if (qty < Math.min(20, stock)) { qty++; render(); } });
    document.getElementById("btn-wish-pdp")?.addEventListener("click", async () => { await toggleWishlist(p.id); render(); });
    document.getElementById("btn-add-cart")?.addEventListener("click", async () => {
      if (!activeVariant) return;
      await quickAddToCart(p.id, activeVariant.id, qty);
    });
    document.getElementById("btn-buy-now")?.addEventListener("click", async () => {
      if (!activeVariant) return;
      const ok = await quickAddToCart(p.id, activeVariant.id, qty);
      if (ok) navigate("/checkout");
    });
    document.getElementById("open-size-chart")?.addEventListener("click", () => {
      openModal("StreetSole UK / India Size Guide", `
        <p style="color:var(--muted);font-size:13.5px;margin-bottom:14px">Measure your foot length from heel to longest toe against a wall. Between sizes? Pick the next size up.</p>
        <div class="table-wrap"><table class="data-table">
          <thead><tr><th>UK / IND</th><th>EU</th><th>US</th><th>Foot Length (cm)</th></tr></thead>
          <tbody>
            <tr><td>UK 5</td><td>38</td><td>6</td><td>23.8 cm</td></tr>
            <tr><td>UK 6</td><td>40</td><td>7</td><td>24.6 cm</td></tr>
            <tr><td>UK 7</td><td>41</td><td>8</td><td>25.4 cm</td></tr>
            <tr><td>UK 8</td><td>42</td><td>9</td><td>26.2 cm</td></tr>
            <tr><td>UK 9</td><td>43</td><td>10</td><td>27.1 cm</td></tr>
            <tr><td>UK 10</td><td>44</td><td>11</td><td>27.9 cm</td></tr>
            <tr><td>UK 11</td><td>45</td><td>12</td><td>28.8 cm</td></tr>
          </tbody>
        </table></div>
      `);
    });
    document.getElementById("pincode-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      const pin = document.getElementById("pincode-input").value.trim();
      const out = document.getElementById("pincode-result");
      if (!/^[1-9][0-9]{5}$/.test(pin)) {
        out.style.color = "var(--danger)";
        out.textContent = "Please enter a valid 6-digit Indian pincode.";
        return;
      }
      const metro = /^(11|40|56|50|60|70|41|38|30)/.test(pin);
      out.style.color = "var(--success)";
      out.textContent = `✓ Deliverable to ${pin}! Est. delivery in ${metro ? "2–3" : "4–6"} business days. Cash on Delivery available.`;
    });
    container.querySelectorAll("[data-pdp-tab]").forEach((t) => t.addEventListener("click", () => {
      container.querySelectorAll("[data-pdp-tab]").forEach((x) => x.classList.remove("active"));
      t.classList.add("active");
      document.getElementById("pdp-tab-desc").style.display = t.dataset.pdpTab === "desc" ? "block" : "none";
      document.getElementById("pdp-tab-reviews").style.display = t.dataset.pdpTab === "reviews" ? "block" : "none";
    }));
    document.getElementById("review-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fd = new FormData(e.target);
      try {
        const res = await api.post(`/api/products/${p.id}/reviews`, {
          reviewer_name: fd.get("reviewer_name"),
          rating: Number(fd.get("rating")),
          title: fd.get("title"),
          comment: fd.get("comment"),
        });
        toast(res.message, "success");
        renderProductDetailPage(container, slug);
      } catch (err) {
        toast(err.message, "error");
      }
    });
    bindProductCardActions(container);
  };

  render();
}
