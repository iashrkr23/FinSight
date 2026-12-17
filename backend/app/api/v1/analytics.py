from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.analytics import DashboardResponse, FinancialHealthScoreResponse
from app.schemas.calendar import FinancialCalendarResponse
from app.services.analytics_service import compute_dashboard
from app.services.calendar_service import get_financial_calendar
from app.services.health_score_service import compute_financial_health_score

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/dashboard", response_model=DashboardResponse)
def get_dashboard(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    months_range: int = Query(default=6, ge=3, le=24),
    year: Optional[int] = Query(default=None, ge=2000, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return compute_dashboard(
        db=db,
        user_id=current_user.id,
        month=month,
        months_range=months_range,
        year=year,
    )


@router.get("/health-score", response_model=FinancialHealthScoreResponse)
def get_health_score(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return compute_financial_health_score(db=db, user_id=current_user.id, month=month)


@router.get("/calendar", response_model=FinancialCalendarResponse)
def get_calendar(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_financial_calendar(db=db, user_id=current_user.id, month=month)
