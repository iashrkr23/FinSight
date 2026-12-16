from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.subscription import (
    SubscriptionCreate,
    SubscriptionResponse,
    SubscriptionSummaryResponse,
    SubscriptionUpdate,
)
from app.services.subscription_service import (
    create_subscription,
    delete_subscription,
    get_subscriptions_summary,
    update_subscription,
)

router = APIRouter(prefix="/subscriptions", tags=["Subscriptions"])


@router.get("", response_model=SubscriptionSummaryResponse)
def list_subscriptions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_subscriptions_summary(db, current_user.id, auto_scan=False)


@router.post("/detect", response_model=SubscriptionSummaryResponse)
def detect_subscriptions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_subscriptions_summary(db, current_user.id, auto_scan=True)


@router.post("", response_model=SubscriptionResponse, status_code=status.HTTP_201_CREATED)
def add_subscription(
    payload: SubscriptionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_subscription(db, current_user.id, payload)


@router.patch("/{sub_id}", response_model=SubscriptionResponse)
def edit_subscription(
    sub_id: int,
    payload: SubscriptionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_subscription(db, current_user.id, sub_id, payload)


@router.delete("/{sub_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_subscription(
    sub_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_subscription(db, current_user.id, sub_id)
