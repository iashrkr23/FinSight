from datetime import date, timedelta
import math
from sqlalchemy.orm import Session
from fastapi import HTTPException, status

from app.models.goal import SavingsGoal
from app.models.transaction import Transaction
from app.schemas.goal import GoalContribution, GoalCreate, GoalResponse, GoalUpdate


def _avg_monthly_surplus(db: Session, user_id: int) -> float:
    rows = db.query(Transaction).filter(Transaction.user_id == user_id).all()
    if not rows:
        return 0.0
    monthly: dict[str, dict[str, float]] = {}
    for r in rows:
        m = r.transaction_at.strftime("%Y-%m")
        monthly.setdefault(m, {"income": 0.0, "expense": 0.0})
        monthly[m][r.type] += float(r.amount)
    recent_keys = sorted(monthly.keys())[-6:]
    surpluses = [monthly[k]["income"] - monthly[k]["expense"] for k in recent_keys]
    return float(sum(surpluses) / len(surpluses)) if surpluses else 0.0


def _enrich_goal(goal: SavingsGoal, avg_surplus: float) -> GoalResponse:
    target = float(goal.target_amount)
    current = float(goal.current_amount)
    remaining = max(0.0, round(target - current, 2))
    progress_pct = min(100.0, round((current / target * 100.0) if target > 0 else 0.0, 2))

    today = date.today()
    days_left = (goal.target_date - today).days
    months_remaining = max(1, math.ceil(days_left / 30.0)) if days_left > 0 else 0

    if remaining <= 0 or goal.status == "completed":
        feasibility = "completed"
        rec_monthly = 0.0
        est_date = today
        warning = None
    else:
        denom_months = max(1, months_remaining)
        rec_monthly = round(remaining / denom_months, 2)

        if avg_surplus <= 0:
            feasibility = "at_risk"
            est_date = None
            warning = (
                "Your recent average monthly savings surplus is negative or zero. "
                "Trimming discretionary expenses is needed to fund this goal."
            )
        else:
            months_at_current_pace = math.ceil(remaining / avg_surplus)
            est_date = today + timedelta(days=months_at_current_pace * 30)
            if days_left <= 0:
                feasibility = "at_risk"
                warning = "Target date has passed while goal remains incomplete."
            elif rec_monthly <= avg_surplus * 0.65:
                feasibility = "on_track"
                warning = None
            elif rec_monthly <= avg_surplus:
                feasibility = "tight"
                warning = (
                    f"Requires ₹{rec_monthly:,.0f}/month, consuming "
                    f"{(rec_monthly / avg_surplus * 100):.0f}% of your avg ₹{avg_surplus:,.0f} surplus."
                )
            else:
                feasibility = "at_risk"
                warning = (
                    f"Requires ₹{rec_monthly:,.0f}/month, which exceeds your avg monthly surplus "
                    f"of ₹{avg_surplus:,.0f}. Consider extending the deadline or reducing expenses."
                )

    return GoalResponse(
        id=goal.id,
        name=goal.name,
        target_amount=round(target, 2),
        current_amount=round(current, 2),
        remaining_amount=remaining,
        progress_pct=progress_pct,
        target_date=goal.target_date,
        priority=goal.priority,
        status="completed" if remaining <= 0 else goal.status,
        notes=goal.notes,
        months_remaining=months_remaining,
        recommended_monthly_contribution=rec_monthly,
        avg_monthly_surplus=round(avg_surplus, 2),
        estimated_completion_date=est_date,
        feasibility_status=feasibility,
        warning_message=warning,
        created_at=goal.created_at,
        updated_at=goal.updated_at,
    )


def list_goals(db: Session, user_id: int) -> list[GoalResponse]:
    avg_surplus = _avg_monthly_surplus(db, user_id)
    goals = (
        db.query(SavingsGoal)
        .filter(SavingsGoal.user_id == user_id)
        .order_by(SavingsGoal.target_date.asc())
        .all()
    )
    return [_enrich_goal(g, avg_surplus) for g in goals]


def create_goal(db: Session, user_id: int, payload: GoalCreate) -> GoalResponse:
    status_val = "completed" if payload.current_amount >= payload.target_amount else "active"
    goal = SavingsGoal(
        user_id=user_id,
        name=payload.name.strip(),
        target_amount=round(float(payload.target_amount), 2),
        current_amount=round(float(payload.current_amount), 2),
        target_date=payload.target_date,
        priority=payload.priority,
        status=status_val,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return _enrich_goal(goal, _avg_monthly_surplus(db, user_id))


def update_goal(db: Session, user_id: int, goal_id: int, payload: GoalUpdate) -> GoalResponse:
    goal = db.query(SavingsGoal).filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Savings goal not found")

    if payload.name is not None:
        goal.name = payload.name.strip()
    if payload.target_amount is not None:
        goal.target_amount = round(float(payload.target_amount), 2)
    if payload.current_amount is not None:
        goal.current_amount = round(float(payload.current_amount), 2)
    if payload.target_date is not None:
        goal.target_date = payload.target_date
    if payload.priority is not None:
        goal.priority = payload.priority
    if payload.status is not None:
        goal.status = payload.status
    if payload.notes is not None:
        goal.notes = payload.notes.strip()

    if float(goal.current_amount) >= float(goal.target_amount):
        goal.status = "completed"

    db.commit()
    db.refresh(goal)
    return _enrich_goal(goal, _avg_monthly_surplus(db, user_id))


def contribute_to_goal(db: Session, user_id: int, goal_id: int, payload: GoalContribution) -> GoalResponse:
    goal = db.query(SavingsGoal).filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Savings goal not found")

    goal.current_amount = round(float(goal.current_amount) + float(payload.amount), 2)
    if float(goal.current_amount) >= float(goal.target_amount):
        goal.status = "completed"

    db.commit()
    db.refresh(goal)
    return _enrich_goal(goal, _avg_monthly_surplus(db, user_id))


def delete_goal(db: Session, user_id: int, goal_id: int) -> None:
    goal = db.query(SavingsGoal).filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id).first()
    if not goal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Savings goal not found")
    db.delete(goal)
    db.commit()
