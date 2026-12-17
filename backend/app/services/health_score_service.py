from decimal import Decimal
from typing import Optional

import numpy as np
from sqlalchemy.orm import Session

from app.core.money import quantize_money, to_decimal
from app.schemas.analytics import FinancialHealthScoreResponse, HealthScoreComponent
from app.services.analytics_service import compute_dashboard
from app.services.budget_service import list_budgets_with_status
from app.services.goal_service import list_goals


def _component_status(score: float, max_score: float = 25.0) -> str:
    ratio = score / max_score if max_score > 0 else 0.0
    if ratio >= 0.75:
        return "strong"
    if ratio >= 0.45:
        return "moderate"
    return "needs_attention"


def _grade_for_score(total: float) -> str:
    if total >= 80.0:
        return "Excellent"
    if total >= 65.0:
        return "Good"
    if total >= 45.0:
        return "Fair"
    return "Needs Attention"


def compute_financial_health_score(
    db: Session,
    user_id: int,
    month: Optional[str] = None,
) -> FinancialHealthScoreResponse:
    """Compute an explainable 0-100 Financial Health Score across 4 core dimensions."""
    dash = compute_dashboard(db, user_id, month=month, months_range=6)
    has_data = len(dash.monthly_series) > 0

    if not has_data:
        neutral_components = [
            HealthScoreComponent(
                key="savings_rate",
                name="Savings Rate",
                score=0.0,
                max_score=25.0,
                status="needs_attention",
                metric_label="No income/expense data",
                explanation="Add income and expense transactions to evaluate your monthly savings rate.",
            ),
            HealthScoreComponent(
                key="budget_adherence",
                name="Budget Adherence",
                score=0.0,
                max_score=25.0,
                status="needs_attention",
                metric_label="No budgets set",
                explanation="Configure monthly category budgets to measure adherence.",
            ),
            HealthScoreComponent(
                key="expense_stability",
                name="Expense Stability",
                score=0.0,
                max_score=25.0,
                status="needs_attention",
                metric_label="Insufficient history",
                explanation="At least 2 months of expense records are needed to measure spending volatility.",
            ),
            HealthScoreComponent(
                key="goal_progress",
                name="Savings Goal Progress",
                score=0.0,
                max_score=25.0,
                status="needs_attention",
                metric_label="No goals created",
                explanation="Create a savings goal to track milestone progress.",
            ),
        ]
        return FinancialHealthScoreResponse(
            total_score=0.0,
            grade="Needs Attention",
            period_label=dash.period_label,
            has_data=False,
            components=neutral_components,
            recommendations=[
                "Record your monthly income and daily expenses or import a CSV statement.",
                "Set monthly category budgets to track adherence against spending limits.",
                "Create at least one savings goal (such as a 6-month emergency fund).",
            ],
        )

    recommendations: list[str] = []

    # 1. Savings Rate Component (0 - 25) using Decimal precision
    inc = to_decimal(dash.kpis.monthly_income)
    sav = to_decimal(dash.kpis.monthly_savings)
    if inc > Decimal("0.00"):
        rate_dec = (sav / inc) * Decimal("100.00")
    else:
        rate_dec = Decimal("0.00") if sav >= Decimal("0.00") else Decimal("-100.00")
    rate = float(quantize_money(rate_dec))

    if rate >= 30.0:
        sav_score = 25.0
    elif rate >= 20.0:
        sav_score = 20.0 + (rate - 20.0) * 0.5
    elif rate >= 10.0:
        sav_score = 12.0 + (rate - 10.0) * 0.8
    elif rate > 0.0:
        sav_score = rate * 1.2
    else:
        sav_score = 0.0
    sav_score = round(min(25.0, max(0.0, sav_score)), 1)

    if rate < 20.0:
        recommendations.append(
            f"Your {dash.period_label} savings rate is {rate:.1f}%. Aim for >=20% by trimming discretionary spending."
        )

    # 2. Budget Adherence Component (0 - 25)
    target_month = dash.period_label if len(dash.period_label) == 7 else None
    budgets = list_budgets_with_status(db, user_id, month=target_month)
    if not budgets:
        budget_score = 12.5
        budget_metric = "No budgets configured"
        budget_exp = "Neutral baseline assigned because no category budgets are set for this month."
        recommendations.append("Set monthly category budgets to unlock full budget adherence tracking.")
    else:
        per_budget_scores: list[float] = []
        exceeded_names: list[str] = []
        for b in budgets:
            pct = b.utilization_pct
            if pct <= 85.0:
                per_budget_scores.append(25.0)
            elif pct <= 100.0:
                per_budget_scores.append(20.0 + (100.0 - pct) * (5.0 / 15.0))
            elif pct <= 150.0:
                per_budget_scores.append(max(0.0, 20.0 * (1.0 - (pct - 100.0) / 50.0)))
                exceeded_names.append(b.category_name)
            else:
                per_budget_scores.append(0.0)
                exceeded_names.append(b.category_name)

        budget_score = round(sum(per_budget_scores) / len(per_budget_scores), 1)
        within_count = len(budgets) - len(exceeded_names)
        budget_metric = f"{within_count}/{len(budgets)} within limit"
        budget_exp = (
            f"{within_count} of {len(budgets)} budgeted categories stayed within 100% of their limit."
        )
        if exceeded_names:
            recommendations.append(
                f"Reduce spending or rebalance budgets in exceeded categories: {', '.join(exceeded_names[:3])}."
            )

    # 3. Expense Stability Component (0 - 25)
    monthly_expenses = [
        float(to_decimal(p.expenses)) for p in dash.monthly_series if p.expenses > 0
    ]
    if len(monthly_expenses) < 2:
        stability_score = 15.0
        stability_metric = "1 month recorded"
        stability_exp = "Neutral baseline; at least 2 months of expenses are needed to measure variance."
    else:
        arr = np.array(monthly_expenses, dtype=float)
        mean_exp = float(np.mean(arr))
        std_exp = float(np.std(arr))
        cv = (std_exp / mean_exp) if mean_exp > 0 else 0.0
        if cv <= 0.10:
            stability_score = 25.0
        elif cv >= 0.60:
            stability_score = 0.0
        else:
            stability_score = 25.0 * (1.0 - (cv - 0.10) / 0.50)
        stability_score = round(max(0.0, min(25.0, stability_score)), 1)
        stability_metric = f"CV {cv * 100:.1f}% across {len(monthly_expenses)} mo"
        stability_exp = (
            f"Monthly expense variability (coefficient of variation) is {cv * 100:.1f}% around "
            f"₹{mean_exp:,.0f}/month."
        )
        if cv > 0.25:
            recommendations.append(
                "Large month-to-month expense swings detected. Smoothing one-off purchases improves predictability."
            )

    # 4. Savings Goal Progress Component (0 - 25)
    goals = list_goals(db, user_id)
    if not goals:
        goal_score = 12.5
        goal_metric = "No active goals"
        goal_exp = "Neutral baseline assigned; create a savings goal to track milestone progress."
        recommendations.append("Add a concrete savings goal (e.g., emergency fund) to boost goal readiness.")
    else:
        goal_scores: list[float] = []
        at_risk_names: list[str] = []
        for g in goals:
            progress_pts = (min(100.0, g.progress_pct) / 100.0) * 12.5
            if g.feasibility_status in ("completed", "on_track"):
                feas_pts = 12.5
            elif g.feasibility_status == "tight":
                feas_pts = 8.0
            else:
                feas_pts = 3.0
                at_risk_names.append(g.name)
            goal_scores.append(progress_pts + feas_pts)
        goal_score = round(sum(goal_scores) / len(goal_scores), 1)
        avg_prog = sum(g.progress_pct for g in goals) / len(goals)
        goal_metric = f"{avg_prog:.0f}% avg progress ({len(goals)} goals)"
        goal_exp = f"Average completion across {len(goals)} goal(s) is {avg_prog:.1f}%."
        if at_risk_names:
            recommendations.append(
                f"Goals at risk of missing target date: {', '.join(at_risk_names[:2])}. Increase surplus or adjust deadline."
            )

    total_score = round(sav_score + budget_score + stability_score + goal_score, 1)
    if not recommendations:
        recommendations.append(
            "Strong financial discipline! Maintain your >=20% savings rate and continue funding active goals."
        )

    components = [
        HealthScoreComponent(
            key="savings_rate",
            name="Savings Rate",
            score=sav_score,
            max_score=25.0,
            status=_component_status(sav_score),
            metric_label=f"{rate:.1f}% savings rate",
            explanation=f"Saved ₹{float(sav):,.0f} out of ₹{float(inc):,.0f} income in {dash.period_label}.",
        ),
        HealthScoreComponent(
            key="budget_adherence",
            name="Budget Adherence",
            score=budget_score,
            max_score=25.0,
            status=_component_status(budget_score),
            metric_label=budget_metric,
            explanation=budget_exp,
        ),
        HealthScoreComponent(
            key="expense_stability",
            name="Expense Stability",
            score=stability_score,
            max_score=25.0,
            status=_component_status(stability_score),
            metric_label=stability_metric,
            explanation=stability_exp,
        ),
        HealthScoreComponent(
            key="goal_progress",
            name="Savings Goal Progress",
            score=goal_score,
            max_score=25.0,
            status=_component_status(goal_score),
            metric_label=goal_metric,
            explanation=goal_exp,
        ),
    ]

    return FinancialHealthScoreResponse(
        total_score=total_score,
        grade=_grade_for_score(total_score),
        period_label=dash.period_label,
        has_data=True,
        components=components,
        recommendations=recommendations[:4],
    )
