from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class SubscriptionCreate(BaseModel):
    merchant: str = Field(min_length=1, max_length=160)
    category_id: Optional[int] = None
    amount: float = Field(gt=0)
    billing_cycle: Literal["weekly", "monthly", "quarterly", "yearly"] = "monthly"
    next_billing_date: Optional[date] = None
    last_charged_date: Optional[date] = None
    status: Literal["detected", "active", "paused", "cancelled", "dismissed"] = "active"


class SubscriptionUpdate(BaseModel):
    merchant: Optional[str] = Field(default=None, min_length=1, max_length=160)
    category_id: Optional[int] = None
    amount: Optional[float] = Field(default=None, gt=0)
    billing_cycle: Optional[Literal["weekly", "monthly", "quarterly", "yearly"]] = None
    next_billing_date: Optional[date] = None
    status: Optional[Literal["detected", "active", "paused", "cancelled", "dismissed"]] = None
    is_potentially_forgotten: Optional[bool] = None


class SubscriptionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    merchant: str
    normalized_merchant: str
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    amount: float
    monthly_equivalent: float
    annual_equivalent: float
    billing_cycle: str
    next_billing_date: Optional[date] = None
    last_charged_date: Optional[date] = None
    confidence_score: float
    status: str
    is_potentially_forgotten: bool
    detected_automatically: bool
    created_at: datetime
    updated_at: datetime


class SubscriptionSummaryResponse(BaseModel):
    subscriptions: list[SubscriptionResponse]
    total_monthly_cost: float
    total_annual_cost: float
    active_count: int
    detected_count: int
    forgotten_count: int
    upcoming_30d: list[dict]
    monthly_trend: list[dict]
