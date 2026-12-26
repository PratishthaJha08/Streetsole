// StreetSole Homepage — Vibrant, Energetic, Affordable Indian Footwear Storefront

import { api } from "./api.js";
import { bindProductCardActions, productCardHtml, showLoader } from "./components.js";
import { icon, tintClass } from "./icons.js";
import { escapeHtml, state, toast } from "./state.js";

let countdownTimer = null;

export async function renderHomePage(container) {
  if (countdownTimer) { clearInterval(countdownTimer); countdownTimer = null; }
  showLoader(container);

  const [trendRes, bestRes, newRes, offerRes, revRes] = await Promise.all([
    api.get("/api/products?trending=1&limit=4"),
    api.get("/api/products?bestseller=1&limit=4"),
    api.get("/api/products?new_arrival=1&limit=4"),
    api.get("/api/products?offer=1&limit=4"),
    api.get("/api/reviews/featured"),
  ]);

  const categories = state.categories || [];
  const trending = trendRes.products || [];
  const bestSellers = bestRes.products || [];
  const newArrivals = newRes.products || [];
  const offers = offerRes.products || [];
  const reviews = revRes.reviews || [];

  container.innerHTML = `
    <!-- Hero Banner -->
    <section class="hero">
      <img src="/assets/images/hero-banner.jpg" alt="StreetSole dynamic sneakers" class="hero-media" />
      <div class="hero-scrim"></div>
      <div class="container">
        <div class="hero-content">
          <div class="hero-pill"><span class="dot"></span> Fresh Drop 2026 • Starting at ₹599</div>
          <h1>Discover Your <span>Perfect Step</span></h1>
          <p class="hero-sub">
            Bold, ultra-comfortable footwear built for Indian students, creators, and families. High-energy design without the luxury markup.
          </p>
          <div class="hero-ctas">
            <a href="/shop" data-link class="btn btn-accent btn-lg">Shop Now ${icon("arrowRight", 18)}</a>
            <a href="/collections/sports" data-link class="btn btn-outline btn-lg" style="background:rgba(255,255,255,0.85)">Explore Sports</a>
          </div>
          <div class="hero-stats">
            <div class="hero-stat"><strong>4.8★</strong><span>25,000+ Happy Feet</span></div>
            <div class="hero-stat"><strong>10+</strong><span>Footwear Categories</span></div>
            <div class="hero-stat"><strong>₹999</strong><span>Free Express Shipping</span></div>
          </div>
        </div>
      </div>
    </section>

    <!-- Trust Strip -->
    <section class="trust-strip">
      <div class="container trust-grid">
        <div class="trust-item"><div class="trust-icon">${icon("truck", 20)}</div><div><strong>Fast Pan-India Delivery</strong><span>Free above ₹999 • 2–5 days</span></div></div>
        <div class="trust-item"><div class="trust-icon">${icon("shield", 20)}</div><div><strong>100% Secure Payments</strong><span>UPI, Cards, NetBanking & COD</span></div></div>
        <div class="trust-item"><div class="trust-icon">${icon("refresh", 20)}</div><div><strong>7-Day Easy Returns</strong><span>Instant size swaps & refunds</span></div></div>
        <div class="trust-item"><div class="trust-icon">${icon("tag", 20)}</div><div><strong>Honest Indian Pricing</strong><span>Direct from factory to street</span></div></div>
      </div>
    </section>

    <!-- Shop by Category -->
    <section class="section">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">Explore every stride</span>
            <h2>Shop by Category</h2>
            <p>All 10 footwear essentials curated for campus, gym, office, and weekends.</p>
          </div>
          <a href="/shop" data-link class="link-arrow">View All ${icon("arrowRight", 16)}</a>
        </div>
        <div class="cat-grid">
          ${categories.map((c) => `
            <a href="/category/${escapeHtml(c.slug)}" data-link class="cat-card">
              <div class="cat-img">
                <img src="${escapeHtml(c.image_url)}" alt="${escapeHtml(c.name)}" class="${tintClass(c.slug)}" loading="lazy" />
              </div>
              <div class="cat-body">
                <strong>${escapeHtml(c.name)}</strong>
                <span>${c.product_count} pairs</span>
              </div>
            </a>
          `).join("")}
        </div>
      </div>
    </section>

    <!-- Trending Products -->
    <section class="section section-soft">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">🔥 Moving fast right now</span>
            <h2>Trending Products</h2>
            <p>Most-wishlisted sneakers, runners, and slides across India this week.</p>
          </div>
          <a href="/shop?sort=featured" data-link class="link-arrow">Shop Trending ${icon("arrowRight", 16)}</a>
        </div>
        <div class="product-grid">${trending.map(productCardHtml).join("")}</div>
      </div>
    </section>

    <!-- Dual Collection Banners -->
    <section class="section">
      <div class="container">
        <div class="dual-banners">
          <a href="/collections/mens" data-link class="col-banner">
            <img src="/assets/images/sneaker-cobalt.jpg" alt="Men's Footwear Collection" />
            <div class="col-banner-scrim"></div>
            <div class="col-banner-body">
              <h3>Men's Collection</h3>
              <p>Street sneakers, crisp formals & daily runners under ₹2,199.</p>
              <span class="btn btn-volt btn-sm">Shop Men ${icon("arrowRight", 15)}</span>
            </div>
          </a>
          <a href="/collections/womens" data-link class="col-banner">
            <img src="/assets/images/womens-lilac.jpg" alt="Women's Footwear Collection" />
            <div class="col-banner-scrim"></div>
            <div class="col-banner-body">
              <h3>Women's Collection</h3>
              <p>Cloud-soft lilac sneakers, airy runners & chic everyday sandals.</p>
              <span class="btn btn-accent btn-sm">Shop Women ${icon("arrowRight", 15)}</span>
            </div>
          </a>
        </div>
      </div>
    </section>

    <!-- Best Sellers -->
    <section class="section" style="padding-top:16px">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">⭐ Community favourites</span>
            <h2>Best Sellers</h2>
            <p>Top-rated StreetSole pairs loved by thousands of repeat shoppers.</p>
          </div>
          <a href="/shop?sort=rating" data-link class="link-arrow">See Top Rated ${icon("arrowRight", 16)}</a>
        </div>
        <div class="product-grid">${bestSellers.map(productCardHtml).join("")}</div>
      </div>
    </section>

    <!-- Limited-Time Offers Banner -->
    <section class="section" style="padding-top:10px">
      <div class="container">
        <div class="promo-split">
          <div class="promo-split-text">
            <span class="badge badge-volt">⚡ Flash Drop</span>
            <h2>Limited-Time Offers — Up to 50% Off</h2>
            <p>Grab festive-ready drops before sizes run out. Stack code <strong style="color:var(--volt)">WELCOME10</strong> for an extra 10% off at checkout!</p>
            <div class="countdown" id="offer-countdown">
              <div class="cd-box"><strong id="cd-h">11</strong><span>Hours</span></div>
              <div class="cd-box"><strong id="cd-m">42</strong><span>Mins</span></div>
              <div class="cd-box"><strong id="cd-s">18</strong><span>Secs</span></div>
            </div>
            <a href="/shop?offer=1" data-link class="btn btn-volt btn-lg">Grab Deals Now ${icon("arrowRight", 18)}</a>
          </div>
          <div class="promo-split-media">
            <img src="/assets/images/running-coral.jpg" alt="Limited-Time Running Shoe Deal" />
          </div>
        </div>
      </div>
    </section>

    <!-- Limited Offers Grid -->
    <section class="section section-soft">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">⏰ Don't miss out</span>
            <h2>Deals of the Week</h2>
          </div>
          <a href="/shop?sort=discount" data-link class="link-arrow">All Discounts ${icon("arrowRight", 16)}</a>
        </div>
        <div class="product-grid">${offers.map(productCardHtml).join("")}</div>
      </div>
    </section>

    <!-- New Arrivals -->
    <section class="section">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">✨ Just landed</span>
            <h2>New Arrivals</h2>
            <p>Fresh colorways and featherlight silhouettes added this season.</p>
          </div>
          <a href="/shop?sort=newest" data-link class="link-arrow">Explore New ${icon("arrowRight", 16)}</a>
        </div>
        <div class="product-grid">${newArrivals.map(productCardHtml).join("")}</div>
      </div>
    </section>

    <!-- Customer Reviews -->
    <section class="section section-soft">
      <div class="container">
        <div class="section-head">
          <div>
            <span class="eyebrow">💬 Real stories</span>
            <h2>Customer Reviews</h2>
            <p>Why students, runners, and professionals across India love StreetSole.</p>
          </div>
        </div>
        <div class="reviews-grid">
          ${reviews.slice(0, 6).map((r) => `
            <div class="review-card">
              <div class="review-stars">${Array.from({ length: r.rating }).map(() => icon("star", 15, true)).join("")}</div>
              <h4>${escapeHtml(r.title || "Loved these shoes!")}</h4>
              <p>"${escapeHtml(r.comment)}"</p>
              <div class="review-author">
                <div>
                  <strong>${escapeHtml(r.reviewer_name)}</strong>
                  <div style="font-size:12px;color:var(--muted)">${escapeHtml(r.product_name)}</div>
                </div>
                ${r.is_verified_purchase ? `<span>${icon("check", 13)} Verified</span>` : ""}
              </div>
            </div>
          `).join("")}
        </div>
      </div>
    </section>

    <!-- Newsletter Subscription -->
    <section class="section">
      <div class="container">
        <div class="newsletter-box">
          <div>
            <h2>Join the StreetSole Club</h2>
            <p>Unlock early access to limited sneaker drops, member-only deals, and flat ₹200 off your next order.</p>
          </div>
          <form class="newsletter-form" id="home-newsletter-form">
            <input type="email" id="home-newsletter-email" placeholder="Enter your email address" required aria-label="Email address" />
            <button type="submit" class="btn btn-dark">Subscribe</button>
          </form>
        </div>
      </div>
    </section>
  `;

  bindProductCardActions(container);

  // Live ticking offer countdown
  const endAt = Date.now() + (11 * 3600 + 42 * 60 + 18) * 1000;
  const tick = () => {
    const rem = Math.max(0, Math.floor((endAt - Date.now()) / 1000));
    const h = document.getElementById("cd-h");
    const m = document.getElementById("cd-m");
    const s = document.getElementById("cd-s");
    if (!h) { clearInterval(countdownTimer); return; }
    h.textContent = String(Math.floor(rem / 3600)).padStart(2, "0");
    m.textContent = String(Math.floor((rem % 3600) / 60)).padStart(2, "0");
    s.textContent = String(rem % 60).padStart(2, "0");
  };
  countdownTimer = setInterval(tick, 1000);

  document.getElementById("home-newsletter-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const input = document.getElementById("home-newsletter-email");
    try {
      const res = await api.post("/api/newsletter", { email: input.value.trim() });
      toast(res.message, "success");
      input.value = "";
    } catch (err) {
      toast(err.message, "error");
    }
  });
}
