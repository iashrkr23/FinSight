from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.notification import NotificationCenterResponse, NotificationItem
from app.services.notification_service import (
    dismiss_notification,
    mark_all_notifications_read,
    mark_notification_read,
    sync_and_list_notifications,
)

router = APIRouter(prefix="/notifications", tags=["Notifications"])


@router.get("", response_model=NotificationCenterResponse)
def get_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return sync_and_list_notifications(db, current_user.id)


@router.post("/{notif_id}/read", response_model=NotificationItem)
def read_notification(
    notif_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return mark_notification_read(db, current_user.id, notif_id)


@router.post("/read-all")
def read_all_notifications(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    count = mark_all_notifications_read(db, current_user.id)
    return {"marked_read": count}


@router.post("/{notif_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def remove_notification(
    notif_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    dismiss_notification(db, current_user.id, notif_id)
