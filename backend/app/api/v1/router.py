from fastapi import APIRouter

from app.api.v1 import (
    analytics,
    auth,
    budgets,
    categories,
    copilot,
    goals,
    ml,
    notifications,
    preferences,
    receipts,
    reports,
    subscriptions,
    transactions,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(preferences.router)
api_router.include_router(categories.router)
api_router.include_router(transactions.router)
api_router.include_router(analytics.router)
api_router.include_router(budgets.router)
api_router.include_router(goals.router)
api_router.include_router(subscriptions.router)
api_router.include_router(ml.router)
api_router.include_router(copilot.router)
api_router.include_router(receipts.router)
api_router.include_router(reports.router)
api_router.include_router(notifications.router)
