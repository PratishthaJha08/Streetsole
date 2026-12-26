// StreetSole Main SPA Router & App Bootstrap

import { renderAccountPage, renderTrackOrderPage } from "./pages-account.js";
import { renderAdminPage } from "./pages-admin.js";
import { renderCartPage, renderCheckoutPage, renderPaymentFailurePage, renderPaymentSuccessPage, renderWishlistPage } from "./pages-checkout.js";
import { renderHomePage } from "./pages-home.js";
import { renderProductDetailPage, renderShopPage } from "./pages-shop.js";
import { renderAboutPage, renderContactPage, renderPolicyPage } from "./pages-static.js";
import { navigate, renderFooter, renderHeader } from "./components.js";
import { bootstrapState, subscribe } from "./state.js";

function setPageTitle(title) {
  document.title = title ? `${title} — StreetSole` : "StreetSole — Your Style. Your Steps. Your Way.";
}

async function route() {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  const main = document.getElementById("main-content");
  if (!main) return;

  renderHeader(path);
  renderFooter();
  window.scrollTo({ top: 0, behavior: "instant" });

  // Match all 20+ StreetSole pages
  if (path === "/") {
    setPageTitle("");
    await renderHomePage(main);
  } else if (path === "/shop") {
    setPageTitle("Shop All Footwear");
    await renderShopPage(main, { collection: "all" });
  } else if (path === "/collections/mens") {
    setPageTitle("Men's Collection");
    await renderShopPage(main, { collection: "mens" });
  } else if (path === "/collections/womens") {
    setPageTitle("Women's Collection");
    await renderShopPage(main, { collection: "womens" });
  } else if (path === "/collections/sports") {
    setPageTitle("Sports & Running Collection");
    await renderShopPage(main, { collection: "sports" });
  } else if (path === "/collections/casual") {
    setPageTitle("Casual & Sneakers Collection");
    await renderShopPage(main, { collection: "casual" });
  } else if (path === "/collections/formal") {
    setPageTitle("Formal Collection");
    await renderShopPage(main, { collection: "formal" });
  } else if (path.startsWith("/category/")) {
    const slug = decodeURIComponent(path.slice("/category/".length));
    setPageTitle("Category");
    await renderShopPage(main, { categorySlug: slug });
  } else if (path.startsWith("/product/")) {
    const slug = decodeURIComponent(path.slice("/product/".length));
    await renderProductDetailPage(main, slug);
  } else if (path === "/cart") {
    setPageTitle("Shopping Cart");
    await renderCartPage(main);
  } else if (path === "/wishlist") {
    setPageTitle("Wishlist");
    await renderWishlistPage(main);
  } else if (path === "/checkout") {
    setPageTitle("Checkout");
    await renderCheckoutPage(main);
  } else if (path === "/payment-success") {
    setPageTitle("Order Confirmed");
    await renderPaymentSuccessPage(main);
  } else if (path === "/payment-failure") {
    setPageTitle("Payment Failed");
    await renderPaymentFailurePage(main);
  } else if (path === "/account") {
    setPageTitle("My Account");
    await renderAccountPage(main);
  } else if (path === "/track-order") {
    setPageTitle("Order Tracking");
    await renderTrackOrderPage(main);
  } else if (path === "/about") {
    setPageTitle("About Us");
    renderAboutPage(main);
  } else if (path === "/contact") {
    setPageTitle("Contact Us");
    renderContactPage(main);
  } else if (path === "/privacy-policy") {
    setPageTitle("Privacy Policy");
    renderPolicyPage(main, "privacy");
  } else if (path === "/terms") {
    setPageTitle("Terms & Conditions");
    renderPolicyPage(main, "terms");
  } else if (path === "/returns-policy") {
    setPageTitle("Return & Refund Policy");
    renderPolicyPage(main, "returns");
  } else if (path === "/admin") {
    setPageTitle("Admin Dashboard");
    await renderAdminPage(main);
  } else {
    setPageTitle("Page Not Found");
    main.innerHTML = `
      <section class="container section">
        <div class="empty-state">
          <h1>404 — Wrong Turn</h1>
          <p>We couldn't find that StreetSole page. Let's get you back on track.</p>
          <a href="/" data-link class="btn btn-primary">Back to Home</a>
        </div>
      </section>
    `;
  }
}

// Intercept internal [data-link] anchor clicks for fast SPA navigation
document.addEventListener("click", (e) => {
  const link = e.target.closest("a[data-link]");
  if (!link) return;
  const href = link.getAttribute("href");
  if (!href || href.startsWith("http") || href.startsWith("mailto:") || href.startsWith("tel:")) return;
  e.preventDefault();
  document.getElementById("mobile-drawer")?.classList.remove("open");
  navigate(href);
});

window.addEventListener("popstate", route);
window.addEventListener("ss:navigate", route);
subscribe(() => {
  renderHeader(window.location.pathname.replace(/\/+$/, "") || "/");
});

(async () => {
  await bootstrapState();
  await route();
})();
