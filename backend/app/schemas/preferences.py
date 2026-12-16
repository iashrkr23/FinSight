from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


CURRENCY_SYMBOLS = {
    "INR": "₹",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
}


class PreferenceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    currency: str
    currency_symbol: str
    locale: str
    monthly_income_target: Optional[float] = None
    theme: str
    alert_threshold_70: bool
    alert_threshold_90: bool
    alert_threshold_100: bool
    updated_at: datetime


class PreferenceUpdate(BaseModel):
    currency: Optional[Literal["INR", "USD", "EUR", "GBP"]] = None
    locale: Optional[str] = Field(default=None, max_length=16)
    monthly_income_target: Optional[float] = Field(default=None, ge=0)
    theme: Optional[Literal["light", "dark"]] = None
    alert_threshold_70: Optional[bool] = None
    alert_threshold_90: Optional[bool] = None
    alert_threshold_100: Optional[bool] = None
