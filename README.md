# MediGrid AI — Intelligent Healthcare Inventory & Redistribution Network

MediGrid AI is a centralized healthcare medicine inventory monitoring, expiry-aware safety stock intelligence, and geospatial hospital redistribution platform.

> **Disclaimer**: All hospital names, coordinates (around Chennai, Tamil Nadu, India), medicine batches, sales, and transfer proposals included in this prototype are **simulated DEMO DATA**. This application uses explainable rule-based calculations and weighted moving-average demand forecasting rather than deep learning models.

---

## Architecture Overview

- **Backend**: Python 3.12, FastAPI (modular monolith), SQLAlchemy, Pandas, NumPy, Scikit-learn, Uber H3 (`h3`), PyJWT
- **Frontend**: React 18, TypeScript, Tailwind CSS, React Router, Recharts, Leaflet + OpenStreetMap
- **Database**:
  - **PostgreSQL + PostGIS** (`backend/schema_postgis.sql`) supported via `DATABASE_URL`
  - **Local Development Alternative**: When PostgreSQL/PostGIS is not configured, MediGrid AI automatically uses a documented local SQLite database (`medigrid_local.db`) combined with Uber H3 hexagonal grid indexing and Haversine GPS distance calculation. The active database mode is transparently exposed at `GET /api/health` and in **Settings**.

---

## Installation & Setup

### 1. Backend Setup

```powershell
cd C:\Users\user\.gemini\antigravity\scratch\medigrid-ai\backend
# Activate virtual environment (or create with uv / python -m venv .venv)
.\.venv\Scripts\Activate.ps1
# If installing fresh:
pip install -r requirements.txt
```

Optional environment configuration (copy `backend/.env.example` to `backend/.env`):
- `DATABASE_URL=sqlite:///./medigrid_local.db` (default local dev)
- Or for PostgreSQL + PostGIS: `DATABASE_URL=postgresql+psycopg2://postgres:password@localhost:5432/medigrid_ai` (run `backend/schema_postgis.sql` first)
- `JWT_SECRET=your-secret-key`

### 2. Frontend Setup

```powershell
cd C:\Users\user\.gemini\antigravity\scratch\medigrid-ai\frontend
npm install
```

---

## Commands to Start Both Servers

### Terminal 1 — Start FastAPI Backend (`http://127.0.0.1:8000`)

```powershell
cd C:\Users\user\.gemini\antigravity\scratch\medigrid-ai\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Terminal 2 — Start React Vite Frontend (`http://localhost:5173`)

```powershell
cd C:\Users\user\.gemini\antigravity\scratch\medigrid-ai\frontend
npm run dev
```

*(Note: Vite proxies `/api/*` requests directly to `http://127.0.0.1:8000`.)*

---

## Demo Login Credentials (Password: `medigrid123`)

| Hospital (DEMO DATA) | Role | Email | Password |
| :--- | :--- | :--- | :--- |
| Adyar Metro General Hospital (Hospital A) | Hospital Admin | `admin.adyar@medigrid.demo` | `medigrid123` |
| Adyar Metro General Hospital (Hospital A) | Pharmacy Staff | `pharmacy.adyar@medigrid.demo` | `medigrid123` |
| Adyar Metro General Hospital (Hospital A) | Inventory Manager | `inventory.adyar@medigrid.demo` | `medigrid123` |
| T. Nagar Apex Medical Centre (Hospital B) | Hospital Admin | `admin.tnagar@medigrid.demo` | `medigrid123` |
| Velachery Care Institute (Hospital C) | Hospital Admin | `admin.velachery@medigrid.demo` | `medigrid123` |
| Anna Nagar Lifeline Hospital (Hospital D) | Hospital Admin | `admin.annanagar@medigrid.demo` | `medigrid123` |

---

## Demo Workflow & Judge Scenarios (A–F)

1. **Scenario A (Minimum Stock Violation)**: Sign in as `admin.adyar@medigrid.demo`. On **Overview** and **Medicine Inventory**, observe **Meropenem 1g IV** has 30 usable units vs 80 minimum safety stock (deficit 50, `CRITICAL` priority).
2. **Scenario B (Sufficient Stock / Low Priority)**: Sign in as `admin.tnagar@medigrid.demo`. Observe **Meropenem 1g IV** has 120 usable units vs 80 safety stock. Submitting a request yields `LOW` priority (allowed, not rejected), and **Procurement** marks it `MONITOR`.
3. **Scenario C (Expiry-Aware Stock Calculation)**: Sign in as `admin.velachery@medigrid.demo` and open **AI Intelligence Centre → Expiry-Aware Minimum Stock**. **Enoxaparin Sodium 40mg** shows 100 physical units (40 expiring in 15 days + 60 expiring in 90 days) vs 80 safety stock, flagging an early warning because unused expiry drops projected usable stock below 80.
4. **Scenario D (Donor Eligibility)**: From Adyar (`admin.adyar@medigrid.demo`), search **Insulin Glargine 100 IU** in **Hospital Network**. **Anna Nagar Lifeline Hospital** shows 150 usable units vs 100 safety stock, recommending at most 50 transferable units.
5. **Scenario E (Complete Redistribution Workflow)**: From `admin.tnagar@medigrid.demo` → **Redistribution Centre**, locate Proposal #1 (25 units of Meropenem to Adyar). Click **Revalidate & Approve** (reserves donor batch stock), then **Mark Simulated Transfer Completed** to update both hospitals' inventories and stock transaction ledgers.
6. **Scenario F (No Suitable Donor → Procurement)**: From `admin.velachery@medigrid.demo` → **Procurement**, **Enoxaparin Sodium 40mg** shows `PROCUREMENT` with reasons why nearby hospitals cannot transfer surplus.

---

## Forecasting & Expiry Calculation Logic

- **Demand Forecasting**: Weighted moving average over the past 30 days (`0.5 × 7-day MA + 0.3 × 14-day MA + 0.2 × 30-day MA`) plus a Scikit-learn `LinearRegression` trend indicator. Medicines with zero 30-day history default to `0.0/day` and display an insufficient-data flag.
- **FEFO Simulation & Expiry Surplus**: Unexpired, unreserved batches are consumed day-by-day in ascending expiry order (FEFO). Any remaining units when a batch reaches its expiry date are recorded as `potential_expiry_surplus` and excluded from `projected_usable_stock`.
- **Transferable Surplus**: `max(0, min(donor_usable_stock, donor_14d_projected_usable) - donor_minimum_safety_stock)`, capped by eligible unexpired batch stock (shelf life ≥ 15 days).

---

## Automated Tests

```powershell
cd C:\Users\user\.gemini\antigravity\scratch\medigrid-ai\backend
.\.venv\Scripts\python.exe -m pytest -v
```
