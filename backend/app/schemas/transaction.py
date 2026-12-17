from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class CategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    type: Literal["income", "expense"]
    icon: str = Field(default="tag", max_length=40)
    color: str = Field(default="#6366f1", max_length=16)


class CategoryCreate(CategoryBase):
    pass


class CategoryResponse(CategoryBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    is_default: bool
    user_id: Optional[int] = None


class TransactionBase(BaseModel):
    amount: float = Field(gt=0, description="Positive transaction amount")
    type: Literal["income", "expense"]
    category_id: int
    merchant: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=300)
    transaction_at: datetime
    payment_method: str = Field(default="UPI", min_length=1, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=2000)
    is_recurring: bool = False


class TransactionCreate(TransactionBase):
    source: Literal["manual", "csv", "receipt"] = "manual"
    receipt_id: Optional[int] = None


class TransactionUpdate(BaseModel):
    amount: Optional[float] = Field(default=None, gt=0)
    type: Optional[Literal["income", "expense"]] = None
    category_id: Optional[int] = None
    merchant: Optional[str] = Field(default=None, min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=300)
    transaction_at: Optional[datetime] = None
    payment_method: Optional[str] = Field(default=None, min_length=1, max_length=40)
    notes: Optional[str] = Field(default=None, max_length=2000)
    is_recurring: Optional[bool] = None


class TransactionSplitInput(BaseModel):
    category_id: int
    amount: float = Field(gt=0)
    notes: Optional[str] = Field(default=None, max_length=500)


class TransactionSplitsRequest(BaseModel):
    splits: list[TransactionSplitInput] = Field(min_length=2)


class TransactionSplitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    category_name: Optional[str] = None
    category_color: Optional[str] = None
    amount: float
    notes: Optional[str] = None


class CategorySuggestRequest(BaseModel):
    merchant: str = Field(default="", max_length=160)
    description: Optional[str] = Field(default=None, max_length=300)
    type: Literal["income", "expense"] = "expense"


class CategorySuggestResponse(BaseModel):
    category_id: Optional[int] = None
    category_name: Optional[str] = None
    confidence: float
    source: str  # 'learned_rule' | 'user_history' | 'keyword_heuristic' | 'fallback'
    matched_pattern: Optional[str] = None


class CategoryLearnRequest(BaseModel):
    merchant: str = Field(min_length=1, max_length=160)
    description: Optional[str] = Field(default=None, max_length=300)
    category_id: int
    type: Literal["income", "expense"] = "expense"


class CategoryRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pattern: str
    match_type: str
    category_id: int
    category_name: Optional[str] = None
    type: str
    hit_count: int


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    category_id: int
    category_name: Optional[str] = None
    category_color: Optional[str] = None
    amount: float
    type: str
    merchant: str
    description: Optional[str] = None
    transaction_at: datetime
    payment_method: str
    notes: Optional[str] = None
    is_recurring: bool
    subscription_id: Optional[int] = None
    receipt_id: Optional[int] = None
    source: str
    is_split: bool = False
    splits: list[TransactionSplitResponse] = []
    created_at: datetime
    updated_at: datetime


class TransactionSummary(BaseModel):
    total_income: float
    total_expenses: float
    net_savings: float
    savings_rate: float
    transaction_count: int


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
    summary: TransactionSummary


class CSVImportResult(BaseModel):
    imported_count: int
    skipped_count: int
    errors: list[str]
