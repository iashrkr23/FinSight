from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class GoalCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    target_amount: float = Field(gt=0)
    current_amount: float = Field(default=0.0, ge=0)
    target_date: date
    priority: Literal["low", "medium", "high"] = "medium"
    notes: Optional[str] = Field(default=None, max_length=1000)


class GoalUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    target_amount: Optional[float] = Field(default=None, gt=0)
    current_amount: Optional[float] = Field(default=None, ge=0)
    target_date: Optional[date] = None
    priority: Optional[Literal["low", "medium", "high"]] = None
    status: Optional[Literal["active", "completed", "paused"]] = None
    notes: Optional[str] = Field(default=None, max_length=1000)


class GoalContribution(BaseModel):
    amount: float = Field(gt=0)


class GoalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    target_amount: float
    current_amount: float
    remaining_amount: float
    progress_pct: float
    target_date: date
    priority: str
    status: str
    notes: Optional[str] = None
    months_remaining: int
    recommended_monthly_contribution: float
    avg_monthly_surplus: float
    estimated_completion_date: Optional[date] = None
    feasibility_status: str  # 'on_track' | 'tight' | 'at_risk' | 'completed'
    warning_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
