from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.goal import GoalContribution, GoalCreate, GoalResponse, GoalUpdate
from app.services.goal_service import (
    contribute_to_goal,
    create_goal,
    delete_goal,
    list_goals,
    update_goal,
)

router = APIRouter(prefix="/goals", tags=["Savings Goals"])


@router.get("", response_model=list[GoalResponse])
def get_goals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_goals(db, current_user.id)


@router.post("", response_model=GoalResponse, status_code=status.HTTP_201_CREATED)
def add_goal(
    payload: GoalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_goal(db, current_user.id, payload)


@router.patch("/{goal_id}", response_model=GoalResponse)
def edit_goal(
    goal_id: int,
    payload: GoalUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_goal(db, current_user.id, goal_id, payload)


@router.post("/{goal_id}/contribute", response_model=GoalResponse)
def add_goal_contribution(
    goal_id: int,
    payload: GoalContribution,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return contribute_to_goal(db, current_user.id, goal_id, payload)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_goal(
    goal_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_goal(db, current_user.id, goal_id)
