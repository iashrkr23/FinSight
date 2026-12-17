from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

import numpy as np
from fastapi import HTTPException, status
from sqlalchemy import extract
from sqlalchemy.orm import Session, joinedload

from app.core.money import money_to_float, quantize_money
from app.models.budget import Budget
from app.models.category import Category
from app.models.transaction import Transaction
from app.schemas.budget import (
    BudgetCreate,
    BudgetRecommendation,
    BudgetStatusItem,
    BudgetUpdate,
    WhatIfRequest,
    WhatIfResponse,
)
from app.services.transaction_service import get_accessible_category


def _alert_level(pct: float) -> str:
    if pct >= 100.0:
        return "exceeded_100"
    if pct >= 90.0:
        return "high_90"
    if pct >= 70.0:
        return "warning_70"
    return "normal"


def _month_spend_by_category(db: Session, user_id: int, month: str) -> dict[int, Decimal]:
    year, mon = map(int, month.split("-"))
    rows = (
        db.query(Transaction)
        .options(joinedload(Transaction.splits))
        .filter(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            extract("year", Transaction.transaction_at) == year,
            extract("month", Transaction.transaction_at) == mon,
        )
        .all()
    )
    totals: dict[int, Decimal] = {}
    for r in rows:
        if r.splits:
            for sp in r.splits:
                totals[sp.category_id] = totals.get(sp.category_id, Decimal("0.00")) + quantize_money(sp.amount)
        else:
            totals[r.category_id] = totals.get(r.category_id, Decimal("0.00")) + quantize_money(r.amount)
    return totals


def list_budgets_with_status(db: Session, user_id: int, month: Optional[str] = None) -> list[BudgetStatusItem]:
    target_month = month or datetime.now(timezone.utc).strftime("%Y-%m")
    budgets = (
        db.query(Budget)
        .options(joinedload(Budget.category))
        .filter(Budget.user_id == user_id, Budget.month == target_month)
        .order_by(Budget.limit_amount.desc())
        .all()
    )
    spend_map = _month_spend_by_category(db, user_id, target_month)
    items: list[BudgetStatusItem] = []
    for b in budgets:
        spent_dec = quantize_money(spend_map.get(b.category_id, Decimal("0.00")))
        limit_dec = quantize_money(b.limit_amount)
        remaining_dec = limit_dec - spent_dec
        util_pct = (
            round(float((spent_dec / limit_dec) * Decimal("100")), 2)
            if limit_dec > Decimal("0")
            else 0.0
        )
        items.append(
            BudgetStatusItem(
                id=b.id,
                category_id=b.category_id,
                category_name=b.category.name if b.category else "Category",
                category_color=b.category.color if b.category else "#6366f1",
                month=b.month,
                limit_amount=money_to_float(limit_dec),
                spent_amount=money_to_float(spent_dec),
                remaining_amount=money_to_float(remaining_dec),
                utilization_pct=util_pct,
                alert_level=_alert_level(util_pct),
                is_recommended=b.is_recommended,
                updated_at=b.updated_at,
            )
        )
    return items


def upsert_budget(db: Session, user_id: int, payload: BudgetCreate) -> BudgetStatusItem:
    cat = get_accessible_category(db, user_id, payload.category_id)
    if cat.type != "expense":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Budgets can only be configured for expense categories.",
        )

    existing = (
        db.query(Budget)
        .filter(
            Budget.user_id == user_id,
            Budget.category_id == payload.category_id,
            Budget.month == payload.month,
        )
        .first()
    )
    if existing:
        existing.limit_amount = round(float(payload.limit_amount), 2)
        existing.is_recommended = payload.is_recommended
        budget = existing
    else:
        budget = Budget(
            user_id=user_id,
            category_id=payload.category_id,
            month=payload.month,
            limit_amount=round(float(payload.limit_amount), 2),
            is_recommended=payload.is_recommended,
        )
        db.add(budget)

    db.commit()
    db.refresh(budget)
    items = list_budgets_with_status(db, user_id, budget.month)
    return next(i for i in items if i.id == budget.id)


def update_budget(db: Session, user_id: int, budget_id: int, payload: BudgetUpdate) -> BudgetStatusItem:
    budget = db.query(Budget).filter(Budget.id == budget_id, Budget.user_id == user_id).first()
    if not budget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")
    budget.limit_amount = round(float(payload.limit_amount), 2)
    budget.is_recommended = False
    db.commit()
    items = list_budgets_with_status(db, user_id, budget.month)
    return next(i for i in items if i.id == budget.id)


def delete_budget(db: Session, user_id: int, budget_id: int) -> None:
    budget = db.query(Budget).filter(Budget.id == budget_id, Budget.user_id == user_id).first()
    if not budget:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Budget not found")
    db.delete(budget)
    db.commit()


def recommend_budgets(db: Session, user_id: int) -> list[BudgetRecommendation]:
    rows = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id, Transaction.type == "expense")
        .all()
    )
    if not rows:
        return []

    by_cat_month: dict[int, dict[str, float]] = {}
    cat_names: dict[int, str] = {}
    for r in rows:
        m = r.transaction_at.strftime("%Y-%m")
        by_cat_month.setdefault(r.category_id, {})
        by_cat_month[r.category_id][m] = by_cat_month[r.category_id].get(m, 0.0) + float(r.amount)
        cat_names[r.category_id] = r.category.name if r.category else "Category"

    recs: list[BudgetRecommendation] = []
    discretionary = {"Food & Dining", "Shopping", "Entertainment", "Subscriptions"}
    for cat_id, month_map in by_cat_month.items():
        vals = list(month_map.values())
        avg_spend = float(np.mean(vals))
        med_spend = float(np.median(vals))
        name = cat_names[cat_id]
        if name in discretionary:
            target = round(max(500.0, med_spend * 0.90), -1)
            rationale = f"Based on ₹{med_spend:,.0f} median monthly spend; 10% optimization target."
        else:
            target = round(max(500.0, avg_spend * 1.05), -1)
            rationale = f"Based on ₹{avg_spend:,.0f} average spend with a 5% buffer for essentials."

        recs.append(
            BudgetRecommendation(
                category_id=cat_id,
                category_name=name,
                avg_monthly_spend=round(avg_spend, 2),
                recommended_limit=float(target),
                rationale=rationale,
            )
        )

    recs.sort(key=lambda x: x.avg_monthly_spend, reverse=True)
    return recs


def simulate_what_if(db: Session, user_id: int, payload: WhatIfRequest) -> WhatIfResponse:
    rows = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id)
        .all()
    )
    if not rows:
        return WhatIfResponse(
            category_name=payload.category_name or "All Expenses",
            current_monthly_spending=0.0,
            reduction_percent=payload.reduction_percent,
            revised_monthly_spending=0.0,
            expected_monthly_savings=0.0,
            estimated_annual_savings=0.0,
            projected_savings_rate_delta=0.0,
            explanation="No transaction history available yet to simulate spending reductions.",
        )

    # Determine category filter
    target_cat: Optional[Category] = None
    if payload.category_id is not None:
        target_cat = get_accessible_category(db, user_id, payload.category_id)
    elif payload.category_name:
        q = payload.category_name.strip().lower()
        for r in rows:
            if r.category and (q in r.category.name.lower() or q == r.category.slug.lower()):
                target_cat = r.category
                break

    months_present = sorted({r.transaction_at.strftime("%Y-%m") for r in rows})
    recent_months = set(months_present[-payload.months_lookback :])
    num_months = max(1, len(recent_months))

    recent_rows = [r for r in rows if r.transaction_at.strftime("%Y-%m") in recent_months]
    total_recent_income = sum(float(r.amount) for r in recent_rows if r.type == "income")
    avg_monthly_income = total_recent_income / num_months

    if target_cat:
        cat_rows = [r for r in recent_rows if r.type == "expense" and r.category_id == target_cat.id]
        cat_name = target_cat.name
    else:
        cat_rows = [r for r in recent_rows if r.type == "expense"]
        cat_name = payload.category_name or "Total Expenses"

    current_monthly = sum(float(r.amount) for r in cat_rows) / num_months
    monthly_savings = current_monthly * (payload.reduction_percent / 100.0)
    revised_monthly = current_monthly - monthly_savings
    annual_savings = monthly_savings * 12.0

    rate_delta = None
    if avg_monthly_income > 0:
        rate_delta = round((monthly_savings / avg_monthly_income) * 100.0, 2)

    return WhatIfResponse(
        category_name=cat_name,
        current_monthly_spending=round(current_monthly, 2),
        reduction_percent=payload.reduction_percent,
        revised_monthly_spending=round(revised_monthly, 2),
        expected_monthly_savings=round(monthly_savings, 2),
        estimated_annual_savings=round(annual_savings, 2),
        projected_savings_rate_delta=rate_delta,
        explanation=(
            f"Based on your last {num_months} month(s) of {cat_name} spending "
            f"(avg ₹{current_monthly:,.2f}/month), a {payload.reduction_percent:.0f}% reduction "
            f"lowers spend to ₹{revised_monthly:,.2f}/month, freeing ₹{monthly_savings:,.2f}/month "
            f"(₹{annual_savings:,.2f}/year)."
        ),
    )
