from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel


class AnomalyItem(BaseModel):
    insight_id: int
    transaction_id: int
    merchant: str
    category_name: str
    amount: float
    transaction_at: datetime
    payment_method: str
    anomaly_score: float
    severity: str
    reason: str
    historical_baseline: Optional[float] = None
    multiplier: Optional[float] = None
    anomaly_kind: str  # 'isolation_forest' | 'category_spike' | 'sudden_increase' | 'potential_duplicate'
    status: str  # 'active' | 'confirmed' | 'dismissed'


class AnomalyScanResponse(BaseModel):
    scanned_transactions: int
    anomalies_detected: int
    anomalies: list[AnomalyItem]
    note: str


class AnomalyActionRequest(BaseModel):
    action: Literal["confirm", "dismiss"]


class ForecastPoint(BaseModel):
    month: str
    predicted_expense: float
    lower_bound: float
    upper_bound: float
    actual_expense: Optional[float] = None


class CategoryForecastItem(BaseModel):
    category_id: int
    category_name: str
    category_color: str
    historical_avg: float
    predicted_next_month: float
    lower_bound: float
    upper_bound: float
    trend_direction: str


class ModelEvaluationMetric(BaseModel):
    model_name: str
    mae: float
    rmse: float
    selected: bool


class ForecastAccuracyRecord(BaseModel):
    month: str
    predicted_expense: float
    actual_expense: float
    error: float
    abs_error: float
    ape_pct: float
    within_ci: bool


class ForecastAccuracySummary(BaseModel):
    sufficient_data: bool
    selected_model: Optional[str] = None
    evaluated_months_count: int = 0
    overall_mae: float = 0.0
    overall_rmse: float = 0.0
    overall_mape_pct: float = 0.0
    ci_hit_rate_pct: float = 0.0
    records: list[ForecastAccuracyRecord] = []


class ForecastResponse(BaseModel):
    sufficient_data: bool
    months_available: int
    message: str
    selected_model: Optional[str] = None
    model_metrics: list[ModelEvaluationMetric]
    next_month: Optional[str] = None
    predicted_next_month_expense: Optional[float] = None
    confidence_interval_95: Optional[tuple[float, float]] = None
    expected_monthly_income: Optional[float] = None
    expected_monthly_savings: Optional[float] = None
    predicted_cashflow_3m: list[dict]
    historical_vs_predicted: list[ForecastPoint]
    category_forecasts: list[CategoryForecastItem]
    accuracy_tracker: Optional[ForecastAccuracySummary] = None
