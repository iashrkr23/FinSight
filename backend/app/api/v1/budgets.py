from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.budget import (
    BudgetCreate,
    BudgetRecommendation,
    BudgetStatusItem,
    BudgetUpdate,
    WhatIfRequest,
    WhatIfResponse,
)
from app.services.budget_service import (
    delete_budget,
    list_budgets_with_status,
    recommend_budgets,
    simulate_what_if,
    update_budget,
    upsert_budget,
)

router = APIRouter(prefix="/budgets", tags=["Budgets"])


@router.get("", response_model=list[BudgetStatusItem])
def get_budgets(
    month: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_budgets_with_status(db, current_user.id, month)


@router.post("", response_model=BudgetStatusItem, status_code=status.HTTP_201_CREATED)
def create_or_update_budget(
    payload: BudgetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return upsert_budget(db, current_user.id, payload)


@router.patch("/{budget_id}", response_model=BudgetStatusItem)
def edit_budget(
    budget_id: int,
    payload: BudgetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_budget(db, current_user.id, budget_id, payload)


@router.delete("/{budget_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_budget(
    budget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_budget(db, current_user.id, budget_id)


@router.get("/recommendations", response_model=list[BudgetRecommendation])
def get_budget_recommendations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return recommend_budgets(db, current_user.id)


@router.post("/what-if", response_model=WhatIfResponse)
def run_what_if(
    payload: WhatIfRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return simulate_what_if(db, current_user.id, payload)
