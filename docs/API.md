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
- `POST /categories/suggest` — Suggest category from learned rules, merchant history, and Indian merchant heuristics.
- `POST /categories/learn` | `GET /categories/rules` — Save/inspect user-specific merchant-to-category learning rules.
- `GET /transactions` — Search, filter (`category_id`, `type`, `payment_method`, `start_date`, `end_date`, `min_amount`, `max_amount`), sort, paginate, and return filtered summary totals.
- `POST /transactions` | `GET /transactions/{id}` | `PATCH /transactions/{id}` | `DELETE /transactions/{id}`
- `POST /transactions/{id}/splits` | `DELETE /transactions/{id}/splits` — Split a transaction across multiple categories with exact Decimal total enforcement.
- `POST /transactions/import` — Bulk CSV import with row-level error reporting.
- `GET /transactions/export` — Export user transactions as CSV.

## Analytics, Health Score, Calendar, Budgets, Goals & Subscriptions
- `GET /analytics/dashboard` — KPIs (`total_balance`, `monthly_income`, `monthly_expenses`, `monthly_savings`, `savings_rate`), MoM deltas, time-series, split-aware category breakdown, payment methods, budget utilization, insights, and savings opportunities.
- `GET /analytics/health-score` — Explainable 0–100 Financial Health Score across Savings Rate, Budget Adherence, Expense Stability, and Savings Goal Progress with recommendations.
- `GET /analytics/calendar` — Monthly Financial Calendar aggregating salary dates, recurring payments, subscription renewals, and savings goal deadlines.
- `GET /budgets` | `POST /budgets` | `PATCH /budgets/{id}` | `DELETE /budgets/{id}` — Monthly category limits with 70/90/100% alert levels.
- `GET /budgets/recommendations` — Historical median/average-based budget recommendations.
- `POST /budgets/what-if` — What-If spending reduction simulator (monthly & annual savings impact).
- `GET /goals` | `POST /goals` | `PATCH /goals/{id}` | `POST /goals/{id}/contribute` | `DELETE /goals/{id}` — Goal tracking with monthly surplus feasibility analysis.
- `GET /subscriptions` | `POST /subscriptions/detect` | `POST /subscriptions` | `PATCH /subscriptions/{id}` | `DELETE /subscriptions/{id}` — Recurring payment detection, upcoming 30-day schedule, and forgotten subscription flags.

## Machine Learning, Copilot, Reports, Notifications & Receipt OCR
- `GET /ml/anomalies` — Runs Isolation Forest + robust category Z-score (MAD) + sudden monthly increase + duplicate transaction detection.
- `POST /ml/anomalies/{insight_id}/action` — `confirm` or `dismiss` a flagged anomaly.
- `GET /ml/forecast` — Evaluates Moving Average, Holt Exponential Smoothing, and Ridge Regression via walk-forward backtesting; returns next-month prediction, 95% CI, 3-month cashflow, category forecasts, and walk-forward accuracy tracker.
- `GET /ml/forecast/accuracy` — Walk-forward backtest MAE, RMSE, MAPE, 95% CI hit rate, and per-month error records.
- `POST /copilot/query` — Executes structured backend financial tools via OpenAI/Gemini tool-calling or deterministic local NL tool engine.
- `GET /reports/monthly-pdf` — Downloads a monthly PDF financial report with KPIs, Health Score, category breakdown, budget performance, anomalies, ML forecast, and AI summary.
- `GET /notifications` | `POST /notifications/{id}/read` | `POST /notifications/read-all` | `POST /notifications/{id}/dismiss` — Centralized Notification Center for budget alerts, upcoming renewals, anomalies, and goal reminders.
- `GET /receipts` | `POST /receipts/scan` | `POST /receipts/{id}/confirm` | `POST /receipts/{id}/discard` — Validated image upload, RapidOCR/Tesseract text extraction, Indian receipt parsing, category suggestion, and confirmation into a transaction.
