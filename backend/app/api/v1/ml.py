from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.ml import (
    AnomalyActionRequest,
    AnomalyItem,
    AnomalyScanResponse,
    ForecastAccuracySummary,
    ForecastResponse,
)
from app.services.anomaly_service import scan_anomalies, update_anomaly_status
from app.services.forecast_service import generate_expense_forecast

router = APIRouter(prefix="/ml", tags=["Machine Learning"])


@router.get("/anomalies", response_model=AnomalyScanResponse)
def get_anomalies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return scan_anomalies(db, current_user.id)


@router.post("/anomalies/{insight_id}/action", response_model=AnomalyItem)
def act_on_anomaly(
    insight_id: int,
    payload: AnomalyActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_anomaly_status(db, current_user.id, insight_id, payload.action)


@router.get("/forecast", response_model=ForecastResponse)
def get_forecast(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return generate_expense_forecast(db, current_user.id)


@router.get("/forecast/accuracy", response_model=ForecastAccuracySummary)
def get_forecast_accuracy(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fc = generate_expense_forecast(db, current_user.id)
    return fc.accuracy_tracker or ForecastAccuracySummary(sufficient_data=False)
