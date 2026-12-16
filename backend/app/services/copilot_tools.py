from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session, joinedload

from app.models.transaction import Transaction
from app.schemas.budget import WhatIfRequest
from app.services.analytics_service import compute_dashboard
from app.services.anomaly_service import scan_anomalies
from app.services.budget_service import list_budgets_with_status, simulate_what_if
from app.services.forecast_service import generate_expense_forecast
from app.services.goal_service import list_goals
from app.services.subscription_service import get_subscriptions_summary


def _active_month(db: Session, user_id: int) -> str:
    now_ym = datetime.now(timezone.utc).strftime("%Y-%m")
    has_curr = (
        db.query(Transaction.id)
        .filter(Transaction.user_id == user_id)
        .all()
    )
    if not has_curr:
        return now_ym
    rows = (
        db.query(Transaction.transaction_at)
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_at.desc())
        .all()
    )
    months = [r[0].strftime("%Y-%m") for r in rows]
    return now_ym if now_ym in months else months[0]


def tool_get_category_spend(
    db: Session, user_id: int, category_query: Optional[str] = None, month: Optional[str] = None
) -> dict[str, Any]:
    target_month = month or _active_month(db, user_id)
    rows = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id, Transaction.type == "expense")
        .all()
    )
    month_rows = [r for r in rows if r.transaction_at.strftime("%Y-%m") == target_month]
    if category_query:
        q = category_query.strip().lower()
        matched = [
            r
            for r in month_rows
            if r.category and (q in r.category.name.lower() or q in r.category.slug.lower())
        ]
        cat_label = matched[0].category.name if matched else category_query
    else:
        matched = month_rows
        cat_label = "All Categories"

    total = round(sum(float(r.amount) for r in matched), 2)
    tx_count = len(matched)
    top_merchants: dict[str, float] = {}
    for r in matched:
        top_merchants[r.merchant] = top_merchants.get(r.merchant, 0.0) + float(r.amount)
    top_list = [
        {"merchant": m, "amount": round(a, 2)}
        for m, a in sorted(top_merchants.items(), key=lambda x: x[1], reverse=True)[:5]
    ]
    return {
        "month": target_month,
        "category": cat_label,
        "total_spent": total,
        "transaction_count": tx_count,
        "top_merchants": top_list,
    }


def tool_compare_periods(db: Session, user_id: int) -> dict[str, Any]:
    rows = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_at.asc())
        .all()
    )
    if not rows:
        return {"has_data": False, "message": "No transactions found."}

    monthly_exp: dict[str, float] = {}
    monthly_inc: dict[str, float] = {}
    cat_by_month: dict[str, dict[str, float]] = {}

    for r in rows:
        m = r.transaction_at.strftime("%Y-%m")
        if r.type == "expense":
            monthly_exp[m] = monthly_exp.get(m, 0.0) + float(r.amount)
            cname = r.category.name if r.category else "Other"
            cat_by_month.setdefault(m, {})
            cat_by_month[m][cname] = cat_by_month[m].get(cname, 0.0) + float(r.amount)
        else:
            monthly_inc[m] = monthly_inc.get(m, 0.0) + float(r.amount)

    months = sorted(set(monthly_exp.keys()) | set(monthly_inc.keys()))
    if len(months) < 2:
        curr = months[-1]
        return {
            "has_data": True,
            "has_previous_month": False,
            "current_month": curr,
            "current_expenses": round(monthly_exp.get(curr, 0.0), 2),
            "current_income": round(monthly_inc.get(curr, 0.0), 2),
        }

    curr_m, prev_m = months[-1], months[-2]
    curr_e = round(monthly_exp.get(curr_m, 0.0), 2)
    prev_e = round(monthly_exp.get(prev_m, 0.0), 2)
    diff = round(curr_e - prev_e, 2)
    pct = round((diff / prev_e * 100.0), 2) if prev_e > 0 else None

    all_cats = set(cat_by_month.get(curr_m, {}).keys()) | set(cat_by_month.get(prev_m, {}).keys())
    deltas = []
    for c in all_cats:
        c_val = cat_by_month.get(curr_m, {}).get(c, 0.0)
        p_val = cat_by_month.get(prev_m, {}).get(c, 0.0)
        deltas.append(
            {
                "category": c,
                "current": round(c_val, 2),
                "previous": round(p_val, 2),
                "change": round(c_val - p_val, 2),
            }
        )
    deltas.sort(key=lambda x: abs(x["change"]), reverse=True)

    return {
        "has_data": True,
        "has_previous_month": True,
        "current_month": curr_m,
        "previous_month": prev_m,
        "current_expenses": curr_e,
        "previous_expenses": prev_e,
        "expense_difference": diff,
        "expense_change_pct": pct,
        "current_income": round(monthly_inc.get(curr_m, 0.0), 2),
        "previous_income": round(monthly_inc.get(prev_m, 0.0), 2),
        "biggest_category_shifts": deltas[:5],
    }


def tool_top_income_consuming_categories(db: Session, user_id: int, month: Optional[str] = None) -> dict[str, Any]:
    target_month = month or _active_month(db, user_id)
    dash = compute_dashboard(db, user_id, month=target_month)
    inc = dash.kpis.monthly_income
    items = []
    for c in dash.category_breakdown:
        pct_of_income = round((c.amount / inc * 100.0), 2) if inc > 0 else None
        items.append(
            {
                "category": c.category_name,
                "amount": c.amount,
                "pct_of_expenses": c.percentage,
                "pct_of_income": pct_of_income,
            }
        )
    return {
        "month": dash.period_label,
        "monthly_income": inc,
        "monthly_expenses": dash.kpis.monthly_expenses,
        "top_categories": items[:5],
    }


def tool_simulate_what_if_savings(
    db: Session, user_id: int, category_name: Optional[str], reduction_percent: float
) -> dict[str, Any]:
    res = simulate_what_if(
        db,
        user_id,
        WhatIfRequest(category_name=category_name, reduction_percent=min(100.0, max(1.0, reduction_percent))),
    )
    return res.model_dump()


def tool_check_affordability(
    db: Session, user_id: int, purchase_amount: float, item_description: str = "Purchase"
) -> dict[str, Any]:
    target_month = _active_month(db, user_id)
    dash = compute_dashboard(db, user_id, month=target_month)
    budgets = list_budgets_with_status(db, user_id, month=target_month)
    goals = list_goals(db, user_id)

    monthly_surplus = dash.kpis.monthly_savings
    total_balance = dash.kpis.total_balance
    goal_commitments = sum(
        g.recommended_monthly_contribution for g in goals if g.status == "active"
    )
    free_monthly_surplus = round(monthly_surplus - goal_commitments, 2)

    over_budget_count = sum(1 for b in budgets if b.utilization_pct >= 100.0)
    total_budget_remaining = round(sum(max(0.0, b.remaining_amount) for b in budgets), 2)

    if total_balance < purchase_amount:
        verdict = "not_recommended"
        reason = f"Your cumulative net balance (₹{total_balance:,.2f}) is lower than ₹{purchase_amount:,.2f}."
    elif purchase_amount <= free_monthly_surplus and over_budget_count == 0:
        verdict = "affordable_comfortably"
        reason = (
            f"Fits comfortably within your remaining post-goal monthly surplus of ₹{free_monthly_surplus:,.2f}."
        )
    elif purchase_amount <= monthly_surplus:
        verdict = "affordable_with_caution"
        reason = (
            f"Fits within monthly savings (₹{monthly_surplus:,.2f}), though it leaves ₹{monthly_surplus - purchase_amount:,.2f} "
            f"against ₹{goal_commitments:,.2f}/mo in active goal targets."
        )
    else:
        verdict = "stretches_budget"
        reason = (
            f"Exceeds your current monthly savings of ₹{monthly_surplus:,.2f} by ₹{purchase_amount - monthly_surplus:,.2f}; "
            "it would draw from existing cash balance or delay savings goals."
        )

    return {
        "item": item_description,
        "purchase_amount": round(purchase_amount, 2),
        "month": dash.period_label,
        "total_balance": total_balance,
        "monthly_income": dash.kpis.monthly_income,
        "monthly_expenses": dash.kpis.monthly_expenses,
        "monthly_savings_surplus": monthly_surplus,
        "active_goal_monthly_need": round(goal_commitments, 2),
        "free_monthly_surplus": free_monthly_surplus,
        "total_budget_remaining": total_budget_remaining,
        "over_budget_categories_count": over_budget_count,
        "verdict": verdict,
        "explanation": reason,
    }


def tool_top_spending_problems(db: Session, user_id: int) -> dict[str, Any]:
    target_month = _active_month(db, user_id)
    dash = compute_dashboard(db, user_id, month=target_month)
    budgets = list_budgets_with_status(db, user_id, month=target_month)
    anomalies = scan_anomalies(db, user_id)
    subs = get_subscriptions_summary(db, user_id, auto_scan=False)

    problems: list[dict[str, Any]] = []

    # 1. Exceeded or near-exceeded budgets
    for b in sorted(budgets, key=lambda x: x.utilization_pct, reverse=True):
        if b.utilization_pct >= 90.0:
            over_by = round(b.spent_amount - b.limit_amount, 2)
            problems.append(
                {
                    "rank_score": b.utilization_pct,
                    "title": f"Budget Alert in {b.category_name} ({b.utilization_pct:.0f}% used)",
                    "detail": (
                        f"Spent ₹{b.spent_amount:,.2f} against ₹{b.limit_amount:,.2f} budget"
                        + (f" (over by ₹{over_by:,.2f})." if over_by > 0 else ".")
                    ),
                    "recommendation": f"Cap discretionary {b.category_name} transactions for the rest of {target_month}.",
                }
            )

    # 2. Active anomalies
    active_anoms = [a for a in anomalies.anomalies if a.status == "active"]
    if active_anoms:
        top_a = active_anoms[0]
        problems.append(
            {
                "rank_score": 95.0,
                "title": f"Unusual Spend / Anomaly: {top_a.merchant} (₹{top_a.amount:,.2f})",
                "detail": top_a.reason,
                "recommendation": "Review this transaction in Analytics -> Anomaly Detection and confirm or dismiss it.",
            }
        )

    # 3. Forgotten / high recurring subscriptions
    forgotten = [s for s in subs.subscriptions if s.is_potentially_forgotten and s.status in ("active", "detected")]
    if forgotten:
        f_total = sum(s.monthly_equivalent for s in forgotten)
        names = ", ".join(s.merchant for s in forgotten[:3])
        problems.append(
            {
                "rank_score": 85.0,
                "title": f"Potentially Forgotten Subscriptions ({len(forgotten)} detected)",
                "detail": f"{names} cost ~₹{f_total:,.2f}/month (₹{f_total * 12:,.2f}/year).",
                "recommendation": "Cancel or pause unused subscriptions to immediately boost monthly savings.",
            }
        )

    # 4. Top discretionary category if fewer than 3 problems found
    discretionary = {"Food & Dining", "Shopping", "Entertainment"}
    for cat in dash.category_breakdown:
        if len(problems) >= 3:
            break
        if cat.category_name in discretionary:
            problems.append(
                {
                    "rank_score": cat.percentage,
                    "title": f"High Discretionary Share in {cat.category_name} ({cat.percentage:.1f}%)",
                    "detail": f"Spent ₹{cat.amount:,.2f} across {cat.transaction_count} transactions in {target_month}.",
                    "recommendation": f"A 15% trim saves ₹{cat.amount * 0.15:,.2f}/month (₹{cat.amount * 0.15 * 12:,.2f}/year).",
                }
            )

    problems.sort(key=lambda x: x["rank_score"], reverse=True)
    return {
        "month": dash.period_label,
        "problems": problems[:3],
    }


def tool_get_forecast_summary(db: Session, user_id: int) -> dict[str, Any]:
    fc = generate_expense_forecast(db, user_id)
    return {
        "sufficient_data": fc.sufficient_data,
        "months_available": fc.months_available,
        "message": fc.message,
        "selected_model": fc.selected_model,
        "next_month": fc.next_month,
        "predicted_next_month_expense": fc.predicted_next_month_expense,
        "confidence_interval_95": fc.confidence_interval_95,
        "expected_monthly_income": fc.expected_monthly_income,
        "expected_monthly_savings": fc.expected_monthly_savings,
    }


TOOL_DECLARATIONS = [
    {
        "name": "get_category_spend",
        "description": "Get exact historical spending for a category (e.g. food, shopping, rent) in a given month.",
        "parameters": {
            "type": "object",
            "properties": {
                "category_query": {"type": "string", "description": "Category name or keyword"},
                "month": {"type": "string", "description": "Optional YYYY-MM month"},
            },
        },
    },
    {
        "name": "compare_periods",
        "description": "Compare current/latest month expenses and income with the previous month, including category shifts.",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "top_income_consuming_categories",
        "description": "Find which expense categories consume the highest share of income and expenses.",
        "parameters": {
            "type": "object",
            "properties": {"month": {"type": "string"}},
        },
    },
    {
        "name": "simulate_what_if_savings",
        "description": "Simulate monthly and annual savings from reducing spending in a category by a percentage.",
        "parameters": {
            "type": "object",
            "properties": {
                "category_name": {"type": "string"},
                "reduction_percent": {"type": "number"},
            },
            "required": ["reduction_percent"],
        },
    },
    {
        "name": "check_affordability",
        "description": "Evaluate whether the user can afford a specific purchase amount based on balance, surplus, budgets, and goals.",
        "parameters": {
            "type": "object",
            "properties": {
                "purchase_amount": {"type": "number"},
                "item_description": {"type": "string"},
            },
            "required": ["purchase_amount"],
        },
    },
    {
        "name": "top_spending_problems",
        "description": "Identify the user's top three spending problems (exceeded budgets, anomalies, forgotten subscriptions, high discretionary spend).",
        "parameters": {"type": "object", "properties": {}},
    },
    {
        "name": "get_forecast_summary",
        "description": "Get next-month predicted expenses, expected savings, and 95% confidence interval.",
        "parameters": {"type": "object", "properties": {}},
    },
]


def execute_tool(db: Session, user_id: int, name: str, args: dict[str, Any]) -> dict[str, Any]:
    if name == "get_category_spend":
        return tool_get_category_spend(
            db, user_id, category_query=args.get("category_query"), month=args.get("month")
        )
    if name == "compare_periods":
        return tool_compare_periods(db, user_id)
    if name == "top_income_consuming_categories":
        return tool_top_income_consuming_categories(db, user_id, month=args.get("month"))
    if name == "simulate_what_if_savings":
        return tool_simulate_what_if_savings(
            db,
            user_id,
            category_name=args.get("category_name"),
            reduction_percent=float(args.get("reduction_percent", 15)),
        )
    if name == "check_affordability":
        return tool_check_affordability(
            db,
            user_id,
            purchase_amount=float(args.get("purchase_amount", 0)),
            item_description=args.get("item_description", "Purchase"),
        )
    if name == "top_spending_problems":
        return tool_top_spending_problems(db, user_id)
    if name == "get_forecast_summary":
        return tool_get_forecast_summary(db, user_id)
    return {"error": f"Unknown tool '{name}'"}
