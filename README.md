# PharmaTrack – Pharmaceutical Inventory and Distribution Management System

**PharmaTrack** is an enterprise pharmaceutical supply-chain management platform unifying procurement, multi-warehouse inventory control, batch traceability, First-Expiry-First-Out (FEFO) allocation, cold-chain monitoring, automated billing, and AI-powered demand forecasting.

> **Important Disclaimer:** PharmaTrack operates exclusively on synthetic/operational supply-chain datasets for inventory & logistics decision support. It **does not** manage confidential patient records or provide medical prescriptions or clinical treatment recommendations.

---

## Problem Statement

Pharmaceutical distributors and hospital pharmacies face strict regulatory and operational constraints across fragmented systems:
- Expired or temperature-compromised biologics create waste and patient safety hazards when FEFO allocation and cold-chain excursions are tracked manually.
- Lack of transactional stock reservations and audit trails risks negative inventory, duplicate adjustments, or unapproved high-value procurement.
- Static reorder thresholds miss seasonal demand shifts, resulting in either costly overstock nearing expiry or critical stockouts.

## Proposed Solution

PharmaTrack provides a single transaction-safe, role-governed platform backed by Django REST Framework, PostgreSQL, Redis/Channels, React + TypeScript, and Scikit-learn/XGBoost:
- **8-Role RBAC Isolation** (`Super Admin`, `Pharmacist`, `Warehouse Manager`, `Supplier`, `Distributor`, `Finance Manager`, `Quality Control Officer`, `Auditor`).
- **Transactional Stock & Batch Integrity** preventing negative stock, expired fulfillment, over-receipts, and non-cold-chain carrier assignment.
- **Chronological AI Forecasting & Anomaly Detection** comparing a statistical baseline against `XGBRegressor` with explicit uncertainty bands and non-clinical disclosures.

---

## Key Features

- **Authentication & Security:** UUID users, SimpleJWT rotation + token blacklist, rate limiting, HTML/code input sanitization, and immutable `AuditLog` tracking.
- **Pharmaceutical Catalog:** Categories, manufacturers, dosage forms, Code128 barcodes & QR code generation/scanning, CSV bulk import/export.
- **Multi-Warehouse Inventory & Batches:** Stock entries, removals, transfers, cycle adjustments, expiry countdown alerts, quarantine sweeps, FEFO allocation, recalls, and damaged stock logs.
- **Procurement & Distribution:** Purchase requisitions, `$5,000` Finance Manager PO approval threshold, Goods Receipt batch sync, B2B credit-checked sales orders, carrier cold-chain guard, and SHA-256 Proof of Delivery.
- **Billing & Finance:** Order-to-invoice automation, tax/discount rules, partial & full settlement, AR aging buckets, supplier payables, and ReportLab PDF invoices.
- **AI Analytics & Cold-Chain Monitoring:** Chronological demand forecasting, shortage/overstock risk alerts, MAD Z-score + IsolationForest anomaly detection, and `TemperatureLog` excursion notifications.

---

## Technology Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Shadcn-style UI, Framer Motion, React Router, TanStack Query, Axios, Recharts, Lucide React |
| **Backend** | Python 3.13, Django, Django REST Framework, SimpleJWT, Celery, Redis, Django Channels, drf-spectacular (OpenAPI/Swagger), ReportLab |
| **Database** | PostgreSQL (production/Docker), Django ORM migrations, composite indexes, `select_related` / `prefetch_related`, atomic transactions |
| **AI / ML** | Pandas, NumPy, Scikit-learn (`IsolationForest`), XGBoost (`XGBRegressor`), chronological 80/20 evaluation |
| **Testing & DevOps** | Pytest, Vitest, Playwright (Chromium), Ruff, ESLint, Prettier, Docker, Docker Compose, GitHub Actions CI (`deployment/ci/github-actions-ci.yml`) |

---

## System Architecture

```mermaid
flowchart LR
    UI["React + TypeScript SPA (Vite)"] -->|"HTTPS / REST + JWT"| API["Django REST Framework + Channels"]
    UI -->|"WebSocket /ws/inventory/"| API
    API -->|"ORM + Atomic Locks"| DB["PostgreSQL 16"]
    API -->|"Cache / Channels / Queue"| REDIS["Redis 7"]
    API -->|"Workers"| CELERY["Celery Async Tasks"]
    API -->|"Training & Inference"| ML["ML Pipeline (XGBoost & IsolationForest)"]
```

## Database Architecture

PharmaTrack persists **42 normalized Django models** across 10 modular apps (`accounts`, `products`, `inventory`, `batches`, `procurement`, `orders`, `billing`, `analytics`, `notifications`, `core`), enforcing unique codes, foreign-key integrity (`PROTECT`/`CASCADE`), database-level composite indexes, and row-safe `transaction.atomic()` updates.

---

## Dashboard Screenshots

### Supply Chain Control Center
![Supply Chain Control Center](docs/screenshots/dashboard.png)

### AI Demand Forecasting & Anomaly Intelligence
![AI Demand Forecasting Dashboard](docs/screenshots/analytics.png)

---

## Installation & Environment Configuration

### Prerequisites
- Python 3.12+ and Node.js 20+
- PostgreSQL 16 + Redis 7 (or set `USE_SQLITE=true` for lightweight local execution)

### Local Setup

```bash
# 1. Configure environment variables (never commit real secrets)
cp .env.example .env

# 2. Backend virtual environment & migrations
python -m venv .venv
.venv\Scripts\activate  # Linux/macOS: source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
python manage.py migrate
python manage.py runserver

# 3. Frontend development server
cd ../frontend
npm install
npm run dev
```

Key variables in [`.env.example`](.env.example): `DJANGO_SECRET_KEY`, `DJANGO_SETTINGS_MODULE`, `POSTGRES_*`, `USE_SQLITE`, `REDIS_URL`, `CELERY_BROKER_URL`, `JWT_ACCESS_TOKEN_MINUTES`, `VITE_API_BASE_URL`, `ML_FORECAST_HORIZON_DAYS`.

---

## API Documentation

- Live interactive Swagger UI: `http://localhost:8000/api/v1/docs/`
- ReDoc reference: `http://localhost:8000/api/v1/redoc/`
- OpenAPI 3.0 schema: `http://localhost:8000/api/v1/schema/` (152 documented paths)
- Grouped endpoint manual: [docs/API_MANUAL.md](docs/API_MANUAL.md)
- Role operations guide: [docs/USER_MANUAL.md](docs/USER_MANUAL.md)

---

## Testing & Quality Assurance

Run the full cross-stack CI pipeline locally (Ruff, `manage.py check`, Pytest, Prettier check, ESLint, TypeScript + Vite build, Vitest):

```bash
python scripts/run_ci.py
```

Individual suites:

```bash
# Backend unit, RBAC, workflow & performance tests
cd backend && pytest

# Frontend unit & component tests
cd frontend && npm test

# End-to-end browser workflows (Chromium)
cd frontend && npm run test:e2e
```

---

## Deployment & Operations

- **Development Stack:** `docker compose up --build` (uses [`docker-compose.yml`](docker-compose.yml))
- **Production Stack:** See [`deployment/`](deployment/) (Task 100 production compose, Gunicorn config, and release validation)
- **Backup & Disaster Recovery:** See [docs/BACKUP_RECOVERY.md](docs/BACKUP_RECOVERY.md) (`scripts/backup_db.py` & `scripts/restore_db.py`)

---

## AI Model Methodology

Details of synthetic dataset generation, causal lag/cyclical features, chronological 80/20 evaluation, baseline vs. XGBoost benchmarking, and MAD + `IsolationForest` anomaly detection are documented in [docs/AI_METHODOLOGY.md](docs/AI_METHODOLOGY.md).

## Known Limitations

- **Synthetic ML Series:** Default demand forecasts run on generated synthetic daily SKU series when real historical pharmacy order volume is sparse; metrics should not be interpreted as clinical or real-world hospital demand validation.
- **GitHub Actions Push Scope:** The CI pipeline definition lives at [`deployment/ci/github-actions-ci.yml`](deployment/ci/github-actions-ci.yml) alongside `scripts/run_ci.py` and `scripts/ci.sh` because the repository OAuth token used during setup did not include GitHub's `workflow` scope.

## Contributing & Security

- Contribution guidelines: [CONTRIBUTING.md](CONTRIBUTING.md)
- Vulnerability reporting policy: [SECURITY.md](SECURITY.md)
- License: [LICENSE](LICENSE)
