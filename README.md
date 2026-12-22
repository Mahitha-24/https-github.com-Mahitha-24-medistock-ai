# MediStock AI — Smart Pharmacy & Medical Inventory Management System

MediStock AI is a responsive, full-stack web application built with **HTML5, CSS3, Vanilla JavaScript, Python (Flask), and MongoDB** to help pharmacies, clinics, and medical stores track medicine stock, expiry dates, suppliers, stock movements, and smart reorder recommendations — **100% locally with zero cloud lock-in**.

---

## Key Features

- **Modern Landing Page & Responsive Dashboard** — Works smoothly on mobile, tablet, and desktop with a collapsible sidebar drawer.
- **Secure User Authentication** — Registration and login using salted Werkzeug password hashing and HS256 JWT tokens, with per-pharmacy isolated data.
- **Medicine Inventory CRUD** — Add, edit, delete, search, filter (category & status), sort, and export medicines to CSV.
- **Suppliers Directory CRUD** — Track pharmaceutical vendors, contact details, delivery lead times, and linked SKU counts.
- **Stock In / Out Ledger** — Record restocks and patient dispenses with automatic balance updates, negative-stock protection, and full transaction history.
- **Low-Stock & Expiry Alerts** — Automatic status badges (`In Stock`, `Low Stock`, `Expiring Soon`, `Out of Stock`, `Expired`) and value-at-risk calculation.
- **Smart AI Reorder Insights** — Rule-based velocity analytics estimating daily consumption, days of coverage, urgency ranking, and suggested order quantities.
- **One-Click Sample Data Loader** — Populate realistic suppliers, medicines, and transactions directly from the dashboard (or via `backend/seed.py`).
- **Offline-Ready SVG Charts** — Crisp 7-day stock flow bar chart and category value donut chart built without external charting CDNs.

---

## Project Structure

```text
medistock.ai/
├── .env.example              # Environment configuration template (never commit .env!)
├── .gitignore                # Excludes .env, venv, __pycache__, etc.
├── requirements.txt          # Python dependencies
├── README.md                 # Documentation, setup & GitHub guide
├── backend/
│   ├── __init__.py           # Backend package marker
│   ├── config.py             # Loads environment variables safely
│   ├── database.py           # MongoDB client, collections & index setup
│   ├── auth_utils.py         # JWT creation/validation & @token_required decorator
│   ├── validators.py         # Input validation, date & stock status helpers
│   ├── app.py                # Flask app (serves REST APIs + static frontend)
│   ├── seed.py               # Optional CLI script to seed demo user & data
│   └── routes/
│       ├── __init__.py
│       ├── auth.py           # /api/auth/* (register, login, profile)
│       ├── medicines.py      # /api/medicines/* (full CRUD + filters)
│       ├── suppliers.py      # /api/suppliers/* (full CRUD)
│       ├── transactions.py   # /api/transactions/* (stock in/out ledger)
│       └── dashboard.py      # /api/dashboard/* (KPIs, charts, insights, sample data)
└── frontend/
    ├── index.html            # Attractive home / landing page
    ├── login.html            # Tabbed login & registration page
    ├── dashboard.html        # Full responsive SPA-style dashboard
    ├── css/
    │   ├── styles.css        # Design tokens, buttons, forms, badges, toasts
    │   ├── landing.css       # Home page styles
    │   ├── auth.css          # Auth page split layout
    │   └── dashboard.css     # Sidebar, KPI cards, tables, modals, responsive rules
    └── js/
        ├── config.js         # API base URL auto-detection
        ├── api.js            # Fetch wrapper, JWT headers, toasts, escaping
        ├── landing.js        # Mobile menu & auth-aware CTA
        ├── auth.js           # Login/register handlers & validation
        ├── charts.js         # Zero-dependency SVG bar & donut charts
        └── dashboard.js      # Dashboard controller & CRUD interactions
```

---

## Tech Stack

| Layer | Technology |
| --- | --- |
| **Frontend** | HTML5, CSS3 (Grid/Flexbox), Vanilla JavaScript (ES6+ Fetch API) |
| **Backend** | Python 3.10+, Flask 3, Flask-CORS, PyJWT, Werkzeug |
| **Database** | MongoDB (PyMongo driver) |
| **Config** | `python-dotenv` with `.env.example` template |

---

## Local Setup & Execution Guide

### Prerequisites

1. **Python 3.10 or higher** — verify with `python --version`
2. **MongoDB Community Server** running locally on `mongodb://localhost:27017`
   - Windows: ensure the **MongoDB Server** service is started (`Services` app or `net start MongoDB`).
   - macOS: `brew services start mongodb-community`
   - Linux: `sudo systemctl start mongod`
3. **Git** (for Phase 4 GitHub push)

### Step 1: Create & Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
cd d:\medistock.ai
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**macOS / Linux:**
```bash
cd medistock.ai
python3 -m venv venv
source venv/bin/activate
```

### Step 2: Install Python Dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables

Copy `.env.example` to `.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Open `.env` and replace `SECRET_KEY` with a strong random string (for example, generated via `python -c "import secrets; print(secrets.token_hex(32))"`). Never commit `.env` to Git!

### Step 4: (Optional) Seed Demo Data via CLI

```bash
python backend/seed.py
```

This creates a local demo account (`demo@medistock.ai`, password configured via `DEMO_PASSWORD` or `Demo@1234`) along with 3 suppliers, 10 medicines, and 10 stock transactions.

Alternatively, skip `seed.py`, register your own account in the browser, and click **Load Sample Data** on the dashboard banner.

### Step 5: Run the Application

```bash
python backend/app.py
```

Open your browser and visit:

- **Home Page:** `http://localhost:5000`
- **Login / Register:** `http://localhost:5000/login.html`
- **Dashboard:** `http://localhost:5000/dashboard.html`
- **API Health Check:** `http://localhost:5000/api/health`

*(Optional: If you prefer running the frontend via VS Code Live Server on port `5500`, `frontend/js/config.js` automatically points API requests to `http://localhost:5000/api`.)*

---

## REST API Reference

| Method | Endpoint | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/health` | Public | Flask + MongoDB health check |
| `POST` | `/api/auth/register` | Public | Register a new pharmacy user |
| `POST` | `/api/auth/login` | Public | Log in and receive JWT token |
| `GET` | `/api/auth/me` | Bearer JWT | Get current user profile |
| `PUT` | `/api/auth/me` | Bearer JWT | Update profile details |
| `GET` | `/api/medicines` | Bearer JWT | List medicines (`?search=&category=&status=&sort=`) |
| `GET` | `/api/medicines/<id>` | Bearer JWT | Get single medicine |
| `POST` | `/api/medicines` | Bearer JWT | Create medicine (+ opening stock log) |
| `PUT` | `/api/medicines/<id>` | Bearer JWT | Update medicine (+ adjustment log if qty changed) |
| `DELETE` | `/api/medicines/<id>` | Bearer JWT | Delete medicine |
| `GET` | `/api/suppliers` | Bearer JWT | List suppliers (`?search=`) |
| `POST` | `/api/suppliers` | Bearer JWT | Create supplier |
| `PUT` | `/api/suppliers/<id>` | Bearer JWT | Update supplier & sync medicine labels |
| `DELETE` | `/api/suppliers/<id>` | Bearer JWT | Delete supplier (safely unlinks medicines) |
| `GET` | `/api/transactions` | Bearer JWT | List stock movements (`?type=&search=&limit=`) |
| `POST` | `/api/transactions` | Bearer JWT | Record Stock In / Out & update stock balance |
| `GET` | `/api/dashboard/summary` | Bearer JWT | KPIs, charts, alerts & AI reorder insights |
| `POST` | `/api/dashboard/load-sample` | Bearer JWT | Load sample data for an empty account |

---

## Manual Testing Checklist

1. **Health Check:** Open `http://localhost:5000/api/health` and confirm `"connected": true`.
2. **Auth:** Register a new account, sign out, and sign back in with the same credentials.
3. **Sample Data:** Click **Load Sample Data** on the empty Overview banner and verify KPIs, charts, alerts, and transactions populate.
4. **Medicines CRUD:** Add a medicine, edit its price/quantity, filter by status (`Low / Out of Stock`), export CSV, and delete a test entry.
5. **Suppliers CRUD:** Add a supplier, link it to a medicine, edit the supplier name (verify it syncs in the medicine table), then delete the test supplier.
6. **Transactions:** Record a **Stock In** movement (balance increases) and try a **Stock Out** movement greater than available stock (verify friendly error toast/alert blocks negative stock).
7. **Alerts & AI Insights:** Click **Quick Restock** from an insight card and verify the stock modal pre-fills the suggested reorder quantity.
8. **Responsive UI:** Resize browser to mobile width (~375px) and verify the sidebar drawer, tables, and forms adapt cleanly.

---

## Phase 4: Push to GitHub

1. Create a new empty repository on GitHub (e.g., `medistock-ai`). Do **not** commit your `.env` file.
2. Run these commands from `d:\medistock.ai`:

```bash
git init
git add .
git status   # Confirm .env and venv/ are NOT listed!
git commit -m "Initial commit: MediStock AI full-stack Flask + MongoDB app"
git branch -M main
git remote add origin https://github.com/<your-username>/medistock-ai.git
git push -u origin main
```

---

## Security Notes

- Passwords are hashed using Werkzeug (`generate_password_hash`).
- Sensitive configuration (`SECRET_KEY`, `MONGO_URI`) lives in `.env`, which is ignored by `.gitignore`.
- All user-generated text rendered in the UI is HTML-escaped to prevent XSS.
- Never commit API keys, database credentials, or `.env` files to version control.
