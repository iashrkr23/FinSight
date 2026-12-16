from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class ReceiptItem(BaseModel):
    name: str
    quantity: Optional[float] = 1.0
    price: Optional[float] = None


class ReceiptScanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    ocr_engine: str
    raw_text: Optional[str] = None
    extracted_merchant: Optional[str] = None
    extracted_date: Optional[str] = None
    extracted_total: Optional[float] = None
    extracted_items: list[ReceiptItem]
    suggested_category_id: Optional[int] = None
    suggested_category: Optional[str] = None
    confidence: float
    status: str
    created_at: datetime


class ReceiptConfirmRequest(BaseModel):
    merchant: str = Field(min_length=1, max_length=160)
    amount: float = Field(gt=0)
    category_id: int
    transaction_at: datetime
    payment_method: str = Field(default="UPI", max_length=40)
    notes: Optional[str] = Field(default=None, max_length=2000)
