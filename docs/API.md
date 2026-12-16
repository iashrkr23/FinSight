# FinSight – REST API Documentation

Base URL: `/api/v1` (interactive OpenAPI / Swagger UI available at `/docs` and ReDoc at `/redoc`).

All endpoints except `/health`, `/auth/register`, `/auth/login`, and `/auth/demo-login` require `Authorization: Bearer <jwt>`.

## Authentication & Preferences
- `POST /auth/register` — Register a new user and initialize `INR` preferences; returns JWT.
- `POST /auth/login` — Authenticate with email & password; returns JWT.
- `POST /auth/demo-login` — Seeds (idempotently) and signs into the Indian 9-month demo account (`aarav.sharma@finsight.in`).
- `GET /auth/me` | `PATCH /auth/me` — Fetch or update user profile.
- `POST /auth/change-password` — Verify current password and rotate bcrypt hash.
- `GET /preferences` | `PATCH /preferences` — Currency (`INR`, `USD`, `EUR`, `GBP`), theme (`light`, `dark`), income target, 70/90/100% alert toggles.

## Categories & Transactions
- `GET /categories` | `POST /categories` | `DELETE /categories/{id}` — System Indian categories + user custom categories.
- `GET /transactions` — Search, filter (`category_id`, `type`, `payment_method`, `start_date`, `end_date`, `min_amount`, `max_amount`), sort, paginate, and return filtered summary totals.
- `POST /transactions` | `GET /transactions/{id}` | `PATCH /transactions/{id}` | `DELETE /transactions/{id}`
- `POST /transactions/import` — Bulk CSV import with row-level error reporting.
- `GET /transactions/export` — Export user transactions as CSV.

## Analytics, Budgets, Goals & Subscriptions
- `GET /analytics/dashboard` — KPIs (`total_balance`, `monthly_income`, `monthly_expenses`, `monthly_savings`, `savings_rate`), MoM deltas, time-series, category breakdown, payment methods, budget utilization, insights, and savings opportunities.
- `GET /budgets` | `POST /budgets` | `PATCH /budgets/{id}` | `DELETE /budgets/{id}` — Monthly category limits with 70/90/100% alert levels.
- `GET /budgets/recommendations` — Historical median/average-based budget recommendations.
- `POST /budgets/what-if` — What-If spending reduction simulator (monthly & annual savings impact).
- `GET /goals` | `POST /goals` | `PATCH /goals/{id}` | `POST /goals/{id}/contribute` | `DELETE /goals/{id}` — Goal tracking with monthly surplus feasibility analysis.
- `GET /subscriptions` | `POST /subscriptions/detect` | `POST /subscriptions` | `PATCH /subscriptions/{id}` | `DELETE /subscriptions/{id}` — Recurring payment detection, upcoming 30-day schedule, and forgotten subscription flags.

## Machine Learning, Copilot & Receipt OCR
- `GET /ml/anomalies` — Runs Isolation Forest + robust category Z-score (MAD) + sudden monthly increase + duplicate transaction detection.
- `POST /ml/anomalies/{insight_id}/action` — `confirm` or `dismiss` a flagged anomaly.
- `GET /ml/forecast` — Evaluates Moving Average, Holt Exponential Smoothing, and Ridge Regression via walk-forward backtesting; returns next-month prediction, 95% CI, 3-month cashflow, and category forecasts (refuses unreliable forecasts when `< 3` months exist).
- `POST /copilot/query` — Executes structured backend financial tools (`get_category_spend`, `compare_periods`, `top_income_consuming_categories`, `simulate_what_if_savings`, `check_affordability`, `top_spending_problems`, `get_forecast_summary`) via OpenAI/Gemini tool-calling or deterministic local NL tool engine.
- `GET /receipts` | `POST /receipts/scan` | `POST /receipts/{id}/confirm` | `POST /receipts/{id}/discard` — Validated image upload, RapidOCR/Tesseract text extraction, Indian receipt parsing, category suggestion, and confirmation into a transaction.
