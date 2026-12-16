# FinSight – Implementation Roadmap

1. **Phase 1: Architecture & Foundation**
   - Define system architecture, normalized 10-table database schema, `.env.example`, and modular backend/frontend skeletons.
2. **Phase 2: Core Backend, Security & Auth**
   - FastAPI app factory, Pydantic settings, SQLAlchemy 2.0 session & Alembic setup, bcrypt/JWT authentication, rate limiting, CORS, global error handling, and user preferences.
3. **Phase 3: Transactions & Seeding**
   - Full transaction CRUD, multi-criteria filtering, pagination & sorting, CSV bulk import with validation & duplicate awareness, CSV export, Indian categories, and realistic 9-month INR seed dataset (`seed.py`).
4. **Phase 4: Analytics, Budgets, Goals & Subscriptions**
   - Pandas/NumPy KPI & trend computation, smart budget utilization with 70%/90%/100% alert thresholds + What-If simulator, savings goals feasibility engine, and recurring payment / subscription detector.
5. **Phase 5: ML Anomaly Detection, Forecasting & Receipt OCR**
   - Isolation Forest + category robust Z-score + duplicate detector with confirm/dismiss feedback loop.
   - Multi-model expense forecaster (Moving Average, Holt Exponential Smoothing, Linear/Ridge Regression) with MAE/RMSE model selection, 95% confidence intervals, and actual-vs-predicted tracking.
   - Receipt upload security validation + RapidOCR/Tesseract extraction & Indian receipt parser.
6. **Phase 6: AI Financial Copilot**
   - Structured backend tool suite (category spend, MoM comparison, top spending categories, what-if savings, affordability check, top 3 spending problems, forecast/anomaly summary) + LLM API integration & deterministic local NL tool dispatcher.
7. **Phase 7: Frontend UI/UX (11 Pages)**
   - React + Vite + TypeScript + Tailwind CSS (Light/Dark theme), Recharts visualizations, Lucide icons, Landing, Auth, Dashboard, Transactions, Analytics, Copilot, Budgets, Subscriptions, Goals, Receipt Scanner, and Settings.
8. **Phase 8: Testing, Verification & Containerization**
   - Pytest unit/integration/ML/auth/edge-case test suite, Vitest frontend component tests, Dockerfiles & `docker-compose.yml` (PostgreSQL + Backend + Frontend), README & API docs.
