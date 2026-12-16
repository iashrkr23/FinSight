import re
from datetime import date, timedelta
from typing import Optional

import numpy as np
from fastapi import HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.models.subscription import RecurringPayment, Subscription
from app.models.transaction import Transaction
from app.schemas.subscription import (
    SubscriptionCreate,
    SubscriptionResponse,
    SubscriptionSummaryResponse,
    SubscriptionUpdate,
)

CYCLE_TO_MONTHLY = {
    "weekly": 52.0 / 12.0,
    "monthly": 1.0,
    "quarterly": 1.0 / 3.0,
    "yearly": 1.0 / 12.0,
}

CYCLE_DAYS = {
    "weekly": 7,
    "monthly": 30,
    "quarterly": 90,
    "yearly": 365,
}


def normalize_merchant(merchant: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z\s]", " ", merchant.lower())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or merchant.lower().strip()


def _classify_cycle(median_gap_days: float) -> Optional[str]:
    if 5 <= median_gap_days <= 9:
        return "weekly"
    if 24 <= median_gap_days <= 36:
        return "monthly"
    if 80 <= median_gap_days <= 100:
        return "quarterly"
    if 350 <= median_gap_days <= 380:
        return "yearly"
    return None


def _to_sub_response(sub: Subscription) -> SubscriptionResponse:
    amt = float(sub.amount)
    mult = CYCLE_TO_MONTHLY.get(sub.billing_cycle, 1.0)
    monthly_eq = round(amt * mult, 2)
    annual_eq = round(monthly_eq * 12.0, 2)
    return SubscriptionResponse(
        id=sub.id,
        merchant=sub.merchant,
        normalized_merchant=sub.normalized_merchant,
        category_id=sub.category_id,
        category_name=sub.category.name if sub.category else None,
        amount=round(amt, 2),
        monthly_equivalent=monthly_eq,
        annual_equivalent=annual_eq,
        billing_cycle=sub.billing_cycle,
        next_billing_date=sub.next_billing_date,
        last_charged_date=sub.last_charged_date,
        confidence_score=round(float(sub.confidence_score), 3),
        status=sub.status,
        is_potentially_forgotten=sub.is_potentially_forgotten,
        detected_automatically=sub.detected_automatically,
        created_at=sub.created_at,
        updated_at=sub.updated_at,
    )


def detect_recurring_subscriptions(db: Session, user_id: int) -> list[Subscription]:
    """Scan expense transactions and detect recurring subscriptions automatically."""
    txs = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id, Transaction.type == "expense")
        .order_by(Transaction.transaction_at.asc())
        .all()
    )
    if not txs:
        return []

    existing_subs = {
        s.normalized_merchant: s
        for s in db.query(Subscription).filter(Subscription.user_id == user_id).all()
    }

    groups: dict[str, list[Transaction]] = {}
    for tx in txs:
        key = normalize_merchant(tx.merchant)
        groups.setdefault(key, []).append(tx)

    today = date.today()
    detected_or_updated: list[Subscription] = []

    for norm_name, group in groups.items():
        if len(group) < 2:
            continue

        amounts = np.array([float(t.amount) for t in group], dtype=float)
        mean_amt = float(np.mean(amounts))
        std_amt = float(np.std(amounts))
        cv = (std_amt / mean_amt) if mean_amt > 0 else 1.0

        # Check amount consistency (within 15% variation)
        if cv > 0.15:
            continue

        dates = [t.transaction_at.date() for t in group]
        gaps = [(dates[i] - dates[i - 1]).days for i in range(1, len(dates)) if (dates[i] - dates[i - 1]).days > 0]
        if not gaps:
            continue

        median_gap = float(np.median(gaps))
        cycle = _classify_cycle(median_gap)
        if not cycle:
            continue

        expected_gap = CYCLE_DAYS[cycle]
        gap_consistency = max(0.0, 1.0 - abs(median_gap - expected_gap) / expected_gap)
        amt_consistency = max(0.0, 1.0 - cv)
        freq_bonus = min(1.0, len(group) / 4.0)
        confidence = round(0.45 * amt_consistency + 0.35 * gap_consistency + 0.20 * freq_bonus, 3)

        if confidence < 0.55:
            continue

        last_tx = group[-1]
        last_date = last_tx.transaction_at.date()
        next_date = last_date + timedelta(days=expected_gap)
        while next_date < today:
            next_date += timedelta(days=expected_gap)

        # Heuristic for potentially forgotten: auto-detected, not yet confirmed, or stale / unused discretionary
        days_since_last = (today - last_date).days
        cat_name = (last_tx.category.name if last_tx.category else "").lower()
        potentially_forgotten = (
            (days_since_last > expected_gap + 5 and cycle == "monthly")
            or ("learning" in norm_name)
            or (len(group) >= 3 and "subscription" in cat_name and not any(t.notes for t in group))
        )

        sub = existing_subs.get(norm_name)
        if sub:
            if sub.status in ("cancelled", "dismissed"):
                continue
            sub.amount = round(float(last_tx.amount), 2)
            sub.billing_cycle = cycle
            sub.last_charged_date = last_date
            sub.next_billing_date = next_date
            sub.confidence_score = confidence
            if sub.status == "detected":
                sub.is_potentially_forgotten = potentially_forgotten
        else:
            sub = Subscription(
                user_id=user_id,
                merchant=last_tx.merchant,
                normalized_merchant=norm_name,
                category_id=last_tx.category_id,
                amount=round(float(last_tx.amount), 2),
                billing_cycle=cycle,
                next_billing_date=next_date,
                last_charged_date=last_date,
                confidence_score=confidence,
                status="detected",
                is_potentially_forgotten=potentially_forgotten,
                detected_automatically=True,
            )
            db.add(sub)
            db.flush()

        # Link transactions
        for t in group:
            t.is_recurring = True
            t.subscription_id = sub.id

        # Ensure an upcoming recurring payment record exists
        existing_upcoming = (
            db.query(RecurringPayment)
            .filter(
                RecurringPayment.subscription_id == sub.id,
                RecurringPayment.expected_date == next_date,
            )
            .first()
        )
        if not existing_upcoming:
            db.add(
                RecurringPayment(
                    user_id=user_id,
                    subscription_id=sub.id,
                    expected_date=next_date,
                    expected_amount=round(float(last_tx.amount), 2),
                    status="upcoming",
                )
            )

        detected_or_updated.append(sub)

    db.commit()
    return detected_or_updated


def get_subscriptions_summary(db: Session, user_id: int, auto_scan: bool = False) -> SubscriptionSummaryResponse:
    if auto_scan:
        detect_recurring_subscriptions(db, user_id)

    subs = (
        db.query(Subscription)
        .options(joinedload(Subscription.category))
        .filter(Subscription.user_id == user_id, Subscription.status != "dismissed")
        .order_by(Subscription.amount.desc())
        .all()
    )
    if not subs and not auto_scan:
        # Run initial scan automatically if user has transactions but no subscriptions yet
        has_tx = db.query(Transaction.id).filter(Transaction.user_id == user_id).first() is not None
        if has_tx:
            detect_recurring_subscriptions(db, user_id)
            subs = (
                db.query(Subscription)
                .options(joinedload(Subscription.category))
                .filter(Subscription.user_id == user_id, Subscription.status != "dismissed")
                .order_by(Subscription.amount.desc())
                .all()
            )

    items = [_to_sub_response(s) for s in subs]
    active_items = [i for i in items if i.status in ("active", "detected")]

    total_monthly = round(sum(i.monthly_equivalent for i in active_items), 2)
    total_annual = round(sum(i.annual_equivalent for i in active_items), 2)
    active_count = sum(1 for i in items if i.status == "active")
    detected_count = sum(1 for i in items if i.status == "detected")
    forgotten_count = sum(1 for i in active_items if i.is_potentially_forgotten)

    today = date.today()
    cutoff = today + timedelta(days=30)
    upcoming_30d = [
        {
            "subscription_id": i.id,
            "merchant": i.merchant,
            "amount": i.amount,
            "due_date": i.next_billing_date.isoformat(),
            "billing_cycle": i.billing_cycle,
            "status": i.status,
        }
        for i in active_items
        if i.next_billing_date and today <= i.next_billing_date <= cutoff
    ]
    upcoming_30d.sort(key=lambda x: x["due_date"])

    # Monthly recurring spending trend from linked recurring transactions
    rec_txs = (
        db.query(Transaction)
        .filter(
            Transaction.user_id == user_id,
            Transaction.type == "expense",
            Transaction.is_recurring.is_(True),
        )
        .all()
    )
    trend_map: dict[str, float] = {}
    for t in rec_txs:
        m = t.transaction_at.strftime("%Y-%m")
        trend_map[m] = trend_map.get(m, 0.0) + float(t.amount)
    monthly_trend = [{"month": m, "amount": round(trend_map[m], 2)} for m in sorted(trend_map.keys())[-6:]]

    return SubscriptionSummaryResponse(
        subscriptions=items,
        total_monthly_cost=total_monthly,
        total_annual_cost=total_annual,
        active_count=active_count,
        detected_count=detected_count,
        forgotten_count=forgotten_count,
        upcoming_30d=upcoming_30d,
        monthly_trend=monthly_trend,
    )


def create_subscription(db: Session, user_id: int, payload: SubscriptionCreate) -> SubscriptionResponse:
    sub = Subscription(
        user_id=user_id,
        merchant=payload.merchant.strip(),
        normalized_merchant=normalize_merchant(payload.merchant),
        category_id=payload.category_id,
        amount=round(float(payload.amount), 2),
        billing_cycle=payload.billing_cycle,
        next_billing_date=payload.next_billing_date,
        last_charged_date=payload.last_charged_date,
        confidence_score=1.0,
        status=payload.status,
        is_potentially_forgotten=False,
        detected_automatically=False,
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    sub = db.query(Subscription).options(joinedload(Subscription.category)).filter(Subscription.id == sub.id).first()
    return _to_sub_response(sub)


def update_subscription(
    db: Session, user_id: int, sub_id: int, payload: SubscriptionUpdate
) -> SubscriptionResponse:
    sub = (
        db.query(Subscription)
        .options(joinedload(Subscription.category))
        .filter(Subscription.id == sub_id, Subscription.user_id == user_id)
        .first()
    )
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")

    if payload.merchant is not None:
        sub.merchant = payload.merchant.strip()
        sub.normalized_merchant = normalize_merchant(payload.merchant)
    if payload.category_id is not None:
        sub.category_id = payload.category_id
    if payload.amount is not None:
        sub.amount = round(float(payload.amount), 2)
    if payload.billing_cycle is not None:
        sub.billing_cycle = payload.billing_cycle
    if payload.next_billing_date is not None:
        sub.next_billing_date = payload.next_billing_date
    if payload.status is not None:
        sub.status = payload.status
        if payload.status == "active":
            sub.is_potentially_forgotten = False
    if payload.is_potentially_forgotten is not None:
        sub.is_potentially_forgotten = payload.is_potentially_forgotten

    db.commit()
    db.refresh(sub)
    sub = db.query(Subscription).options(joinedload(Subscription.category)).filter(Subscription.id == sub.id).first()
    return _to_sub_response(sub)


def delete_subscription(db: Session, user_id: int, sub_id: int) -> None:
    sub = db.query(Subscription).filter(Subscription.id == sub_id, Subscription.user_id == user_id).first()
    if not sub:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subscription not found")
    db.delete(sub)
    db.commit()
