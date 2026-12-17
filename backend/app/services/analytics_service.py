from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

import pandas as pd
from sqlalchemy.orm import Session, joinedload

from app.core.money import money_to_float, quantize_money
from app.models.budget import Budget
from app.models.insight import FinancialInsight
from app.models.subscription import Subscription
from app.models.transaction import Transaction, TransactionSplit
from app.schemas.analytics import (
    CategoryBreakdownItem,
    DashboardResponse,
    MonthlySeriesPoint,
    OverviewKPIs,
    PaymentMethodItem,
)


def _transactions_to_df(rows: list[Transaction]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame(
            columns=[
                "id",
                "amount",
                "type",
                "category_id",
                "category_name",
                "category_color",
                "merchant",
                "transaction_at",
                "month",
                "payment_method",
                "is_recurring",
            ]
        )
    records = []
    for r in rows:
        dt = r.transaction_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        records.append(
            {
                "id": r.id,
                "amount": money_to_float(r.amount),
                "type": r.type,
                "category_id": r.category_id,
                "category_name": r.category.name if r.category else "Uncategorized",
                "category_color": r.category.color if r.category else "#6366f1",
                "merchant": r.merchant,
                "transaction_at": dt,
                "month": dt.strftime("%Y-%m"),
                "payment_method": r.payment_method,
                "is_recurring": bool(r.is_recurring),
            }
        )
    df = pd.DataFrame(records)
    df["transaction_at"] = pd.to_datetime(df["transaction_at"], utc=True)
    return df


def _allocate_category_rows(rows: list[Transaction], target_month: Optional[str], year: Optional[int]) -> list[dict]:
    """Allocate expense transactions across split categories when splits exist, using Decimal precision."""
    allocated: list[dict] = []
    for r in rows:
        if r.type != "expense":
            continue
        dt = r.transaction_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        ym = dt.strftime("%Y-%m")
        if year is not None and not target_month:
            if not ym.startswith(f"{year}-"):
                continue
        elif target_month and ym != target_month:
            continue

        if r.splits:
            for sp in r.splits:
                allocated.append(
                    {
                        "tx_id": r.id,
                        "category_id": sp.category_id,
                        "category_name": sp.category.name if sp.category else "Uncategorized",
                        "category_color": sp.category.color if sp.category else "#6366f1",
                        "amount": quantize_money(sp.amount),
                    }
                )
        else:
            allocated.append(
                {
                    "tx_id": r.id,
                    "category_id": r.category_id,
                    "category_name": r.category.name if r.category else "Uncategorized",
                    "category_color": r.category.color if r.category else "#6366f1",
                    "amount": quantize_money(r.amount),
                }
            )
    return allocated


def compute_dashboard(
    db: Session,
    user_id: int,
    month: Optional[str] = None,
    months_range: int = 6,
    year: Optional[int] = None,
) -> DashboardResponse:
    rows = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.category),
            joinedload(Transaction.splits).joinedload(TransactionSplit.category),
        )
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_at.asc())
        .all()
    )
    df = _transactions_to_df(rows)

    now = datetime.now(timezone.utc)
    target_month = month or now.strftime("%Y-%m")
    if year is not None and not month:
        period_label = f"Year {year}"
    else:
        period_label = target_month

    if df.empty:
        return DashboardResponse(
            period_label=period_label,
            kpis=OverviewKPIs(
                total_balance=0.0,
                monthly_income=0.0,
                monthly_expenses=0.0,
                monthly_savings=0.0,
                savings_rate=0.0,
            ),
            monthly_series=[],
            category_breakdown=[],
            payment_methods=[],
            insights=[],
            upcoming_subscriptions=[],
            budget_utilization=[],
            savings_opportunities=[],
        )

    all_income = float(df.loc[df["type"] == "income", "amount"].sum())
    all_expenses = float(df.loc[df["type"] == "expense", "amount"].sum())
    total_balance = round(all_income - all_expenses, 2)

    # Monthly aggregation across all data
    monthly_grouped = (
        df.groupby(["month", "type"])["amount"]
        .sum()
        .unstack(fill_value=0.0)
        .reset_index()
        .sort_values("month")
    )
    if "income" not in monthly_grouped.columns:
        monthly_grouped["income"] = 0.0
    if "expense" not in monthly_grouped.columns:
        monthly_grouped["expense"] = 0.0

    if year is not None:
        series_df = monthly_grouped[monthly_grouped["month"].str.startswith(f"{year}-")].copy()
    else:
        series_df = monthly_grouped.tail(months_range).copy()

    monthly_series: list[MonthlySeriesPoint] = []
    for _, row in series_df.iterrows():
        inc = float(row["income"])
        exp = float(row["expense"])
        sav = inc - exp
        rate = (sav / inc * 100.0) if inc > 0 else 0.0
        monthly_series.append(
            MonthlySeriesPoint(
                month=str(row["month"]),
                income=round(inc, 2),
                expenses=round(exp, 2),
                savings=round(sav, 2),
                savings_rate=round(rate, 2),
            )
        )

    # Active period slice
    if year is not None and not month:
        period_df = df[df["month"].str.startswith(f"{year}-")]
    else:
        period_df = df[df["month"] == target_month]
        if period_df.empty and not monthly_grouped.empty and month is None:
            # Fallback to most recent month with transactions if current month is empty
            target_month = str(monthly_grouped.iloc[-1]["month"])
            period_label = target_month
            period_df = df[df["month"] == target_month]

    monthly_income = float(period_df.loc[period_df["type"] == "income", "amount"].sum())
    monthly_expenses = float(period_df.loc[period_df["type"] == "expense", "amount"].sum())
    monthly_savings = round(monthly_income - monthly_expenses, 2)
    savings_rate = round((monthly_savings / monthly_income * 100.0) if monthly_income > 0 else 0.0, 2)

    # Month-over-Month comparison
    mom_expense_change_pct: Optional[float] = None
    mom_income_change_pct: Optional[float] = None
    sorted_months = list(monthly_grouped["month"])
    if target_month in sorted_months:
        idx = sorted_months.index(target_month)
        if idx > 0:
            prev_row = monthly_grouped.iloc[idx - 1]
            prev_exp = float(prev_row["expense"])
            prev_inc = float(prev_row["income"])
            if prev_exp > 0:
                mom_expense_change_pct = round(((monthly_expenses - prev_exp) / prev_exp) * 100.0, 2)
            if prev_inc > 0:
                mom_income_change_pct = round(((monthly_income - prev_inc) / prev_inc) * 100.0, 2)

    # Category breakdown for expenses in period (split-aware using Decimal)
    exp_period = period_df[period_df["type"] == "expense"]
    active_month_filter = None if (year is not None and not month) else target_month
    allocated = _allocate_category_rows(rows, active_month_filter, year)

    category_breakdown: list[CategoryBreakdownItem] = []
    biggest_category: Optional[str] = None
    biggest_category_amount = 0.0
    biggest_category_pct = 0.0
    cat_spend_decimal_map: dict[int, Decimal] = {}

    if allocated:
        cat_agg: dict[int, dict] = {}
        total_exp_dec = Decimal("0.00")
        for item in allocated:
            cid = item["category_id"]
            amt_d = item["amount"]
            total_exp_dec += amt_d
            cat_spend_decimal_map[cid] = cat_spend_decimal_map.get(cid, Decimal("0.00")) + amt_d
            if cid not in cat_agg:
                cat_agg[cid] = {
                    "category_id": cid,
                    "category_name": item["category_name"],
                    "category_color": item["category_color"],
                    "amount": Decimal("0.00"),
                    "tx_ids": set(),
                }
            cat_agg[cid]["amount"] += amt_d
            cat_agg[cid]["tx_ids"].add(item["tx_id"])

        sorted_cats = sorted(cat_agg.values(), key=lambda x: x["amount"], reverse=True)
        for i, crow in enumerate(sorted_cats):
            amt_float = money_to_float(crow["amount"])
            pct = (
                round(float((crow["amount"] / total_exp_dec) * Decimal("100")), 2)
                if total_exp_dec > Decimal("0")
                else 0.0
            )
            if i == 0:
                biggest_category = crow["category_name"]
                biggest_category_amount = amt_float
                biggest_category_pct = pct
            category_breakdown.append(
                CategoryBreakdownItem(
                    category_id=int(crow["category_id"]),
                    category_name=str(crow["category_name"]),
                    category_color=str(crow["category_color"]),
                    amount=amt_float,
                    percentage=pct,
                    transaction_count=len(crow["tx_ids"]),
                )
            )

    # Payment methods breakdown
    payment_methods: list[PaymentMethodItem] = []
    if not exp_period.empty:
        pm_grp = (
            exp_period.groupby("payment_method")
            .agg(amount=("amount", "sum"), count=("id", "count"))
            .reset_index()
            .sort_values("amount", ascending=False)
        )
        pm_total = float(pm_grp["amount"].sum())
        for prow in pm_grp.itertuples(index=False):
            payment_methods.append(
                PaymentMethodItem(
                    payment_method=str(prow.payment_method),
                    amount=round(float(prow.amount), 2),
                    percentage=round((float(prow.amount) / pm_total * 100.0) if pm_total > 0 else 0.0, 2),
                    count=int(prow.count),
                )
            )

    # Budget utilization for target_month
    budgets = (
        db.query(Budget)
        .options(joinedload(Budget.category))
        .filter(Budget.user_id == user_id, Budget.month == target_month)
        .all()
    )
    budget_utilization = []
    for b in budgets:
        spent_dec = quantize_money(cat_spend_decimal_map.get(b.category_id, Decimal("0.00")))
        limit_dec = quantize_money(b.limit_amount)
        util_pct = (
            round(float((spent_dec / limit_dec) * Decimal("100")), 1)
            if limit_dec > Decimal("0")
            else 0.0
        )
        budget_utilization.append(
            {
                "category_id": b.category_id,
                "category_name": b.category.name if b.category else "Category",
                "category_color": b.category.color if b.category else "#6366f1",
                "limit_amount": money_to_float(limit_dec),
                "spent_amount": money_to_float(spent_dec),
                "utilization_pct": util_pct,
            }
        )

    # Upcoming active subscriptions
    subs = (
        db.query(Subscription)
        .filter(
            Subscription.user_id == user_id,
            Subscription.status.in_(["active", "detected"]),
        )
        .order_by(Subscription.next_billing_date.asc())
        .limit(5)
        .all()
    )
    upcoming_subscriptions = [
        {
            "id": s.id,
            "merchant": s.merchant,
            "amount": float(s.amount),
            "billing_cycle": s.billing_cycle,
            "next_billing_date": s.next_billing_date.isoformat() if s.next_billing_date else None,
            "status": s.status,
        }
        for s in subs
    ]

    # Active anomaly insights
    active_anomalies = (
        db.query(FinancialInsight)
        .filter(
            FinancialInsight.user_id == user_id,
            FinancialInsight.insight_type == "anomaly",
            FinancialInsight.status == "active",
        )
        .order_by(FinancialInsight.created_at.desc())
        .limit(4)
        .all()
    )

    insights = []
    if biggest_category:
        insights.append(
            {
                "type": "top_category",
                "severity": "info",
                "title": f"Highest spend: {biggest_category}",
                "description": f"{biggest_category} accounts for {biggest_category_pct:.1f}% (₹{biggest_category_amount:,.0f}) of expenses in {period_label}.",
            }
        )
    if mom_expense_change_pct is not None:
        direction = "up" if mom_expense_change_pct > 0 else "down"
        insights.append(
            {
                "type": "mom_change",
                "severity": "warning" if mom_expense_change_pct > 15 else "info",
                "title": f"Expenses {direction} {abs(mom_expense_change_pct):.1f}% MoM",
                "description": f"Monthly spending shifted by {mom_expense_change_pct:+.1f}% compared to the prior month.",
            }
        )
    for anom in active_anomalies[:2]:
        insights.append(
            {
                "type": "anomaly",
                "severity": anom.severity,
                "title": anom.title,
                "description": anom.description,
            }
        )

    # Personalized savings opportunities from discretionary categories
    discretionary_names = {"Food & Dining", "Shopping", "Entertainment", "Subscriptions"}
    savings_opportunities = []
    for item in category_breakdown:
        if item.category_name in discretionary_names and item.amount > 1000:
            cut_15 = round(item.amount * 0.15, 2)
            savings_opportunities.append(
                {
                    "category": item.category_name,
                    "current_spend": item.amount,
                    "suggested_reduction_pct": 15,
                    "monthly_savings": cut_15,
                    "annual_savings": round(cut_15 * 12, 2),
                }
            )
    savings_opportunities = savings_opportunities[:3]

    return DashboardResponse(
        period_label=period_label,
        kpis=OverviewKPIs(
            total_balance=total_balance,
            monthly_income=round(monthly_income, 2),
            monthly_expenses=round(monthly_expenses, 2),
            monthly_savings=monthly_savings,
            savings_rate=savings_rate,
            mom_expense_change_pct=mom_expense_change_pct,
            mom_income_change_pct=mom_income_change_pct,
            biggest_category=biggest_category,
            biggest_category_amount=biggest_category_amount,
            biggest_category_pct=biggest_category_pct,
        ),
        monthly_series=monthly_series,
        category_breakdown=category_breakdown,
        payment_methods=payment_methods,
        insights=insights,
        upcoming_subscriptions=upcoming_subscriptions,
        budget_utilization=budget_utilization,
        savings_opportunities=savings_opportunities,
    )
