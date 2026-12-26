"""SQLite database schema, helpers, and idempotent StreetSole seed data."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from backend import config, security


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    phone TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'admin')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS password_resets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TEXT NOT NULL,
    used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    slug TEXT NOT NULL UNIQUE,
    description TEXT NOT NULL DEFAULT '',
    image_url TEXT NOT NULL DEFAULT '',
    collection_group TEXT NOT NULL DEFAULT 'all',
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sku TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE RESTRICT,
    gender TEXT NOT NULL DEFAULT 'unisex' CHECK (gender IN ('men', 'women', 'unisex', 'kids')),
    collection_group TEXT NOT NULL DEFAULT 'casual',
    short_description TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    brand TEXT NOT NULL DEFAULT 'StreetSole',
    material TEXT NOT NULL DEFAULT '',
    care_instructions TEXT NOT NULL DEFAULT '',
    mrp_inr INTEGER NOT NULL CHECK (mrp_inr >= 0),
    sale_price_inr INTEGER NOT NULL CHECK (sale_price_inr >= 0),
    is_trending INTEGER NOT NULL DEFAULT 0,
    is_best_seller INTEGER NOT NULL DEFAULT 0,
    is_new_arrival INTEGER NOT NULL DEFAULT 0,
    is_limited_offer INTEGER NOT NULL DEFAULT 0,
    rating_avg REAL NOT NULL DEFAULT 0,
    rating_count INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS product_images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    image_url TEXT NOT NULL,
    alt_text TEXT NOT NULL DEFAULT '',
    color_name TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS inventory (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    sku_variant TEXT NOT NULL UNIQUE,
    size_label TEXT NOT NULL,
    color_name TEXT NOT NULL,
    color_hex TEXT NOT NULL DEFAULT '#111827',
    stock_qty INTEGER NOT NULL DEFAULT 0 CHECK (stock_qty >= 0),
    price_override_inr INTEGER,
    is_active INTEGER NOT NULL DEFAULT 1,
    UNIQUE(product_id, size_label, color_name)
);

CREATE TABLE IF NOT EXISTS addresses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL DEFAULT 'Home',
    recipient_name TEXT NOT NULL,
    phone TEXT NOT NULL,
    line1 TEXT NOT NULL,
    line2 TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL,
    state TEXT NOT NULL,
    pincode TEXT NOT NULL,
    is_default INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS cart_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_key TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    variant_id INTEGER NOT NULL REFERENCES inventory(id) ON DELETE CASCADE,
    quantity INTEGER NOT NULL CHECK (quantity > 0 AND quantity <= 20),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(owner_key, variant_id)
);

CREATE TABLE IF NOT EXISTS wishlist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_key TEXT NOT NULL,
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    UNIQUE(owner_key, product_id)
);

CREATE TABLE IF NOT EXISTS coupons (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT '',
    discount_type TEXT NOT NULL CHECK (discount_type IN ('percent', 'flat')),
    discount_value INTEGER NOT NULL CHECK (discount_value > 0),
    min_order_inr INTEGER NOT NULL DEFAULT 0,
    max_discount_inr INTEGER,
    usage_limit INTEGER,
    used_count INTEGER NOT NULL DEFAULT 0,
    expires_at TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_number TEXT NOT NULL UNIQUE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,
    customer_phone TEXT NOT NULL,
    shipping_address_json TEXT NOT NULL,
    payment_method TEXT NOT NULL CHECK (payment_method IN ('razorpay', 'cod')),
    payment_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (payment_status IN ('pending', 'paid', 'failed', 'cancelled', 'refunded', 'cod_pending')),
    order_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (order_status IN ('pending', 'confirmed', 'packed', 'shipped', 'out_for_delivery', 'delivered', 'cancelled', 'refunded')),
    subtotal_inr INTEGER NOT NULL,
    product_discount_inr INTEGER NOT NULL DEFAULT 0,
    coupon_code TEXT,
    coupon_discount_inr INTEGER NOT NULL DEFAULT 0,
    shipping_fee_inr INTEGER NOT NULL DEFAULT 0,
    gst_included_inr INTEGER NOT NULL DEFAULT 0,
    total_inr INTEGER NOT NULL,
    tracking_note TEXT NOT NULL DEFAULT '',
    stock_deducted INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product_id INTEGER REFERENCES products(id) ON DELETE SET NULL,
    variant_id INTEGER REFERENCES inventory(id) ON DELETE SET NULL,
    product_name TEXT NOT NULL,
    product_slug TEXT NOT NULL,
    image_url TEXT NOT NULL DEFAULT '',
    size_label TEXT NOT NULL,
    color_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_mrp_inr INTEGER NOT NULL,
    unit_price_inr INTEGER NOT NULL,
    line_total_inr INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS payments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    gateway TEXT NOT NULL DEFAULT 'razorpay',
    mode TEXT NOT NULL DEFAULT 'demo_test',
    razorpay_order_id TEXT,
    razorpay_payment_id TEXT,
    razorpay_signature TEXT,
    amount_paise INTEGER NOT NULL,
    currency TEXT NOT NULL DEFAULT 'INR',
    method_detail TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'created'
        CHECK (status IN ('created', 'authorized', 'captured', 'failed', 'cancelled', 'refunded')),
    failure_reason TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    reviewer_name TEXT NOT NULL,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title TEXT NOT NULL DEFAULT '',
    comment TEXT NOT NULL,
    is_verified_purchase INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS newsletter_subscribers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS contact_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    phone TEXT NOT NULL DEFAULT '',
    subject TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_products_cat ON products(category_id);
CREATE INDEX IF NOT EXISTS idx_inventory_prod ON inventory(product_id);
CREATE INDEX IF NOT EXISTS idx_cart_owner ON cart_items(owner_key);
CREATE INDEX IF NOT EXISTS idx_wishlist_owner ON wishlist(owner_key);
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
CREATE INDEX IF NOT EXISTS idx_orders_num ON orders(order_number);
CREATE INDEX IF NOT EXISTS idx_payments_order ON payments(order_id);
CREATE INDEX IF NOT EXISTS idx_reviews_prod ON reviews(product_id);
"""


def _seed_categories() -> list[tuple]:
    return [
        ("Men's Footwear", "mens-footwear", "Everyday sneakers, formal classics, and sporty essentials crafted for men.", "/assets/images/sneaker-cobalt.jpg", "mens", 1),
        ("Women's Footwear", "womens-footwear", "Lightweight sneakers, soft slides, and stylish pairs for every outing.", "/assets/images/womens-lilac.jpg", "womens", 2),
        ("Sneakers", "sneakers", "Chunky, retro, and minimalist street sneakers built for all-day flex.", "/assets/images/sneaker-retro-red.jpg", "casual", 3),
        ("Sports Shoes", "sports-shoes", "High-grip court and multi-sport shoes engineered for peak energy.", "/assets/images/sports-neon.jpg", "sports", 4),
        ("Running Shoes", "running-shoes", "Breathable mesh runners with responsive dual-density foam cushioning.", "/assets/images/running-coral.jpg", "sports", 5),
        ("Casual Shoes", "casual-shoes", "Easy canvas, slip-ons, and relaxed silhouettes for campus and weekends.", "/assets/images/casual-olive.jpg", "casual", 6),
        ("Formal Shoes", "formal-shoes", "Sharp derby, oxford, and loafer styles ready for offices and celebrations.", "/assets/images/formal-cognac.jpg", "formal", 7),
        ("Sandals and Slippers", "sandals-slippers", "Cushioned sliders, straps, and airy comfort built for Indian summers.", "/assets/images/sandals-tan.jpg", "casual", 8),
        ("Training Shoes", "training-shoes", "Flat-stable gym and cross-training shoes with locked-in midfoot support.", "/assets/images/training-navy.jpg", "sports", 9),
        ("Kids' Footwear", "kids-footwear", "Durable, cushioned, playful shoes made for non-stop adventures.", "/assets/images/kids-playful.jpg", "casual", 10),
    ]


def _seed_products() -> list[dict[str, Any]]:
    return [
        {
            "sku": "SS-SNK-001",
            "name": "StreetSole Volt Wave Chunky Sneaker",
            "slug": "volt-wave-chunky-sneaker",
            "category": "sneakers",
            "gender": "unisex",
            "collection_group": "casual",
            "short_description": "Youthful sculpted chunky sneaker in crisp white with electric cobalt accents.",
            "description": "Designed in Bengaluru for long campus walks and weekend city runs, the Volt Wave pairs a breathable engineered-knit upper with plush faux-leather overlays and a shock-absorbing 38mm EVA cupsole. Lightweight memory-foam insole hugs your foot from morning lectures to late-night hangouts.",
            "material": "Breathable Mesh & Vegan Leather Upper, Memory Foam Insole, Dual-Density EVA Outsole",
            "care_instructions": "Wipe gently with a damp microfiber cloth and mild soap. Air dry away from direct sunlight.",
            "mrp_inr": 2999,
            "sale_price_inr": 1699,
            "is_trending": 1, "is_best_seller": 1, "is_new_arrival": 0, "is_limited_offer": 1,
            "images": [
                ("/assets/images/sneaker-cobalt.jpg", "Volt Wave Chunky Sneaker in White Cobalt", "White Cobalt"),
                ("/assets/images/sneaker-retro-red.jpg", "Volt Wave alternate colorway", "Crimson Cream"),
                ("/assets/images/casual-olive.jpg", "StreetSole lifestyle view", "Sage Olive"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("White Cobalt", "#2563EB"), ("Obsidian Black", "#111827")],
            "base_stock": 14,
        },
        {
            "sku": "SS-RUN-002",
            "name": "AeroStride Pulse Running Shoes",
            "slug": "aerostride-pulse-running-shoes",
            "category": "running-shoes",
            "gender": "men",
            "collection_group": "sports",
            "short_description": "Featherlight coral-orange mesh runner with responsive rebound foam.",
            "description": "Built for 5K mornings, treadmill intervals, and daily commutes. AeroStride Pulse features a seamless air-flow mesh upper, heel stability counter, and high-rebound StreetBounce midsole that returns energy with every stride while keeping weight under 245 grams.",
            "material": "3D Engineered Knit Mesh, StreetBounce EVA Foam, Anti-Slip Carbon Rubber Pads",
            "care_instructions": "Brush off dust after outdoor runs. Hand wash gently in cool water; do not machine dry.",
            "mrp_inr": 3299,
            "sale_price_inr": 1899,
            "is_trending": 1, "is_best_seller": 1, "is_new_arrival": 1, "is_limited_offer": 1,
            "images": [
                ("/assets/images/running-coral.jpg", "AeroStride Pulse Running Shoes Coral Charcoal", "Coral Charcoal"),
                ("/assets/images/sports-neon.jpg", "AeroStride alternate volt view", "Volt Black"),
                ("/assets/images/mens-black-runner.jpg", "AeroStride stealth black view", "Stealth Black"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Coral Charcoal", "#FF5A1F"), ("Stealth Black", "#0F172A")],
            "base_stock": 12,
        },
        {
            "sku": "SS-WMN-003",
            "name": "CloudPuff Lilac Lifestyle Sneakers",
            "slug": "cloudpuff-lilac-lifestyle-sneakers",
            "category": "womens-footwear",
            "gender": "women",
            "collection_group": "womens",
            "short_description": "Dreamy pastel lilac suede-mesh sneakers with cushioned platform comfort.",
            "description": "A fan favourite for effortless denim, co-ords, and dresses. CloudPuff combines buttery soft suede-feel panels with breathable cream mesh and an ultra-cushioned platform sole that adds subtle height without ever feeling heavy.",
            "material": "Vegan Suede & Soft Knit Mesh, Plush Cushion Sockliner, Lightweight TPR Sole",
            "care_instructions": "Spot clean suede panels with a dry soft brush. Store in the included dust bag.",
            "mrp_inr": 2799,
            "sale_price_inr": 1599,
            "is_trending": 1, "is_best_seller": 1, "is_new_arrival": 1, "is_limited_offer": 0,
            "images": [
                ("/assets/images/womens-lilac.jpg", "CloudPuff Lilac Lifestyle Sneakers", "Lilac Cream"),
                ("/assets/images/womens-sandal.jpg", "StreetSole Women's collection", "Rose Cream"),
                ("/assets/images/sneaker-cobalt.jpg", "StreetSole chunky sole detail", "White Cobalt"),
            ],
            "sizes": ["UK 3", "UK 4", "UK 5", "UK 6", "UK 7", "UK 8"],
            "colors": [("Lilac Cream", "#C4B5FD"), ("Blush White", "#FBCFE8")],
            "base_stock": 15,
        },
        {
            "sku": "SS-FRM-004",
            "name": "Monarch Tan Leather Derby Formals",
            "slug": "monarch-tan-leather-derby",
            "category": "formal-shoes",
            "gender": "men",
            "collection_group": "formal",
            "short_description": "Hand-burnished cognac tan derby built for boardrooms and weddings.",
            "description": "Look razor sharp without breaking the bank. The Monarch Derby showcases a supple full-grain finish upper with rich hand-burnished cognac tones, breathable moisture-wicking lining, and cushioned heel pods designed for 10-hour workdays and festive celebrations.",
            "material": "Premium Microfiber Full-Grain Leather, Cushioned Latex Footbed, Flexible Resin Sole",
            "care_instructions": "Polish with neutral or tan cream wax. Use shoe trees after wear to maintain shape.",
            "mrp_inr": 3499,
            "sale_price_inr": 2199,
            "is_trending": 0, "is_best_seller": 1, "is_new_arrival": 0, "is_limited_offer": 0,
            "images": [
                ("/assets/images/formal-cognac.jpg", "Monarch Tan Leather Derby Formals", "Cognac Tan"),
                ("/assets/images/formal-black-loafer.jpg", "Monarch Formal collection", "Classic Black"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Cognac Tan", "#9A5B25"), ("Espresso Brown", "#4E2F1A")],
            "base_stock": 10,
        },
        {
            "sku": "SS-CAS-005",
            "name": "BreezeWalk Sage Canvas Casuals",
            "slug": "breezewalk-sage-canvas-casuals",
            "category": "casual-shoes",
            "gender": "unisex",
            "collection_group": "casual",
            "short_description": "Minimalist olive-sage canvas sneakers with crisp vulcanized rubber sole.",
            "description": "Your daily grab-and-go pair. Crafted with durable 12oz washed cotton canvas, reinforced rust-free eyelets, and a grippy vulcanized off-white sole, BreezeWalk keeps things cool, breathable, and timeless with chinos, joggers, or shorts.",
            "material": "12oz Washed Cotton Canvas, Cushioned Cork-Blend Insole, Vulcanized Rubber Sole",
            "care_instructions": "Remove laces before gentle hand wash. Stuff with paper to air dry naturally.",
            "mrp_inr": 1999,
            "sale_price_inr": 1199,
            "is_trending": 1, "is_best_seller": 0, "is_new_arrival": 1, "is_limited_offer": 1,
            "images": [
                ("/assets/images/casual-olive.jpg", "BreezeWalk Sage Canvas Casuals", "Sage Olive"),
                ("/assets/images/sneaker-cobalt.jpg", "StreetSole Everyday Casuals", "White Cobalt"),
            ],
            "sizes": ["UK 5", "UK 6", "UK 7", "UK 8", "UK 9", "UK 10"],
            "colors": [("Sage Olive", "#6B7C5E"), ("Ivory Cream", "#E5E7EB")],
            "base_stock": 18,
        },
        {
            "sku": "SS-SPT-006",
            "name": "VelocityX Neon Court Sports Shoes",
            "slug": "velocityx-neon-court-sports",
            "category": "sports-shoes",
            "gender": "unisex",
            "collection_group": "sports",
            "short_description": "Multi-sport court shoes built for badminton, turf, and high-agility play.",
            "description": "Own every lateral cut and sprint. VelocityX locks down your midfoot with dynamic webbing overlays, non-marking herringbone grip pods, and electric lime accents that turn heads on court and street alike.",
            "material": "Reinforced Mesh & TPU Cage, High-Energy EVA Midsole, Non-Marking Gum Rubber",
            "care_instructions": "Wipe outsole after court sessions. Air dry in shade after sweaty workouts.",
            "mrp_inr": 3199,
            "sale_price_inr": 1799,
            "is_trending": 1, "is_best_seller": 0, "is_new_arrival": 1, "is_limited_offer": 1,
            "images": [
                ("/assets/images/sports-neon.jpg", "VelocityX Neon Court Sports Shoes", "Volt Lime Black"),
                ("/assets/images/training-navy.jpg", "VelocityX Gym & Court angle", "Navy Slate"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Volt Lime Black", "#A3E635"), ("Electric Blue", "#2563EB")],
            "base_stock": 11,
        },
        {
            "sku": "SS-TRN-007",
            "name": "IronFlex Navy Cross-Training Shoes",
            "slug": "ironflex-navy-training-shoes",
            "category": "training-shoes",
            "gender": "men",
            "collection_group": "sports",
            "short_description": "Flat-heel stability trainer for squats, HIIT circuits, and strength days.",
            "description": "Engineered for serious lifts and explosive burpees. IronFlex features a low-drop wide heel base for grounded balance, abrasion-resistant rope guards, and a snug breathable sock collar.",
            "material": "Ripstop Mesh Upper, TPU Heel Clip, High-Density Dual-Zone Rubber Sole",
            "care_instructions": "Spot clean with mild detergent. Avoid soaking insole.",
            "mrp_inr": 2899,
            "sale_price_inr": 1649,
            "is_trending": 0, "is_best_seller": 0, "is_new_arrival": 1, "is_limited_offer": 0,
            "images": [
                ("/assets/images/training-navy.jpg", "IronFlex Navy Cross-Training Shoes", "Navy Slate"),
                ("/assets/images/mens-black-runner.jpg", "IronFlex alternate black colorway", "Carbon Black"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Navy Slate", "#1E3A8A"), ("Carbon Black", "#111827")],
            "base_stock": 13,
        },
        {
            "sku": "SS-SND-008",
            "name": "ComfortDrift Dual-Strap Sandals",
            "slug": "comfortdrift-dual-strap-sandals",
            "category": "sandals-slippers",
            "gender": "unisex",
            "collection_group": "casual",
            "short_description": "Ultra-plush contoured arch-support sandals made for Indian summers.",
            "description": "From monsoon errands to Goa beach walks, ComfortDrift delivers cloud-like underfoot relief with water-friendly EVA cushioning, adjustable brushed buckle straps, and a ribbed anti-skid outsole.",
            "material": "Water-Resistant Soft EVA Footbed, Padded Vegan Leather Straps, Anti-Skid Sole",
            "care_instructions": "Rinse clean with tap water and dry in shade.",
            "mrp_inr": 1499,
            "sale_price_inr": 799,
            "is_trending": 1, "is_best_seller": 1, "is_new_arrival": 0, "is_limited_offer": 1,
            "images": [
                ("/assets/images/sandals-tan.jpg", "ComfortDrift Dual-Strap Sandals", "Camel Tan"),
                ("/assets/images/womens-sandal.jpg", "StreetSole Summer Sandals", "Cream Gold"),
            ],
            "sizes": ["UK 5", "UK 6", "UK 7", "UK 8", "UK 9", "UK 10"],
            "colors": [("Camel Tan", "#B45309"), ("Jet Black", "#111827")],
            "base_stock": 22,
        },
        {
            "sku": "SS-KID-009",
            "name": "JuniorZoom Playtime Sneakers",
            "slug": "juniorzoom-playtime-sneakers",
            "category": "kids-footwear",
            "gender": "kids",
            "collection_group": "casual",
            "short_description": "Bright, durable, easy-velcro sneakers built for unstoppable kids.",
            "description": "Playground tested and parent approved. JuniorZoom pairs easy-pull hook-and-loop straps with scuff-resistant toe bumpers, breathable mesh panels, and feather-light flexible soles that support growing feet all day.",
            "material": "Soft Mesh & TPU Toe Guard, Cushioned Footbed, Non-Slip Flexible TPR Outsole",
            "care_instructions": "Wipe clean easily with a damp cloth after outdoor play.",
            "mrp_inr": 1699,
            "sale_price_inr": 949,
            "is_trending": 0, "is_best_seller": 1, "is_new_arrival": 1, "is_limited_offer": 0,
            "images": [
                ("/assets/images/kids-playful.jpg", "JuniorZoom Playtime Sneakers", "Sky Yellow"),
                ("/assets/images/sneaker-cobalt.jpg", "JuniorZoom side inspiration", "Cobalt White"),
            ],
            "sizes": ["UK 1", "UK 2", "UK 3", "UK 4", "UK 5"],
            "colors": [("Sky Yellow", "#0EA5E9"), ("Berry Pink", "#EC4899")],
            "base_stock": 16,
        },
        {
            "sku": "SS-MEN-010",
            "name": "NightPulse Triple-Black Runner",
            "slug": "nightpulse-triple-black-runner",
            "category": "mens-footwear",
            "gender": "men",
            "collection_group": "mens",
            "short_description": "Sleek matte triple-black athleisure runner that goes with everything.",
            "description": "Stealthy, modern, and absurdly comfortable. NightPulse features a sock-like stretch knit upper, tonal matte overlays, and plush heel cushioning built for all-day office-to-gym transitions.",
            "material": "Stretch Knit Upper, Dual-Density EVA Foam, Textured Traction Outsole",
            "care_instructions": "Brush gently and wipe clean with cold water.",
            "mrp_inr": 2699,
            "sale_price_inr": 1499,
            "is_trending": 1, "is_best_seller": 1, "is_new_arrival": 0, "is_limited_offer": 0,
            "images": [
                ("/assets/images/mens-black-runner.jpg", "NightPulse Triple-Black Runner", "Triple Black"),
                ("/assets/images/running-coral.jpg", "StreetSole Runner family", "Coral Charcoal"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Triple Black", "#0F172A"), ("Graphite Grey", "#475569")],
            "base_stock": 14,
        },
        {
            "sku": "SS-SNK-011",
            "name": "CourtRetro Crimson High-Energy Low",
            "slug": "courtretro-crimson-sneaker",
            "category": "sneakers",
            "gender": "unisex",
            "collection_group": "casual",
            "short_description": "Throwback 90s court sneaker in crisp white, crimson red, and jet black.",
            "description": "A bold streetwear icon refreshed for today. Perforated toe-box ventilation, padded ankle collar, and stitched rubber cupsole deliver timeless court swagger with modern underfoot softness.",
            "material": "Smooth Vegan Leather, Padded Mesh Lining, Stitched Rubber Cupsole",
            "care_instructions": "Clean white leather with gentle sneaker foam wipes.",
            "mrp_inr": 3099,
            "sale_price_inr": 1749,
            "is_trending": 1, "is_best_seller": 0, "is_new_arrival": 1, "is_limited_offer": 1,
            "images": [
                ("/assets/images/sneaker-retro-red.jpg", "CourtRetro Crimson Sneaker", "Crimson White"),
                ("/assets/images/sneaker-cobalt.jpg", "CourtRetro White Cobalt", "White Cobalt"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Crimson White", "#DC2626"), ("Classic White", "#F8FAFC")],
            "base_stock": 9,
        },
        {
            "sku": "SS-FRM-012",
            "name": "ExecutiveSlip Black Penny Loafers",
            "slug": "executiveslip-black-penny-loafers",
            "category": "formal-shoes",
            "gender": "men",
            "collection_group": "formal",
            "short_description": "Sleek slip-on penny loafers with memory foam comfort for formal wear.",
            "description": "Effortless sophistication without the lace fuss. ExecutiveSlip pairs a classic penny-strap silhouette in rich matte black finish with hidden elastic gussets and cushioned insoles for day-long meetings or evening events.",
            "material": "Smooth Vegan Full-Grain Upper, Soft Breathable Lining, Anti-Slip TPR Outsole",
            "care_instructions": "Wipe with dry cloth and buff gently with black polish.",
            "mrp_inr": 2999,
            "sale_price_inr": 1849,
            "is_trending": 0, "is_best_seller": 1, "is_new_arrival": 0, "is_limited_offer": 0,
            "images": [
                ("/assets/images/formal-black-loafer.jpg", "ExecutiveSlip Black Penny Loafers", "Jet Black"),
                ("/assets/images/formal-cognac.jpg", "Monarch formal sibling", "Cognac Tan"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Jet Black", "#111827"), ("Dark Tan", "#7C2D12")],
            "base_stock": 11,
        },
        {
            "sku": "SS-WMN-013",
            "name": "Solana Cream Strappy Block Sandals",
            "slug": "solana-cream-strappy-sandals",
            "category": "womens-footwear",
            "gender": "women",
            "collection_group": "womens",
            "short_description": "Chic cushioned everyday cream block sandals with rose-gold buckle.",
            "description": "Elevate brunches, festive kurtas, and smart office fits effortlessly. Solana pairs buttery soft straps with a stable 1.5-inch block heel and padded arch cushion so you stay comfortable from noon to night.",
            "material": "Soft Faux-Nappa Upper, Extra-Cushion Memory Footbed, Lightweight TPR Heel",
            "care_instructions": "Store flat away from moisture; wipe gently with a soft dry cloth.",
            "mrp_inr": 2199,
            "sale_price_inr": 1249,
            "is_trending": 0, "is_best_seller": 1, "is_new_arrival": 1, "is_limited_offer": 0,
            "images": [
                ("/assets/images/womens-sandal.jpg", "Solana Cream Strappy Block Sandals", "Cream Gold"),
                ("/assets/images/sandals-tan.jpg", "ComfortDrift alternative", "Camel Tan"),
            ],
            "sizes": ["UK 3", "UK 4", "UK 5", "UK 6", "UK 7", "UK 8"],
            "colors": [("Cream Gold", "#F5F0E6"), ("Rose Tan", "#E11D48")],
            "base_stock": 14,
        },
        {
            "sku": "SS-MEN-014",
            "name": "UrbanStride Olive Everyday Sneakers",
            "slug": "urbanstride-olive-everyday-sneakers",
            "category": "mens-footwear",
            "gender": "men",
            "collection_group": "mens",
            "short_description": "Clean low-profile olive street sneakers tailored for smart-casual looks.",
            "description": "Pairs seamlessly with tapered jeans, linen shirts, or weekend tees. UrbanStride blends matte olive uppers with subtle contrast stitching and pillow-soft removable insoles.",
            "material": "Heavy Canvas & Faux-Suede Trim, Removable Comfort Insole, Flexible Gum Sole",
            "care_instructions": "Spot clean with mild soapy water; air dry away from heat.",
            "mrp_inr": 2299,
            "sale_price_inr": 1299,
            "is_trending": 0, "is_best_seller": 0, "is_new_arrival": 1, "is_limited_offer": 0,
            "images": [
                ("/assets/images/casual-olive.jpg", "UrbanStride Olive Everyday Sneakers", "Olive White"),
                ("/assets/images/mens-black-runner.jpg", "NightPulse men's sibling", "Triple Black"),
            ],
            "sizes": ["UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11"],
            "colors": [("Olive White", "#5C6B50"), ("Charcoal", "#334155")],
            "base_stock": 15,
        },
        {
            "sku": "SS-SND-015",
            "name": "CloudSlide Recovery Everyday Sliders",
            "slug": "cloudslide-recovery-sliders",
            "category": "sandals-slippers",
            "gender": "unisex",
            "collection_group": "casual",
            "short_description": "Ultra-soft pillowy one-piece EVA recovery sliders for home and street.",
            "description": "Step into instant relief after workouts or long commutes. Moulded in one piece from ultra-plush antibacterial EVA foam with deep flex grooves and high-traction wet-grip treads.",
            "material": "100% Ultra-Soft Moulded EVA Foam, Anti-Slip Wave Tread",
            "care_instructions": "Wash effortlessly under running water.",
            "mrp_inr": 1199,
            "sale_price_inr": 599,
            "is_trending": 1, "is_best_seller": 1, "is_new_arrival": 0, "is_limited_offer": 1,
            "images": [
                ("/assets/images/sandals-tan.jpg", "CloudSlide Recovery Everyday Sliders", "Warm Tan"),
                ("/assets/images/womens-sandal.jpg", "StreetSole Comfort Slide", "Soft Cream"),
            ],
            "sizes": ["UK 5", "UK 6", "UK 7", "UK 8", "UK 9", "UK 10"],
            "colors": [("Warm Tan", "#C2783B"), ("Midnight Black", "#0F172A")],
            "base_stock": 28,
        },
        {
            "sku": "SS-RUN-016",
            "name": "PaceMaker Women's Air Running Shoes",
            "slug": "pacemaker-womens-air-running-shoes",
            "category": "running-shoes",
            "gender": "women",
            "collection_group": "womens",
            "short_description": "Breathable contoured women's runners built for jogs, walks, and studio days.",
            "description": "Tailored to the natural arch and heel width of women's feet, PaceMaker delivers breezy airflow, gentle stability, and whisper-quiet cushioning in a stylish pastel-meets-sport silhouette.",
            "material": "Breathable Air-Mesh Upper, Soft Eva Cushion Sole, Grippy Flex Pads",
            "care_instructions": "Hand wash gently with cold water and mild soap.",
            "mrp_inr": 2899,
            "sale_price_inr": 1599,
            "is_trending": 0, "is_best_seller": 0, "is_new_arrival": 1, "is_limited_offer": 0,
            "images": [
                ("/assets/images/womens-lilac.jpg", "PaceMaker Women's Air Running Shoes", "Soft Lilac"),
                ("/assets/images/running-coral.jpg", "AeroStride Running range", "Coral Charcoal"),
            ],
            "sizes": ["UK 3", "UK 4", "UK 5", "UK 6", "UK 7", "UK 8"],
            "colors": [("Soft Lilac", "#A78BFA"), ("Coral Mist", "#FB7185")],
            "base_stock": 12,
        },
    ]


def init_db() -> None:
    """Create schema and idempotently seed realistic initial catalog & accounts."""
    conn = get_conn()
    try:
        conn.executescript(SCHEMA_SQL)
        now = utc_now_iso()

        # Ensure admin account exists
        admin_row = conn.execute("SELECT id FROM users WHERE email = ?", (config.ADMIN_EMAIL,)).fetchone()
        if not admin_row:
            conn.execute(
                """INSERT INTO users (full_name, email, phone, password_hash, role, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'admin', ?, ?)""",
                (config.ADMIN_NAME, config.ADMIN_EMAIL, "+91 8045678910", security.hash_password(config.ADMIN_PASSWORD), now, now),
            )

        # Ensure demo customer exists
        demo_email = "arjun@streetsole.in"
        cust_row = conn.execute("SELECT id FROM users WHERE email = ?", (demo_email,)).fetchone()
        if not cust_row:
            cur = conn.execute(
                """INSERT INTO users (full_name, email, phone, password_hash, role, created_at, updated_at)
                   VALUES (?, ?, ?, ?, 'customer', ?, ?)""",
                ("Arjun Mehta", demo_email, "+91 9876543210", security.hash_password("Customer@123"), now, now),
            )
            cust_id = cur.lastrowid
            conn.execute(
                """INSERT INTO addresses (user_id, label, recipient_name, phone, line1, line2, city, state, pincode, is_default, created_at)
                   VALUES (?, 'Home', 'Arjun Mehta', '+91 9876543210', '42, 12th Main Road, Indiranagar', 'Near Metro Station', 'Bengaluru', 'Karnataka', '560038', 1, ?)""",
                (cust_id, now),
            )
        else:
            cust_id = cust_row["id"]

        # Seed categories
        cat_count = conn.execute("SELECT COUNT(*) FROM categories").fetchone()[0]
        if cat_count == 0:
            for name, slug, desc, img, group, sort_order in _seed_categories():
                conn.execute(
                    """INSERT INTO categories (name, slug, description, image_url, collection_group, sort_order, is_active, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, 1, ?)""",
                    (name, slug, desc, img, group, sort_order, now),
                )

        cat_map = {r["slug"]: r["id"] for r in conn.execute("SELECT id, slug FROM categories").fetchall()}

        # Seed products
        prod_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        if prod_count == 0:
            sample_reviews = [
                ("Rohan Kulkarni", 5, "Insane comfort for the price!", "Wore these on my college fest day for 9 hours straight — zero heel pain and everyone asked where I got them."),
                ("Sneha Nair", 5, "Looks way more expensive than ₹1.6k", "Super clean finishing, true to Indian UK sizing, and delivered in 2 days to Kochi."),
                ("Vikram Verma", 4, "Solid everyday pair", "Lightweight and breathable for Bengaluru weather. Cushioning feels soft from day one."),
                ("Ananya Iyer", 5, "Obsessed with the colorway!", "Exactly like the photos. Easy to wipe clean and pairs beautifully with jeans and dresses."),
                ("Karthik Reddy", 5, "Fast delivery & great grip", "Great traction on morning jogs. Will definitely pick another StreetSole pair soon."),
            ]
            for idx, p in enumerate(_seed_products()):
                cur = conn.execute(
                    """INSERT INTO products (
                        sku, name, slug, category_id, gender, collection_group,
                        short_description, description, brand, material, care_instructions,
                        mrp_inr, sale_price_inr, is_trending, is_best_seller, is_new_arrival, is_limited_offer,
                        rating_avg, rating_count, is_active, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'StreetSole', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)""",
                    (
                        p["sku"], p["name"], p["slug"], cat_map[p["category"]],
                        p["gender"], p["collection_group"], p["short_description"], p["description"],
                        p["material"], p["care_instructions"], p["mrp_inr"], p["sale_price_inr"],
                        p["is_trending"], p["is_best_seller"], p["is_new_arrival"], p["is_limited_offer"],
                        4.7 if idx % 2 == 0 else 4.5, 0, now, now,
                    ),
                )
                product_id = cur.lastrowid

                for sort_idx, (url, alt, color) in enumerate(p["images"]):
                    conn.execute(
                        """INSERT INTO product_images (product_id, image_url, alt_text, color_name, sort_order)
                           VALUES (?, ?, ?, ?, ?)""",
                        (product_id, url, alt, color, sort_idx),
                    )

                for c_idx, (color_name, color_hex) in enumerate(p["colors"]):
                    for s_idx, size_label in enumerate(p["sizes"]):
                        # Make a couple variants low stock so admin low-stock alerts work nicely
                        qty = 3 if (idx % 4 == 0 and c_idx == 0 and s_idx == 0) else max(2, p["base_stock"] - s_idx - (c_idx * 2))
                        sku_var = f"{p['sku']}-{c_idx+1}-{size_label.replace(' ', '')}"
                        conn.execute(
                            """INSERT INTO inventory (product_id, sku_variant, size_label, color_name, color_hex, stock_qty, is_active)
                               VALUES (?, ?, ?, ?, ?, ?, 1)""",
                            (product_id, sku_var, size_label, color_name, color_hex, qty),
                        )

                # Attach 2–3 reviews per product and refresh average
                revs = sample_reviews[idx % len(sample_reviews):] + sample_reviews[:idx % len(sample_reviews)]
                selected = revs[: (3 if idx < 6 else 2)]
                for r_name, r_rating, r_title, r_comment in selected:
                    conn.execute(
                        """INSERT INTO reviews (product_id, reviewer_name, rating, title, comment, is_verified_purchase, created_at)
                           VALUES (?, ?, ?, ?, ?, 1, ?)""",
                        (product_id, r_name, r_rating, r_title, r_comment, now),
                    )
                refresh_product_rating(conn, product_id)

        # Seed coupons
        coupon_count = conn.execute("SELECT COUNT(*) FROM coupons").fetchone()[0]
        if coupon_count == 0:
            future = (datetime.now(timezone.utc) + timedelta(days=180)).replace(microsecond=0).isoformat()
            coupons = [
                ("WELCOME10", "10% off your first StreetSole order (up to ₹400)", "percent", 10, 999, 400, 500, future),
                ("STREET200", "Flat ₹200 off orders above ₹1,799", "flat", 200, 1799, 200, 300, future),
                ("FESTIVE15", "15% off festive footwear picks (up to ₹600)", "percent", 15, 2499, 600, 200, future),
            ]
            for row in coupons:
                conn.execute(
                    """INSERT INTO coupons (code, description, discount_type, discount_value, min_order_inr, max_discount_inr, usage_limit, expires_at, is_active, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)""",
                    (*row, now),
                )

        # Seed 2 realistic sample orders for tracking & admin sales reports
        order_count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        if order_count == 0:
            p1 = conn.execute("SELECT id, name, slug, mrp_inr, sale_price_inr FROM products WHERE slug='volt-wave-chunky-sneaker'").fetchone()
            p2 = conn.execute("SELECT id, name, slug, mrp_inr, sale_price_inr FROM products WHERE slug='aerostride-pulse-running-shoes'").fetchone()
            if p1 and p2:
                addr_json = json.dumps({
                    "recipient_name": "Arjun Mehta",
                    "phone": "+91 9876543210",
                    "line1": "42, 12th Main Road, Indiranagar",
                    "line2": "Near Metro Station",
                    "city": "Bengaluru",
                    "state": "Karnataka",
                    "pincode": "560038",
                })
                d1 = (datetime.now(timezone.utc) - timedelta(days=5)).replace(microsecond=0).isoformat()
                d2 = (datetime.now(timezone.utc) - timedelta(days=1)).replace(microsecond=0).isoformat()

                cur1 = conn.execute(
                    """INSERT INTO orders (
                        order_number, user_id, customer_name, customer_email, customer_phone, shipping_address_json,
                        payment_method, payment_status, order_status, subtotal_inr, product_discount_inr,
                        coupon_code, coupon_discount_inr, shipping_fee_inr, gst_included_inr, total_inr,
                        tracking_note, stock_deducted, created_at, updated_at
                    ) VALUES ('SS-2026-1001', ?, 'Arjun Mehta', ?, '+91 9876543210', ?, 'razorpay', 'paid', 'delivered',
                              2999, 1300, 'WELCOME10', 170, 0, 164, 1529, 'Delivered at front gate — signed by Arjun.', 0, ?, ?)""",
                    (cust_id, demo_email, addr_json, d1, d1),
                )
                o1_id = cur1.lastrowid
                conn.execute(
                    """INSERT INTO order_items (order_id, product_id, variant_id, product_name, product_slug, image_url, size_label, color_name, quantity, unit_mrp_inr, unit_price_inr, line_total_inr)
                       VALUES (?, ?, NULL, ?, ?, '/assets/images/sneaker-cobalt.jpg', 'UK 9', 'White Cobalt', 1, ?, ?, ?)""",
                    (o1_id, p1["id"], p1["name"], p1["slug"], p1["mrp_inr"], p1["sale_price_inr"], p1["sale_price_inr"]),
                )
                conn.execute(
                    """INSERT INTO payments (order_id, gateway, mode, razorpay_order_id, razorpay_payment_id, razorpay_signature, amount_paise, currency, method_detail, status, created_at, updated_at)
                       VALUES (?, 'razorpay', 'demo_test', 'order_SS_seed1001', 'pay_SS_seed1001', 'verified_seed', 152900, 'INR', 'UPI (GPay)', 'captured', ?, ?)""",
                    (o1_id, d1, d1),
                )

                cur2 = conn.execute(
                    """INSERT INTO orders (
                        order_number, user_id, customer_name, customer_email, customer_phone, shipping_address_json,
                        payment_method, payment_status, order_status, subtotal_inr, product_discount_inr,
                        coupon_code, coupon_discount_inr, shipping_fee_inr, gst_included_inr, total_inr,
                        tracking_note, stock_deducted, created_at, updated_at
                    ) VALUES ('SS-2026-1002', ?, 'Arjun Mehta', ?, '+91 9876543210', ?, 'razorpay', 'paid', 'shipped',
                              3299, 1400, NULL, 0, 0, 204, 1899, 'Dispatched via BlueDart Air — AWB BD948271630IN.', 0, ?, ?)""",
                    (cust_id, demo_email, addr_json, d2, d2),
                )
                o2_id = cur2.lastrowid
                conn.execute(
                    """INSERT INTO order_items (order_id, product_id, variant_id, product_name, product_slug, image_url, size_label, color_name, quantity, unit_mrp_inr, unit_price_inr, line_total_inr)
                       VALUES (?, ?, NULL, ?, ?, '/assets/images/running-coral.jpg', 'UK 9', 'Coral Charcoal', 1, ?, ?, ?)""",
                    (o2_id, p2["id"], p2["name"], p2["slug"], p2["mrp_inr"], p2["sale_price_inr"], p2["sale_price_inr"]),
                )
                conn.execute(
                    """INSERT INTO payments (order_id, gateway, mode, razorpay_order_id, razorpay_payment_id, razorpay_signature, amount_paise, currency, method_detail, status, created_at, updated_at)
                       VALUES (?, 'razorpay', 'demo_test', 'order_SS_seed1002', 'pay_SS_seed1002', 'verified_seed', 189900, 'INR', 'HDFC Debit Card', 'captured', ?, ?)""",
                    (o2_id, d2, d2),
                )

        conn.commit()
    finally:
        conn.close()


def refresh_product_rating(conn: sqlite3.Connection, product_id: int) -> None:
    row = conn.execute(
        "SELECT COALESCE(AVG(rating), 0) AS avg_r, COUNT(*) AS cnt FROM reviews WHERE product_id = ?",
        (product_id,),
    ).fetchone()
    avg_r = round(float(row["avg_r"]), 1) if row["cnt"] > 0 else 0.0
    conn.execute(
        "UPDATE products SET rating_avg = ?, rating_count = ? WHERE id = ?",
        (avg_r, int(row["cnt"]), product_id),
    )


def row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None
