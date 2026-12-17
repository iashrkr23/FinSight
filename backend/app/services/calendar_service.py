import calendar
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy.orm import Session, joinedload

from app.core.money import money_to_float, quantize_money
from app.models.goal import SavingsGoal
from app.models.subscription import Subscription
from app.models.transaction import Transaction
from app.schemas.calendar import CalendarEvent, CalendarSummary, FinancialCalendarResponse

CYCLE_DAYS = {
    "weekly": 7,
    "monthly": 30,
    "quarterly": 90,
    "yearly": 365,
}


def _month_bounds(ym: str) -> tuple[date, date]:
    y, m = map(int, ym.split("-"))
    last_day = calendar.monthrange(y, m)[1]
    return date(y, m, 1), date(y, m, last_day)


def get_financial_calendar(
    db: Session,
    user_id: int,
    month: Optional[str] = None,
) -> FinancialCalendarResponse:
    """Build a monthly Financial Calendar of salary dates, recurring renewals, goal deadlines, and activity."""
    target_month = month or datetime.now(timezone.utc).strftime("%Y-%m")
    start_d, end_d = _month_bounds(target_month)

    events: list[CalendarEvent] = []
    recurring_outflow = Decimal("0.00")
    salary_inflow = Decimal("0.00")
    renewals_count = 0
    deadlines_count = 0

    # 1. Recorded transactions inside target_month (highlight salary, recurring bills, and daily summaries)
    txs = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_at.asc())
        .all()
    )

    has_recorded_salary_in_month = False
    latest_salary_tx: Optional[Transaction] = None
    recorded_sub_dates: set[tuple[Optional[int], date]] = set()

    for t in txs:
        d = t.transaction_at.date()
        if t.type == "income" and (t.is_recurring or (t.category and t.category.slug == "salary")):
            latest_salary_tx = t
        if start_d <= d <= end_d:
            amt_dec = quantize_money(t.amount)
            if t.type == "income" and (t.is_recurring or (t.category and t.category.slug == "salary")):
                has_recorded_salary_in_month = True
                salary_inflow += amt_dec
                events.append(
                    CalendarEvent(
                        id=f"tx-sal-{t.id}",
                        event_date=d,
                        event_type="salary",
                        title=f"Salary: {t.merchant}",
                        amount=money_to_float(amt_dec),
                        direction="income",
                        category=t.category.name if t.category else "Salary",
                        status="recorded",
                    )
                )
            elif t.is_recurring and t.type == "expense":
                recurring_outflow += amt_dec
                recorded_sub_dates.add((t.subscription_id, d))
                events.append(
                    CalendarEvent(
                        id=f"tx-rec-{t.id}",
                        event_date=d,
                        event_type="recurring_payment",
                        title=t.merchant,
                        amount=money_to_float(amt_dec),
                        direction="expense",
                        category=t.category.name if t.category else "Recurring",
                        status="recorded",
                    )
                )
            else:
                events.append(
                    CalendarEvent(
                        id=f"tx-{t.id}",
                        event_date=d,
                        event_type="transaction",
                        title=t.merchant,
                        amount=money_to_float(amt_dec),
                        direction=t.type,
                        category=t.category.name if t.category else None,
                        status="recorded",
                    )
                )

    # Project expected salary date if none recorded yet in target month (for current/future months)
    if not has_recorded_salary_in_month and latest_salary_tx is not None and end_d >= date.today():
        y, m = map(int, target_month.split("-"))
        sal_day = min(latest_salary_tx.transaction_at.day, end_d.day)
        proj_date = date(y, m, sal_day)
        sal_amt = quantize_money(latest_salary_tx.amount)
        salary_inflow += sal_amt
        events.append(
            CalendarEvent(
                id=f"proj-sal-{target_month}",
                event_date=proj_date,
                event_type="salary",
                title=f"Expected Salary: {latest_salary_tx.merchant}",
                amount=money_to_float(sal_amt),
                direction="income",
                category="Salary",
                status="projected",
            )
        )

    # 2. Subscription renewals projected into target_month
    subs = (
        db.query(Subscription)
        .options(joinedload(Subscription.category))
        .filter(Subscription.user_id == user_id, Subscription.status.in_(["active", "detected"]))
        .all()
    )
    for s in subs:
        anchor = s.next_billing_date or s.last_charged_date
        if not anchor:
            continue
        step = CYCLE_DAYS.get(s.billing_cycle, 30)
        cursor = anchor
        while cursor > start_d:
            cursor -= timedelta(days=step)
        while cursor <= end_d:
            if start_d <= cursor <= end_d:
                # Skip if already recorded on approximately that date
                already_recorded = any(
                    sid == s.id and abs((r_d - cursor).days) <= 2 for sid, r_d in recorded_sub_dates
                )
                if not already_recorded:
                    amt_dec = quantize_money(s.amount)
                    recurring_outflow += amt_dec
                    renewals_count += 1
                    events.append(
                        CalendarEvent(
                            id=f"sub-{s.id}-{cursor.isoformat()}",
                            event_date=cursor,
                            event_type="subscription_renewal",
                            title=f"Renewal: {s.merchant}",
                            amount=money_to_float(amt_dec),
                            direction="expense",
                            category=s.category.name if s.category else "Subscriptions",
                            status="upcoming" if cursor >= date.today() else "projected",
                        )
                    )
            cursor += timedelta(days=step)

    # 3. Savings goal deadlines inside target_month
    goals = (
        db.query(SavingsGoal)
        .filter(
            SavingsGoal.user_id == user_id,
            SavingsGoal.target_date >= start_d,
            SavingsGoal.target_date <= end_d,
        )
        .all()
    )
    for g in goals:
        deadlines_count += 1
        remaining = max(Decimal("0.00"), quantize_money(g.target_amount) - quantize_money(g.current_amount))
        events.append(
            CalendarEvent(
                id=f"goal-{g.id}",
                event_date=g.target_date,
                event_type="goal_deadline",
                title=f"Goal Target: {g.name}",
                amount=money_to_float(remaining),
                direction="neutral",
                category="Savings Goal",
                status="deadline",
            )
        )

    events.sort(key=lambda e: (e.event_date, e.event_type))
    return FinancialCalendarResponse(
        month=target_month,
        events=events,
        summary=CalendarSummary(
            month=target_month,
            total_recurring_outflow=money_to_float(recurring_outflow),
            total_salary_inflow=money_to_float(salary_inflow),
            upcoming_renewals_count=renewals_count,
            goal_deadlines_count=deadlines_count,
        ),
    )
