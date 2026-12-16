from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class BudgetCreate(BaseModel):
    category_id: int
    month: str = Field(pattern=r"^\d{4}-\d{2}$")
    limit_amount: float = Field(gt=0)
    is_recommended: bool = False


class BudgetUpdate(BaseModel):
    limit_amount: float = Field(gt=0)


class BudgetStatusItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    category_name: str
    category_color: str
    month: str
    limit_amount: float
    spent_amount: float
    remaining_amount: float
    utilization_pct: float
    alert_level: str  # 'normal' | 'warning_70' | 'high_90' | 'exceeded_100'
    is_recommended: bool
    updated_at: datetime


class BudgetRecommendation(BaseModel):
    category_id: int
    category_name: str
    avg_monthly_spend: float
    recommended_limit: float
    rationale: str


class WhatIfRequest(BaseModel):
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    reduction_percent: float = Field(gt=0, le=100)
    months_lookback: int = Field(default=3, ge=1, le=12)


class WhatIfResponse(BaseModel):
    category_name: str
    current_monthly_spending: float
    reduction_percent: float
    revised_monthly_spending: float
    expected_monthly_savings: float
    estimated_annual_savings: float
    projected_savings_rate_delta: Optional[float] = None
    explanation: str
