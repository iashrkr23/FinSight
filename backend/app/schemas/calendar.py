from datetime import date
from typing import Optional

from pydantic import BaseModel


class CalendarEvent(BaseModel):
    id: str
    event_date: date
    event_type: str  # 'recurring_payment' | 'salary' | 'subscription_renewal' | 'goal_deadline' | 'transaction'
    title: str
    amount: Optional[float] = None
    direction: Optional[str] = None  # 'income' | 'expense' | 'neutral'
    category: Optional[str] = None
    status: str  # 'recorded' | 'upcoming' | 'projected' | 'deadline'


class CalendarSummary(BaseModel):
    month: str
    total_recurring_outflow: float
    total_salary_inflow: float
    upcoming_renewals_count: int
    goal_deadlines_count: int


class FinancialCalendarResponse(BaseModel):
    month: str
    events: list[CalendarEvent]
    summary: CalendarSummary
