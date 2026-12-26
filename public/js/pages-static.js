// About Us, Contact Us, Privacy Policy, Terms & Conditions, Return & Refund Policy

import { api } from "./api.js";
import { icon } from "./icons.js";
import { escapeHtml, state, toast } from "./state.js";

export function renderAboutPage(container) {
  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <span>About Us</span></div>
        <h1>About StreetSole</h1>
        <p>${escapeHtml(state.config.tagline)} — Built in India for bold everyday movement.</p>
      </div>
    </section>
    <section class="container section">
      <div class="two-col" style="align-items:center;margin-bottom:44px">
        <div>
          <h2 style="font-size:32px;margin-bottom:14px">Premium feel. Student-friendly prices.</h2>
          <p style="color:var(--ink-2);line-height:1.75;margin-bottom:14px">
            We started StreetSole with one simple frustration: why did stylish, comfortable footwear in India either cost ₹6,000+ or fall apart after one monsoon?
          </p>
          <p style="color:var(--ink-2);line-height:1.75">
            By partnering directly with modern Indian manufacturers and cutting middleman markups, StreetSole brings breathable runners, chunky sneakers, sharp formals, cushioned slides, and durable kids' shoes straight to your doorstep at honest prices starting at ₹599.
          </p>
        </div>
        <img src="/assets/images/hero-banner.jpg" alt="StreetSole craftsmanship" style="border-radius:var(--radius-lg);box-shadow:var(--shadow)" />
      </div>
      <div class="kpi-grid">
        <div class="kpi-card"><span>Happy Customers</span><strong>25,000+</strong><small>Across 180+ Indian cities</small></div>
        <div class="kpi-card"><span>Average Rating</span><strong>4.8 / 5</strong><small>Verified buyer reviews</small></div>
        <div class="kpi-card"><span>Dispatch Speed</span><strong>24 Hours</strong><small>From our Bengaluru hub</small></div>
        <div class="kpi-card"><span>Easy Exchanges</span><strong>7 Days</strong><small>Free doorstep pickup</small></div>
      </div>
    </section>
  `;
}

export function renderContactPage(container) {
  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <span>Contact Us</span></div>
        <h1>We're here to help you step right.</h1>
        <p>Sizing question, bulk college order, or delivery update? Drop our support squad a message.</p>
      </div>
    </section>
    <section class="container section">
      <div class="two-col">
        <form class="card" id="contact-form">
          <h3 style="margin-bottom:16px">Send a Message</h3>
          <div class="form-grid">
            <div class="form-group"><label>Full Name *</label><input class="input" name="name" required value="${escapeHtml(state.user?.full_name || "")}" /></div>
            <div class="form-group"><label>Email *</label><input class="input" type="email" name="email" required value="${escapeHtml(state.user?.email || "")}" /></div>
          </div>
          <div class="form-grid">
            <div class="form-group"><label>Phone</label><input class="input" name="phone" placeholder="+91 9876543210" /></div>
            <div class="form-group"><label>Subject *</label><input class="input" name="subject" required placeholder="Size exchange / Order query" /></div>
          </div>
          <div class="form-group"><label>Message *</label><textarea class="input" name="message" required placeholder="Tell us how we can help..."></textarea></div>
          <button type="submit" class="btn btn-primary btn-lg">Send Message</button>
        </form>
        <div class="card">
          <h3 style="margin-bottom:16px">Reach StreetSole</h3>
          <div style="display:flex;flex-direction:column;gap:16px;font-size:14.5px;color:var(--ink-2)">
            <div style="display:flex;gap:12px">${icon("mail", 20)}<div><strong>Email Support</strong><div>${escapeHtml(state.config.supportEmail)}</div></div></div>
            <div style="display:flex;gap:12px">${icon("phone", 20)}<div><strong>Phone / WhatsApp</strong><div>${escapeHtml(state.config.supportPhone)} (Mon–Sat, 9 AM – 7 PM IST)</div></div></div>
            <div style="display:flex;gap:12px">${icon("mapPin", 20)}<div><strong>Fulfillment Hub</strong><div>${escapeHtml(state.config.warehouseAddress)}</div></div></div>
          </div>
        </div>
      </div>
    </section>
  `;

  document.getElementById("contact-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      const res = await api.post("/api/contact", {
        name: fd.get("name"), email: fd.get("email"), phone: fd.get("phone"),
        subject: fd.get("subject"), message: fd.get("message"),
      });
      toast(res.message, "success");
      e.target.reset();
    } catch (err) { toast(err.message, "error"); }
  });
}

export function renderPolicyPage(container, type) {
  const docs = {
    privacy: {
      title: "Privacy Policy",
      updated: "December 2026",
      body: `
        <h2>1. Information We Collect</h2>
        <p>When you browse StreetSole, create an account, or place an order, we collect your name, email address, Indian phone number, shipping address, and order history to fulfil deliveries and support requests.</p>
        <h2>2. Payment Security</h2>
        <p>Online payments are processed through Razorpay over encrypted HTTPS connections. StreetSole never stores raw credit/debit card numbers, CVVs, or UPI PINs on our servers. All transactions are verified server-side via cryptographic HMAC-SHA256 signatures.</p>
        <h2>3. How We Use Your Data</h2>
        <ul><li>To process, ship, and update you about your footwear orders.</li><li>To prevent fraudulent orders and unauthorized access.</li><li>To send promotional offers only if you opt into our newsletter.</li></ul>
        <h2>4. Contact Our Privacy Team</h2>
        <p>Email <strong>support@streetsole.in</strong> to request data access, updates, or account deletion.</p>
      `,
    },
    terms: {
      title: "Terms and Conditions",
      updated: "December 2026",
      body: `
        <h2>1. General</h2>
        <p>Welcome to StreetSole India. By accessing or purchasing from our platform, you agree to be bound by these terms, applicable Indian e-commerce regulations, and our return policy.</p>
        <h2>2. Pricing & Taxes</h2>
        <p>All prices are listed in Indian Rupees (₹) and are inclusive of applicable Goods and Services Tax (GST). Free shipping applies automatically to orders meeting the minimum cart value shown at checkout.</p>
        <h2>3. Order Confirmation</h2>
        <p>Online orders are confirmed strictly after successful server-side payment verification. In the rare event of a stock discrepancy or pricing error, we reserve the right to cancel and issue a full refund.</p>
        <h2>4. Governing Law</h2>
        <p>These terms are governed by the laws of India, with exclusive jurisdiction in Bengaluru, Karnataka.</p>
      `,
    },
    returns: {
      title: "Return and Refund Policy",
      updated: "December 2026",
      body: `
        <h2>1. Easy 7-Day Returns & Size Exchanges</h2>
        <p>Wrong fit or changed your mind? Request a free doorstep pickup or size exchange within <strong>7 days of delivery</strong> for unworn pairs in their original StreetSole box with tags intact.</p>
        <h2>2. Fast Refunds</h2>
        <ul><li><strong>Prepaid (UPI / Card / NetBanking):</strong> Refunded to your original payment method within 3–5 business days after quality check.</li><li><strong>Cash on Delivery (COD):</strong> Refunded via instant UPI transfer or bank transfer within 48 hours of pickup verification.</li></ul>
        <h2>3. Defective or Wrong Item</h2>
        <p>If you receive a damaged or incorrect pair, contact <strong>support@streetsole.in</strong> within 48 hours with photos for a priority replacement at zero cost.</p>
      `,
    },
  };

  const doc = docs[type] || docs.privacy;
  container.innerHTML = `
    <section class="page-hero">
      <div class="container">
        <div class="breadcrumbs"><a href="/" data-link>Home</a> / <span>${escapeHtml(doc.title)}</span></div>
        <h1>${escapeHtml(doc.title)}</h1>
        <p>Last updated: ${escapeHtml(doc.updated)}</p>
      </div>
    </section>
    <section class="container section">
      <div class="card prose-card">${doc.body}</div>
    </section>
  `;
}
