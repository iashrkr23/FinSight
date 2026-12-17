# FinSight — AI-Powered Personal Finance Intelligence Platform

FinSight is a full-stack personal finance intelligence platform built with **React + TypeScript + Tailwind CSS + Recharts**, **FastAPI + SQLAlchemy + PostgreSQL/SQLite**, **Pandas + NumPy + Scikit-learn**, **local Receipt OCR (`rapidocr-onnxruntime`)**, and a **Tool-Grounded AI Financial Copilot**.

Designed with Indian personal finance conventions (`INR / ₹` with `en-IN` formatting, UPI/NetBanking/Card payment methods, GST receipt parsing, and localized categories).

## Key Capabilities

- **Authentication & Isolation**: Bcrypt password hashing, HS256 JWT tokens, protected routes, per-user financial isolation, and configurable currency/theme preferences.
- **Complete Transaction Ledger & Splitting**: Full CRUD, multi-criteria filtering, sorting, pagination, bulk CSV import/export, smart category suggestions with user-correction learning, and exact-Decimal multi-category transaction splitting.
- **Interactive Dashboard, Health Score & Financial Calendar**: KPI cards, 0–100 explainable Financial Health Score (Savings Rate, Budget Adherence, Expense Stability, Goal Progress), monthly Financial Calendar (salary, recurring bills, subscription renewals, goal deadlines), and Recharts visualizations.
- **Monthly Financial PDF Report**: Downloadable multi-section PDF report (ReportLab) summarizing income, expenses, savings, health score, category breakdown, budget performance, anomalies, ML forecasts, and an AI executive summary.
- **Centralized Notification Center**: Aggregates budget threshold alerts (70%/90%/100%), upcoming recurring renewals, active ML anomalies, and savings goal reminders with read/dismiss persistence.
- **ML Anomaly Detection & Forecast Accuracy Tracker**: Isolation Forest + MAD Z-score + duplicate detection alongside 3-model expense forecasting (Weighted Moving Average, Holt Exponential Smoothing, Ridge Regression) with walk-forward MAE, RMSE, MAPE, and 95% CI hit-rate tracking.
- **GitHub Actions CI**: Automated pull-request & push workflow running Ruff linting, Alembic migrations, `pytest`, TypeScript typecheck, Vite build, and `vitest`.
- **AI Financial Copilot**: Executes structured backend Python financial tools rather than letting an LLM invent numbers. Works with `OPENAI_API_KEY` or `GEMINI_API_KEY`, and includes a deterministic local NL-to-Tool fallback engine when no external LLM key is configured.
- **Subscription Intelligence**: Automatically detects recurring merchants, billing cadence (`weekly`, `monthly`, `quarterly`, `yearly`), upcoming 30-day bills, and potentially forgotten subscriptions.
- **Smart Budgets, What-If Simulator & Savings Goals**: 70% / 90% / 100% utilization alerts, historical budget recommendations, What-If spending reduction calculator, and surplus-backed goal feasibility warnings.
- **Intelligent Receipt Scanner (OCR)**: Local ONNX OCR (`rapidocr-onnxruntime` with optional `pytesseract` fallback) extracting merchant, date, line items, and totals for user verification before saving.

## Project Structure

```text
finsight/
├── backend/
│   ├── alembic/             # Database migrations
│   ├── app/
│   │   ├── api/v1/          # FastAPI REST routers
│   │   ├── core/            # Config, JWT/bcrypt security, rate limiting, error handling
│   │   ├── db/              # SQLAlchemy session, Base, demo seed script
│   │   ├── models/          # 10 normalized ORM models
│   │   ├── schemas/         # Pydantic v2 request/response contracts
│   │   └── services/        # Analytics, ML, OCR, Copilot tools, business logic
│   ├── tests/               # Pytest unit, integration, ML, auth & edge-case tests
│   ├── seed_cli.py          # Explicit CLI seed script for 9-month INR demo dataset
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/             # Authenticated fetch client
│   │   ├── components/      # Responsive layout, theme toggle, shared UI primitives
│   │   ├── context/         # AuthContext
│   │   ├── pages/           # All 11 application pages
│   │   ├── test/            # Vitest component & utility tests
│   │   └── utils/           # Indian ₹ currency & date formatters
│   └── package.json
├── data/
│   └── sample_transactions.csv
├── docs/
│   ├── ARCHITECTURE.md
│   ├── DATABASE_SCHEMA.md
│   ├── API.md
│   └── ROADMAP.md
├── .env.example
└── docker-compose.yml
```

## Quick Start (Local Development)

### 1. Backend Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# (Optional) Seed 9-month Indian personal finance demo dataset
python seed_cli.py

# Start FastAPI server
uvicorn app.main:app --reload --port 8000
```

- API Docs: `http://localhost:8000/docs`
- Demo credentials (also available via the 1-click Demo button on the UI): `aarav.sharma@finsight.in` / `Demo@1234`

### 2. Frontend Setup

```powershell
cd frontend
npm install
npm run dev
```

- Frontend URL: `http://localhost:5173` (Vite proxies `/api` to `http://localhost:8000`).

### 3. Running Tests

```powershell
# Backend linting & tests (auth, user isolation, CRUD, splitting, ML, Health Score, PDF, Copilot, OCR, edge cases)
cd backend
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\python.exe -m pytest -v

# Frontend typecheck, build & component tests
cd frontend
npx tsc --noEmit
npm run build
npm test
```

## Docker Deployment (PostgreSQL + Backend + Frontend)

```bash
cp .env.example .env
docker compose up --build
```

- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/docs`

## Local Fallback Notes

- **Database**: Uses SQLite (`sqlite:///./finsight.db`) by default for zero-config local development; switch `DATABASE_URL` in `.env` to `postgresql+psycopg://...` for PostgreSQL.
- **LLM API**: If neither `OPENAI_API_KEY` nor `GEMINI_API_KEY` is provided, the Copilot automatically uses its local deterministic NL-to-Tool dispatcher backed by the exact same Python financial calculation tools.
- **OCR**: Uses `rapidocr-onnxruntime` out-of-the-box without needing a system Tesseract binary installed.
