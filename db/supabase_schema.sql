-- =============================================================================
-- StreetSole Footwear E-Commerce — Production Supabase / PostgreSQL Schema
-- =============================================================================
-- Matches the local SQLite database schema 1:1 so you can migrate seamlessly
-- to Supabase PostgreSQL with Row Level Security (RLS) enabled.
-- Run inside the Supabase SQL Editor.

create extension if not exists "pgcrypto";

-- 1. Customers / Profiles (extends Supabase auth.users)
create table if not exists public.customers (
  id uuid primary key default gen_random_uuid(),
  auth_user_id uuid unique references auth.users(id) on delete cascade,
  full_name text not null,
  email text not null unique,
  phone text default '',
  role text not null default 'customer' check (role in ('customer', 'admin')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 2. Categories
create table if not exists public.categories (
  id bigserial primary key,
  name text not null unique,
  slug text not null unique,
  description text default '',
  image_url text default '',
  collection_group text default 'all',
  sort_order int not null default 0,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);

-- 3. Products
create table if not exists public.products (
  id bigserial primary key,
  sku text not null unique,
  name text not null,
  slug text not null unique,
  category_id bigint not null references public.categories(id) on delete restrict,
  gender text not null default 'unisex' check (gender in ('men', 'women', 'unisex', 'kids')),
  collection_group text not null default 'casual',
  short_description text not null default '',
  description text not null default '',
  brand text not null default 'StreetSole',
  material text not null default '',
  care_instructions text not null default '',
  mrp_inr int not null check (mrp_inr >= 0),
  sale_price_inr int not null check (sale_price_inr >= 0),
  is_trending boolean not null default false,
  is_best_seller boolean not null default false,
  is_new_arrival boolean not null default false,
  is_limited_offer boolean not null default false,
  rating_avg numeric(3,2) not null default 0,
  rating_count int not null default 0,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 4. Product Images
create table if not exists public.product_images (
  id bigserial primary key,
  product_id bigint not null references public.products(id) on delete cascade,
  image_url text not null,
  alt_text text default '',
  color_name text default '',
  sort_order int not null default 0
);

-- 5. Product Inventory / Variants (Size + Color + Stock)
create table if not exists public.inventory (
  id bigserial primary key,
  product_id bigint not null references public.products(id) on delete cascade,
  sku_variant text not null unique,
  size_label text not null,
  color_name text not null,
  color_hex text not null default '#111827',
  stock_qty int not null default 0 check (stock_qty >= 0),
  price_override_inr int,
  is_active boolean not null default true,
  unique (product_id, size_label, color_name)
);

-- 6. Addresses
create table if not exists public.addresses (
  id bigserial primary key,
  customer_id uuid not null references public.customers(id) on delete cascade,
  label text not null default 'Home',
  recipient_name text not null,
  phone text not null,
  line1 text not null,
  line2 text default '',
  city text not null,
  state text not null,
  pincode text not null check (pincode ~ '^[1-9][0-9]{5}$'),
  is_default boolean not null default false,
  created_at timestamptz not null default now()
);

-- 7. Cart Items
create table if not exists public.cart_items (
  id bigserial primary key,
  customer_id uuid references public.customers(id) on delete cascade,
  guest_token text,
  product_id bigint not null references public.products(id) on delete cascade,
  variant_id bigint not null references public.inventory(id) on delete cascade,
  quantity int not null check (quantity > 0 and quantity <= 20),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 8. Wishlist
create table if not exists public.wishlist (
  id bigserial primary key,
  customer_id uuid references public.customers(id) on delete cascade,
  guest_token text,
  product_id bigint not null references public.products(id) on delete cascade,
  created_at timestamptz not null default now(),
  unique (customer_id, product_id)
);

-- 9. Coupons
create table if not exists public.coupons (
  id bigserial primary key,
  code text not null unique,
  description text default '',
  discount_type text not null check (discount_type in ('percent', 'flat')),
  discount_value int not null check (discount_value > 0),
  min_order_inr int not null default 0,
  max_discount_inr int,
  usage_limit int,
  used_count int not null default 0,
  expires_at timestamptz,
  is_active boolean not null default true,
  created_at timestamptz not null default now()
);

-- 10. Orders
create table if not exists public.orders (
  id bigserial primary key,
  order_number text not null unique,
  customer_id uuid references public.customers(id) on delete set null,
  customer_name text not null,
  customer_email text not null,
  customer_phone text not null,
  shipping_address_json jsonb not null,
  payment_method text not null check (payment_method in ('razorpay', 'cod')),
  payment_status text not null default 'pending' check (payment_status in ('pending', 'paid', 'failed', 'cancelled', 'refunded', 'cod_pending')),
  order_status text not null default 'pending' check (order_status in ('pending', 'confirmed', 'packed', 'shipped', 'out_for_delivery', 'delivered', 'cancelled', 'refunded')),
  subtotal_inr int not null,
  product_discount_inr int not null default 0,
  coupon_code text,
  coupon_discount_inr int not null default 0,
  shipping_fee_inr int not null default 0,
  gst_included_inr int not null default 0,
  total_inr int not null,
  tracking_note text default '',
  stock_deducted boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 11. Order Items
create table if not exists public.order_items (
  id bigserial primary key,
  order_id bigint not null references public.orders(id) on delete cascade,
  product_id bigint references public.products(id) on delete set null,
  variant_id bigint references public.inventory(id) on delete set null,
  product_name text not null,
  product_slug text not null,
  image_url text default '',
  size_label text not null,
  color_name text not null,
  quantity int not null check (quantity > 0),
  unit_mrp_inr int not null,
  unit_price_inr int not null,
  line_total_inr int not null
);

-- 12. Payments (Razorpay & COD Ledger)
create table if not exists public.payments (
  id bigserial primary key,
  order_id bigint not null references public.orders(id) on delete cascade,
  gateway text not null default 'razorpay',
  mode text not null default 'test',
  razorpay_order_id text,
  razorpay_payment_id text,
  razorpay_signature text,
  amount_paise int not null,
  currency text not null default 'INR',
  method_detail text default '',
  status text not null default 'created' check (status in ('created', 'authorized', 'captured', 'failed', 'cancelled', 'refunded')),
  failure_reason text default '',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- 13. Reviews
create table if not exists public.reviews (
  id bigserial primary key,
  product_id bigint not null references public.products(id) on delete cascade,
  customer_id uuid references public.customers(id) on delete set null,
  reviewer_name text not null,
  rating int not null check (rating between 1 and 5),
  title text default '',
  comment text not null,
  is_verified_purchase boolean not null default false,
  created_at timestamptz not null default now()
);

-- Indexes
create index if not exists idx_products_category on public.products(category_id);
create index if not exists idx_inventory_product on public.inventory(product_id);
create index if not exists idx_orders_customer on public.orders(customer_id);
create index if not exists idx_orders_number on public.orders(order_number);
create index if not exists idx_payments_order on public.payments(order_id);
create index if not exists idx_reviews_product on public.reviews(product_id);

-- =============================================================================
-- Row Level Security (RLS) Policies
-- =============================================================================
alter table public.customers enable row level security;
alter table public.categories enable row level security;
alter table public.products enable row level security;
alter table public.product_images enable row level security;
alter table public.inventory enable row level security;
alter table public.addresses enable row level security;
alter table public.cart_items enable row level security;
alter table public.wishlist enable row level security;
alter table public.orders enable row level security;
alter table public.order_items enable row level security;
alter table public.payments enable row level security;
alter table public.reviews enable row level security;
alter table public.coupons enable row level security;

-- Helper function checking admin role
create or replace function public.is_admin()
returns boolean language sql stable security definer as $$
  select exists (
    select 1 from public.customers
    where auth_user_id = auth.uid() and role = 'admin'
  );
$$;

-- Public catalog read
create policy "public read categories" on public.categories for select using (is_active = true);
create policy "public read products" on public.products for select using (is_active = true);
create policy "public read product_images" on public.product_images for select using (true);
create policy "public read inventory" on public.inventory for select using (is_active = true);
create policy "public read reviews" on public.reviews for select using (true);

-- Customer self-access
create policy "own customer read/update" on public.customers for all
  using (auth_user_id = auth.uid() or public.is_admin());
create policy "own addresses" on public.addresses for all
  using (customer_id in (select id from public.customers where auth_user_id = auth.uid()) or public.is_admin());
create policy "own cart" on public.cart_items for all
  using (customer_id in (select id from public.customers where auth_user_id = auth.uid()) or public.is_admin());
create policy "own wishlist" on public.wishlist for all
  using (customer_id in (select id from public.customers where auth_user_id = auth.uid()) or public.is_admin());
create policy "own orders read" on public.orders for select
  using (customer_id in (select id from public.customers where auth_user_id = auth.uid()) or public.is_admin());
create policy "own order items read" on public.order_items for select
  using (order_id in (select id from public.orders where customer_id in (select id from public.customers where auth_user_id = auth.uid())) or public.is_admin());

-- Admin full management
create policy "admin manage categories" on public.categories for all using (public.is_admin());
create policy "admin manage products" on public.products for all using (public.is_admin());
create policy "admin manage images" on public.product_images for all using (public.is_admin());
create policy "admin manage inventory" on public.inventory for all using (public.is_admin());
create policy "admin manage coupons" on public.coupons for all using (public.is_admin());
create policy "admin manage orders" on public.orders for all using (public.is_admin());
create policy "admin manage payments" on public.payments for all using (public.is_admin());
