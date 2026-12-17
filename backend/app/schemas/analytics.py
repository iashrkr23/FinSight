from typing import Optional

from pydantic import BaseModel


class OverviewKPIs(BaseModel):
    total_balance: float
    monthly_income: float
    monthly_expenses: float
    monthly_savings: float
    savings_rate: float
    mom_expense_change_pct: Optional[float] = None
    mom_income_change_pct: Optional[float] = None
    biggest_category: Optional[str] = None
    biggest_category_amount: float = 0.0
    biggest_category_pct: float = 0.0


class MonthlySeriesPoint(BaseModel):
    month: str
    income: float
    expenses: float
    savings: float
    savings_rate: float


class CategoryBreakdownItem(BaseModel):
    category_id: int
    category_name: str
    category_color: str
    amount: float
    percentage: float
    transaction_count: int


class PaymentMethodItem(BaseModel):
    payment_method: str
    amount: float
    percentage: float
    count: int


class DashboardResponse(BaseModel):
    period_label: str
    kpis: OverviewKPIs
    monthly_series: list[MonthlySeriesPoint]
    category_breakdown: list[CategoryBreakdownItem]
    payment_methods: list[PaymentMethodItem]
    insights: list[dict]
    upcoming_subscriptions: list[dict]
    budget_utilization: list[dict]
    savings_opportunities: list[dict]


class HealthScoreComponent(BaseModel):
    key: str
    name: str
    score: float
    max_score: float
    status: str  # 'strong' | 'moderate' | 'needs_attention'
    metric_label: str
    explanation: str


class FinancialHealthScoreResponse(BaseModel):
    total_score: float
    max_score: float = 100.0
    grade: str  # 'Excellent' | 'Good' | 'Fair' | 'Needs Attention'
    period_label: str
    has_data: bool
    components: list[HealthScoreComponent]
    recommendations: list[str]
