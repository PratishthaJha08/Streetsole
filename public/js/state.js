// Reactive client store and shared formatting helpers

import { api } from "./api.js";

export const state = {
  config: {
    brandName: "StreetSole",
    tagline: "Your Style. Your Steps. Your Way.",
    currencySymbol: "₹",
    freeShippingThreshold: 999,
    standardShippingFee: 79,
    codEnabled: true,
    razorpay: { configured: false, mode: "demo_test", keyId: null },
    supportEmail: "support@streetsole.in",
    supportPhone: "+91 80 4567 8910",
    warehouseAddress: "Indiranagar, Bengaluru, Karnataka 560038",
  },
  user: null,
  categories: [],
  cart: { items: [], item_count: 0, total_inr: 0, sale_subtotal_inr: 0, mrp_subtotal_inr: 0, product_discount_inr: 0, coupon_discount_inr: 0, shipping_fee_inr: 0 },
  wishlistIds: [],
  activeCoupon: localStorage.getItem("ss_coupon") || "",
  lastOrder: null,
};

const listeners = new Set();
export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
export function notify() {
  listeners.forEach((fn) => fn(state));
}

export function inr(amount) {
  const num = Number(amount || 0);
  return "₹" + num.toLocaleString("en-IN", { maximumFractionDigits: 0 });
}

export function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function toast(message, type = "info") {
  const root = document.getElementById("toast-root");
  if (!root) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  root.appendChild(el);
  setTimeout(() => {
    el.style.opacity = "0";
    el.style.transform = "translateY(10px)";
    setTimeout(() => el.remove(), 220);
  }, 3400);
}

export function setCoupon(code) {
  state.activeCoupon = (code || "").trim().toUpperCase();
  if (state.activeCoupon) localStorage.setItem("ss_coupon", state.activeCoupon);
  else localStorage.removeItem("ss_coupon");
}

export async function refreshCart() {
  try {
    const q = state.activeCoupon ? `?coupon=${encodeURIComponent(state.activeCoupon)}` : "";
    const cart = await api.get(`/api/cart${q}`);
    state.cart = cart;
    if (cart.coupon_error && state.activeCoupon) {
      setCoupon("");
    }
    notify();
    return cart;
  } catch {
    return state.cart;
  }
}

export async function refreshWishlist() {
  try {
    const data = await api.get("/api/wishlist");
    state.wishlistIds = data.ids || [];
    notify();
    return data;
  } catch {
    return { items: [], ids: [] };
  }
}

export async function bootstrapState() {
  const [cfg, me, cats] = await Promise.all([
    api.get("/api/config").catch(() => state.config),
    api.get("/api/auth/me").catch(() => ({ user: null })),
    api.get("/api/categories").catch(() => ({ categories: [] })),
  ]);
  state.config = cfg;
  state.user = me.user || null;
  state.categories = cats.categories || [];
  await Promise.all([refreshCart(), refreshWishlist()]);
  notify();
}

export async function toggleWishlist(productId) {
  try {
    const data = await api.post("/api/wishlist/toggle", { product_id: productId });
    state.wishlistIds = data.ids || [];
    notify();
    toast(data.message, data.saved ? "success" : "info");
    return data.saved;
  } catch (err) {
    toast(err.message, "error");
    return false;
  }
}

export async function quickAddToCart(productId, variantId = null, quantity = 1) {
  try {
    const data = await api.post("/api/cart/items", {
      product_id: productId,
      variant_id: variantId,
      quantity,
      coupon: state.activeCoupon || undefined,
    });
    state.cart = data.cart;
    notify();
    toast(data.message || "Added to bag!", "success");
    return true;
  } catch (err) {
    toast(err.message, "error");
    return false;
  }
}
