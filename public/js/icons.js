// Custom StreetSole Brand Logo + Clean Inline SVG Icon Library

export function streetSoleLogo(light = false) {
  const fillBg = light ? "#C8F135" : "#0F172A";
  const shoeMain = light ? "#0F172A" : "#C8F135";
  const soleAccent = "#FF5A1F";
  const textColor = light ? "#FFFFFF" : "#0F172A";
  const spanColor = light ? "#C8F135" : "#2563EB";
  return `
    <span class="brand-logo" aria-label="StreetSole Home">
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
        <rect width="36" height="36" rx="10" fill="${fillBg}"/>
        <path d="M7.2 21.8C10 20 12.8 13.6 17.1 13.6C19.6 13.6 21.4 16 23.9 17.1C26.1 18.1 28 18.2 29.2 19C30 19.6 29.9 21.2 29 21.9C27.8 22.8 24.4 23.2 17.5 23.2H8.6C7.1 23.2 6.4 22.3 7.2 21.8Z" fill="${shoeMain}"/>
        <path d="M8.6 26H27.4C28.5 26 29.1 24.6 28.1 24.1H8.6C7.5 24.1 7.5 26 8.6 26Z" fill="${soleAccent}"/>
        <path d="M16.5 11.2L19.4 11.2L17.9 13.8" stroke="${soleAccent}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
      <span class="brand-wordmark" style="color:${textColor}">Street<span style="color:${spanColor}">Sole</span><span class="logo-dot">.</span></span>
    </span>
  `;
}

const ICONS = {
  search: `<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>`,
  user: `<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>`,
  heart: `<path d="M20.84 4.61a5.5 5.5 0 0 0-7.78 0L12 5.67l-1.06-1.06a5.5 5.5 0 0 0-7.78 7.78l1.06 1.06L12 21.23l7.78-7.78 1.06-1.06a5.5 5.5 0 0 0 0-7.78z"/>`,
  bag: `<path d="M6 2 3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4Z"/><path d="M3 6h18"/><path d="M16 10a4 4 0 0 1-8 0"/>`,
  menu: `<path d="M4 6h16M4 12h16M4 18h16"/>`,
  x: `<path d="M18 6 6 18M6 6l12 12"/>`,
  arrowRight: `<path d="M5 12h14M13 6l6 6-6 6"/>`,
  star: `<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>`,
  truck: `<rect x="1" y="3" width="15" height="13"/><polygon points="16 8 20 8 23 11 23 16 16 16 16 8"/><circle cx="5.5" cy="18.5" r="2.5"/><circle cx="18.5" cy="18.5" r="2.5"/>`,
  shield: `<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>`,
  refresh: `<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>`,
  tag: `<path d="M20.59 13.41 13.42 20.58a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z"/><circle cx="7" cy="7" r="1.2"/>`,
  check: `<polyline points="20 6 9 17 4 12"/>`,
  trash: `<path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>`,
  plus: `<path d="M12 5v14M5 12h14"/>`,
  mapPin: `<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="3"/>`,
  phone: `<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.127.96.361 1.903.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.907.339 1.85.573 2.81.7A2 2 0 0 1 22 16.92z"/>`,
  mail: `<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6L2 7"/>`,
  filter: `<polygon points="22 3 2 3 10 12.46 10 19 14 21 14 12.46 22 3"/>`,
  creditCard: `<rect x="2" y="5" width="20" height="14" rx="2"/><line x1="2" y1="10" x2="22" y2="10"/>`,
};

export function icon(name, size = 18, filled = false) {
  const path = ICONS[name] || "";
  return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="${filled ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
}

export function tintClass(slugOrImg = "") {
  const s = String(slugOrImg).toLowerCase();
  if (s.includes("olive") || s.includes("casual")) return "tint-olive";
  if (s.includes("training") || s.includes("navy")) return "tint-navy";
  if (s.includes("retro") || s.includes("crimson")) return "tint-crimson";
  if (s.includes("kids") || s.includes("junior")) return "tint-kids";
  if (s.includes("black-runner") || s.includes("black-loafer") || s.includes("nightpulse") || s.includes("executiveslip")) return "tint-black";
  if (s.includes("womens-sandal") || s.includes("solana")) return "tint-cream";
  if (s.includes("sandal") || s.includes("slide")) return "tint-tan";
  return "";
}
