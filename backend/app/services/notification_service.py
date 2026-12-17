from datetime import date, datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.notification import Notification
from app.models.user import UserPreference
from app.schemas.notification import NotificationCenterResponse, NotificationItem
from app.services.anomaly_service import scan_anomalies
from app.services.budget_service import list_budgets_with_status
from app.services.goal_service import list_goals
from app.services.subscription_service import get_subscriptions_summary


def _upsert_notification(
    db: Session,
    user_id: int,
    dedup_key: str,
    notification_type: str,
    severity: str,
    title: str,
    message: str,
    action_url: str,
) -> None:
    existing = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.dedup_key == dedup_key)
        .first()
    )
    if existing:
        existing.severity = severity
        existing.title = title[:200]
        existing.message = message
        existing.action_url = action_url
    else:
        db.add(
            Notification(
                user_id=user_id,
                notification_type=notification_type,
                severity=severity,
                title=title[:200],
                message=message,
                action_url=action_url,
                dedup_key=dedup_key[:120],
            )
        )


def sync_and_list_notifications(db: Session, user_id: int) -> NotificationCenterResponse:
    """Synchronize live alerts from budgets, subscriptions, anomalies, and goals, then return center feed."""
    prefs = db.query(UserPreference).filter(UserPreference.user_id == user_id).first()
    allow_70 = prefs.alert_threshold_70 if prefs else True
    allow_90 = prefs.alert_threshold_90 if prefs else True
    allow_100 = prefs.alert_threshold_100 if prefs else True

    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    # 1. Budget alerts
    for b in list_budgets_with_status(db, user_id, month=current_month):
        if b.alert_level == "exceeded_100" and allow_100:
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"budget:{b.month}:{b.category_id}:100",
                notification_type="budget_alert",
                severity="critical",
                title=f"Budget Exceeded: {b.category_name}",
                message=f"Spent ₹{b.spent_amount:,.0f} of ₹{b.limit_amount:,.0f} ({b.utilization_pct:.0f}%) in {b.month}.",
                action_url="/budgets",
            )
        elif b.alert_level == "high_90" and allow_90:
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"budget:{b.month}:{b.category_id}:90",
                notification_type="budget_alert",
                severity="warning",
                title=f"90%+ Budget Used: {b.category_name}",
                message=f"Reached {b.utilization_pct:.0f}% (₹{b.spent_amount:,.0f} / ₹{b.limit_amount:,.0f}).",
                action_url="/budgets",
            )
        elif b.alert_level == "warning_70" and allow_70:
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"budget:{b.month}:{b.category_id}:70",
                notification_type="budget_alert",
                severity="info",
                title=f"70%+ Budget Notice: {b.category_name}",
                message=f"Used {b.utilization_pct:.0f}% of your {b.category_name} budget.",
                action_url="/budgets",
            )

    # 2. Upcoming recurring payments & forgotten subscriptions
    subs_summary = get_subscriptions_summary(db, user_id, auto_scan=False)
    today = date.today()
    for up in subs_summary.upcoming_30d:
        due = date.fromisoformat(up["due_date"])
        days_until = (due - today).days
        if 0 <= days_until <= 14:
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"sub_due:{up['subscription_id']}:{up['due_date']}",
                notification_type="upcoming_recurring",
                severity="info",
                title=f"Upcoming Renewal: {up['merchant']}",
                message=f"₹{up['amount']:,.0f} ({up['billing_cycle']}) due in {days_until} day(s) on {up['due_date']}.",
                action_url="/subscriptions",
            )

    for s in subs_summary.subscriptions:
        if s.is_potentially_forgotten and s.status in ("active", "detected"):
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"sub_forgotten:{s.id}",
                notification_type="upcoming_recurring",
                severity="warning",
                title=f"Review Forgotten Subscription: {s.merchant}",
                message=f"{s.merchant} (₹{s.amount:,.0f}/{s.billing_cycle}) looks inactive or unconfirmed.",
                action_url="/subscriptions",
            )

    # 3. Active anomalies
    anom_res = scan_anomalies(db, user_id)
    for a in anom_res.anomalies:
        if a.status == "active":
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"anomaly:{a.insight_id}",
                notification_type="anomaly",
                severity=a.severity,
                title=f"Unusual Activity: {a.merchant} (₹{a.amount:,.0f})",
                message=a.reason,
                action_url="/analytics",
            )

    # 4. Savings goal reminders
    for g in list_goals(db, user_id):
        if g.status == "completed":
            continue
        days_left = (g.target_date - today).days
        if g.feasibility_status == "at_risk":
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"goal_risk:{g.id}:{current_month}",
                notification_type="goal_reminder",
                severity="warning",
                title=f"Goal At Risk: {g.name}",
                message=g.warning_message or f"Needs ₹{g.recommended_monthly_contribution:,.0f}/month to hit target.",
                action_url="/goals",
            )
        elif 0 <= days_left <= 30:
            _upsert_notification(
                db,
                user_id,
                dedup_key=f"goal_due:{g.id}:{g.target_date.isoformat()}",
                notification_type="goal_reminder",
                severity="info",
                title=f"Goal Deadline Approaching: {g.name}",
                message=f"Target date {g.target_date.isoformat()} is in {days_left} day(s) ({g.progress_pct:.0f}% funded).",
                action_url="/goals",
            )

    db.commit()

    rows = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_dismissed.is_(False))
        .order_by(Notification.is_read.asc(), Notification.created_at.desc())
        .limit(50)
        .all()
    )
    items = [NotificationItem.model_validate(r) for r in rows]
    unread_count = sum(1 for i in items if not i.is_read)
    return NotificationCenterResponse(
        unread_count=unread_count,
        total_count=len(items),
        notifications=items,
    )


def mark_notification_read(db: Session, user_id: int, notif_id: int) -> NotificationItem:
    row = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == user_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    row.is_read = True
    db.commit()
    db.refresh(row)
    return NotificationItem.model_validate(row)


def mark_all_notifications_read(db: Session, user_id: int) -> int:
    updated = (
        db.query(Notification)
        .filter(Notification.user_id == user_id, Notification.is_read.is_(False))
        .update({"is_read": True})
    )
    db.commit()
    return int(updated)


def dismiss_notification(db: Session, user_id: int, notif_id: int) -> None:
    row = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == user_id).first()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found")
    row.is_dismissed = True
    row.is_read = True
    db.commit()
