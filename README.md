# CHAI & BUNS — Tea Shop & Burger Shop Online Ordering Platform

> **Fresh Sips. Juicy Bites. Happy Moments.**

A full-stack, responsive online food ordering website built with **Django 5.2 (LTS)**, **Django Templates**, **Bootstrap 5**, **vanilla JavaScript (Fetch/AJAX)**, and **Chart.js**. Designed for a modern Indian café serving Masala Chai, Filter Coffee, Cold Coffee, Samosas, Puffs, Fries, Burgers, and Value Combos in Indian Rupees (`₹`).

---

## Features

### Customer Storefront
- **Home Page**: Editorial hero banner, featured categories, best-selling products, interactive coupon offer cards (click-to-copy), combo meals, Why Choose Us, customer reviews, food gallery, and contact form.
- **Menu & Discovery**: 26 seeded items across 5 categories (`Tea`, `Coffee`, `Snacks`, `Burgers`, `Combos`), live search, category tabs, Veg / Egg / Non-Veg indicators, bestseller filter, price/rating sorting, and pagination.
- **Customization & Quick-View Modal**: Product detail pages and AJAX quick-view popups with size selection (`Regular` / `Medium` / `Large`), optional paid add-ons, special instructions, and live price calculation.
- **Persistent Cart**: Works for both **guests** (session-based) and **logged-in users** (automatically merged on login/register!). AJAX quantity controls, free-delivery threshold tracker (`₹299`), and server-validated coupons.
- **Checkout & Tracking**: Guest or logged-in checkout, saved address quick-fill, Home Delivery vs. Shop Pickup, COD / Pay at Shop / optional UPI reference, server-side total recalculation, immutable price snapshots, animated confirmation page, and 5-stage visual Order Tracking timeline with ownership checks.
- **Customer Account**: Registration, Login, Logout, Forgot Password reset flow, Profile editing, Saved Addresses CRUD, Order History, 1-click Reorder, and Wishlist.

### Custom Admin Dashboard (`/dashboard/`)
- Protected strictly by staff authorization.
- KPI cards (Total/Today's Revenue, Total/Today's Orders, Pending/Completed, Customers).
- **Chart.js** 7-day revenue trend & best-selling items charts.
- Full CRUD management for **Products**, **Categories**, **Orders** (with live status & payment updates), **Customers**, **Coupons**, and **Contact Messages**.

### Security & Architecture
- Secrets loaded from `.env` via `python-dotenv` (never hardcoded).
- CSRF protection, password hashing, `HttpOnly` sessions, upload validation (image type & 5 MB cap).
- Server-side price, discount, and delivery fee validation on checkout.
- Strict order ownership verification (`403`/`404` for unauthorized access).
- SQLite locally; switches seamlessly to **PostgreSQL** via `.env`.
- WhiteNoise static file serving, `robots.txt`, `sitemap.xml`, custom `404.html` & `500.html`.

---

## Project Structure

```text
store/
├── config/       # Django settings, root URLs, WSGI/ASGI
├── core/         # Home, contact, SEO endpoints, context processor, custom error pages
├── menu/         # Categories, products, add-ons, reviews, wishlist, seed_data command
├── cart/         # Session/user cart models, cart merging utils, AJAX endpoints
├── orders/       # Coupons, orders, price snapshots, checkout, tracking
├── accounts/     # Profiles, addresses, auth, password reset, reorder
├── dashboard/    # Custom staff analytics & CRUD dashboard (Chart.js)
├── templates/    # Bootstrap 5 + Django HTML templates
├── static/       # Custom CSS, JS, hero image
├── media/        # Uploaded/seeded product & category images
└── requirements.txt
```

---

## Local Setup (Windows PowerShell)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create .env from template and set a random DJANGO_SECRET_KEY
Copy-Item .env.example .env

# 4. Run database migrations
python manage.py migrate

# 5. Seed demo categories, products, add-ons, coupons, reviews & sample orders
python manage.py seed_data

# 6. Create your admin account (for /dashboard/ and /admin/)
python manage.py createsuperuser

# 7. Run automated tests
python manage.py test

# 8. Start development server
python manage.py runserver
```

Visit **http://127.0.0.1:8000/** for the storefront, **http://127.0.0.1:8000/dashboard/** for the custom admin dashboard, and **http://127.0.0.1:8000/admin/** for Django Admin.

---

## Sample Coupons (Seeded)
- `WELCOME20` — 20% off (min ₹99, cap ₹100)
- `CHAI50` — Flat ₹50 off (min ₹249)
- `BURGER15` — 15% off (min ₹149, cap ₹80)
- `FREESHIP` — Flat ₹30 off (min ₹129)

## Demo Customer Accounts (Local Testing Only)
- `ananya` / `rohan` / `priya` (password: `ChaiDemo@2026`)

> Do **not** use seeded demo passwords in production.

---

## PostgreSQL & Production Deployment

1. Install the PostgreSQL driver:
   ```bash
   pip install "psycopg[binary]>=3.2"
   ```
2. Set production values in your environment / `.env`:
   ```env
   DJANGO_DEBUG=False
   DJANGO_SECRET_KEY=<strong-random-key>
   DJANGO_ALLOWED_HOSTS=yourdomain.com
   DB_ENGINE=django.db.backends.postgresql
   DB_NAME=chai_and_buns
   DB_USER=postgres
   DB_PASSWORD=<strong-db-password>
   DB_HOST=127.0.0.1
   DB_PORT=5432
   ```
3. Run `python manage.py collectstatic --noinput` and `python manage.py migrate`.
4. Serve with `gunicorn config.wsgi:application` behind HTTPS (e.g., Render, Railway, or Nginx).

