from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict


class NotificationItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    notification_type: str  # 'budget_alert' | 'upcoming_recurring' | 'anomaly' | 'goal_reminder'
    severity: str  # 'info' | 'warning' | 'critical'
    title: str
    message: str
    action_url: Optional[str] = None
    is_read: bool
    is_dismissed: bool
    created_at: datetime


class NotificationCenterResponse(BaseModel):
    unread_count: int
    total_count: int
    notifications: list[NotificationItem]
