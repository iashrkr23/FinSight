# FinSight – System Architecture

## 1. High-Level Overview

FinSight is a modular, full-stack Personal Finance Intelligence Platform built with strict separation of concerns across Presentation (React + TypeScript), API & Security (FastAPI), Domain & Analytics Services (Pandas/NumPy), Machine Learning & OCR Engines (Scikit-learn, RapidOCR/Tesseract), AI Copilot (Tool-calling LLM with deterministic local fallback), and Persistence (SQLAlchemy ORM targeting PostgreSQL in production and SQLite in local dev).

```mermaid
flowchart TB
    subgraph Client["Frontend (React 18 + Vite + TypeScript + Tailwind + Recharts)"]
        UI["11 Pages & Responsive Shell (Light/Dark)"]
        State["Auth Context & API Client (Axios/Fetch + JWT)"]
    end

    subgraph API["Backend API Layer (FastAPI + Pydantic v2)"]
        Auth["Auth & Security (JWT, bcrypt/argon2, Rate Limiter, CORS)"]
        Routers["REST Routers (/auth, /transactions, /analytics, /ml, /copilot, /budgets, /goals, /subscriptions, /receipts, /preferences)"]
    end

    subgraph Services["Domain, Analytics & AI/ML Services"]
        Analytics["Analytics Service (Pandas/NumPy aggregations, MoM, Cashflow)"]
        Anomaly["ML Anomaly Engine (Isolation Forest + Z-score + Duplicate Detector)"]
        Forecast["Forecasting Engine (Moving Avg, Holt Exp Smoothing, Ridge/Linear Regression + CI)"]
        SubEngine["Recurring & Subscription Detector (Merchant clustering + Interval cadence)"]
        BudgetGoal["Smart Budget & What-If Simulator + Goal Feasibility Engine"]
        Copilot["AI Financial Copilot (Structured Backend Tool Dispatcher + LLM / Local NL Engine)"]
        OCR["Receipt OCR Service (Image preprocessing + RapidOCR/Tesseract + Indian Receipt Parser)"]
    end

    subgraph Data["Persistence Layer (SQLAlchemy 2.0 + Alembic)"]
        DB[("PostgreSQL 16 (Prod) / SQLite (Dev)")]
        Storage["Validated Local Receipt Storage (user-scoped)"]
    end

    UI --> State --> Auth --> Routers
    Routers --> Analytics
    Routers --> Anomaly
    Routers --> Forecast
    Routers --> SubEngine
    Routers --> BudgetGoal
    Routers --> Copilot
    Routers --> OCR
    Copilot --> Analytics
    Copilot --> BudgetGoal
    Copilot --> Forecast
    Copilot --> Anomaly
    Services --> DB
    OCR --> Storage
```

## 2. Core Architectural Principles

1. **Strict Multi-Tenant User Isolation**: Every domain table carries `user_id` indexed and enforced at the SQLAlchemy query layer via JWT `current_user.id`. Cross-user access returns `404` or `403`.
2. **Zero Numeric Hallucination in AI Copilot**: The LLM never performs math on raw text or invents figures. All financial numbers come from typed Python tool functions (`get_category_spend`, `compare_periods`, `simulate_what_if`, `check_affordability`, `get_top_spending_problems`, `get_forecast_summary`) executed against the user's live DB records.
3. **Explainable ML & Guarded Predictions**:
   - Anomaly detection blends unsupervised **Isolation Forest** with per-category robust Z-score (`median`/`MAD`) and near-duplicate checks, outputting human-readable reasons and relative multipliers (e.g., `3.4x your usual Food spend`).
   - Forecasting evaluates candidate models (**Moving Average**, **Holt's Exponential Smoothing**, **Time-Series Regression**) with historical backtesting (MAE/RMSE) and refuses unreliable predictions when `< 2` months of expense history exist, clearly surfacing confidence intervals (`95% CI`) and data sufficiency warnings.
4. **Indian Financial Conventions First**: Native `INR` (`₹`) formatting using the Indian numbering system (`en-IN`: `₹1,24,500.00`), payment methods (`UPI`, `Credit Card`, `Debit Card`, `NetBanking`, `Cash`, `Wallet`), and localized categories (`Food & Dining`, `Transportation`, `Rent & Housing`, `Education`, `Shopping`, `Healthcare`, `Entertainment`, `Utilities`, `Salary`, `Freelance`, `Investments`).
5. **Graceful Offline/Local Capability**:
   - Database seamlessly switches between PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`) and SQLite (`sqlite:///./finsight.db`).
   - OCR works locally via `rapidocr-onnxruntime` (with optional `pytesseract` if system Tesseract is installed).
   - Copilot uses `OPENAI_API_KEY` or `GEMINI_API_KEY` when configured, and falls back to a deterministic intent-and-slot tool router that executes the exact same backend tools when no API key is present.
