from datetime import timedelta
from typing import Optional

import numpy as np
from fastapi import HTTPException, status
from sklearn.ensemble import IsolationForest
from sqlalchemy.orm import Session, joinedload

from app.models.insight import FinancialInsight
from app.models.transaction import Transaction
from app.schemas.ml import AnomalyItem, AnomalyScanResponse
from app.services.subscription_service import normalize_merchant


def _to_anomaly_item(insight: FinancialInsight, tx: Transaction) -> AnomalyItem:
    meta = insight.metadata_json or {}
    return AnomalyItem(
        insight_id=insight.id,
        transaction_id=tx.id,
        merchant=tx.merchant,
        category_name=tx.category.name if tx.category else "Uncategorized",
        amount=float(tx.amount),
        transaction_at=tx.transaction_at,
        payment_method=tx.payment_method,
        anomaly_score=round(float(insight.anomaly_score or 0.0), 3),
        severity=insight.severity,
        reason=insight.description,
        historical_baseline=meta.get("historical_baseline"),
        multiplier=meta.get("multiplier"),
        anomaly_kind=meta.get("anomaly_kind", "isolation_forest"),
        status=insight.status,
    )


def scan_anomalies(db: Session, user_id: int) -> AnomalyScanResponse:
    txs = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id, Transaction.type == "expense")
        .order_by(Transaction.transaction_at.asc())
        .all()
    )

    if len(txs) < 5:
        return AnomalyScanResponse(
            scanned_transactions=len(txs),
            anomalies_detected=0,
            anomalies=[],
            note="At least 5 expense transactions are required for reliable anomaly detection.",
        )

    existing_insights = (
        db.query(FinancialInsight)
        .filter(
            FinancialInsight.user_id == user_id,
            FinancialInsight.insight_type == "anomaly",
        )
        .all()
    )
    insight_by_tx: dict[int, FinancialInsight] = {
        i.related_transaction_id: i for i in existing_insights if i.related_transaction_id is not None
    }

    # Build category baselines
    cat_amounts: dict[int, list[float]] = {}
    for t in txs:
        cat_amounts.setdefault(t.category_id, []).append(float(t.amount))

    cat_stats: dict[int, tuple[float, float]] = {}
    for cid, vals in cat_amounts.items():
        arr = np.array(vals, dtype=float)
        med = float(np.median(arr))
        mad = float(np.median(np.abs(arr - med)))
        scale = 1.4826 * mad if mad > 0 else max(float(np.std(arr)), 1.0)
        cat_stats[cid] = (med, scale)

    # 1. Duplicate transaction detection (same merchant + amount within 60 minutes)
    duplicate_tx_ids: dict[int, str] = {}
    for i in range(1, len(txs)):
        prev = txs[i - 1]
        curr = txs[i]
        # Compare against recent window
        for j in range(i - 1, -1, -1):
            earlier = txs[j]
            diff = (curr.transaction_at - earlier.transaction_at).total_seconds()
            if diff > 3600:
                break
            if (
                normalize_merchant(curr.merchant) == normalize_merchant(earlier.merchant)
                and abs(float(curr.amount) - float(earlier.amount)) <= max(1.0, float(curr.amount) * 0.01)
            ):
                mins = max(1, int(round(diff / 60)))
                duplicate_tx_ids[curr.id] = (
                    f"Potential duplicate charge: same merchant '{curr.merchant}' and amount "
                    f"₹{float(curr.amount):,.2f} within {mins} minute(s)."
                )
                break

    # 2. Unsupervised Isolation Forest on numerical behavioral features
    features = []
    for t in txs:
        amt = float(t.amount)
        med, scale = cat_stats[t.category_id]
        z_cat = (amt - med) / max(scale, 1.0)
        ratio = amt / max(med, 1.0)
        features.append(
            [
                np.log1p(amt),
                z_cat,
                min(ratio, 20.0),
                float(t.transaction_at.hour),
                float(t.transaction_at.weekday()),
            ]
        )
    X = np.array(features, dtype=float)
    iso = IsolationForest(contamination=0.06, random_state=42, n_estimators=150)
    iso_preds = iso.fit_predict(X)
    raw_scores = -iso.score_samples(X)  # higher = more anomalous
    min_s, max_s = float(np.min(raw_scores)), float(np.max(raw_scores))
    norm_scores = (
        (raw_scores - min_s) / (max_s - min_s)
        if max_s > min_s
        else np.zeros_like(raw_scores)
    )

    # 3. Sudden monthly category spend spike detection
    monthly_cat_spend: dict[tuple[int, str], float] = {}
    for t in txs:
        key = (t.category_id, t.transaction_at.strftime("%Y-%m"))
        monthly_cat_spend[key] = monthly_cat_spend.get(key, 0.0) + float(t.amount)

    cat_monthly_hist: dict[int, list[float]] = {}
    for (cid, _m), val in monthly_cat_spend.items():
        cat_monthly_hist.setdefault(cid, []).append(val)

    # Evaluate each transaction
    for idx, t in enumerate(txs):
        # Skip fixed recurring transactions unless duplicate
        if t.is_recurring and t.id not in duplicate_tx_ids:
            continue

        amt = float(t.amount)
        med, scale = cat_stats[t.category_id]
        z_cat = (amt - med) / max(scale, 1.0)
        multiplier = round(amt / med, 2) if med > 0 else 1.0
        iso_flag = iso_preds[idx] == -1
        iso_score = float(norm_scores[idx])

        kind: Optional[str] = None
        reason: Optional[str] = None
        severity = "info"
        final_score = iso_score

        if t.id in duplicate_tx_ids:
            kind = "potential_duplicate"
            reason = duplicate_tx_ids[t.id]
            severity = "warning"
            final_score = max(0.82, iso_score)
        elif len(cat_amounts[t.category_id]) >= 4 and z_cat >= 3.2 and multiplier >= 2.2:
            kind = "category_spike"
            cat_name = t.category.name if t.category else "this category"
            reason = (
                f"Unusually large {cat_name} transaction: ₹{amt:,.2f} is {multiplier:.1f}x your "
                f"typical median of ₹{med:,.2f} (not automatically marked fraudulent)."
            )
            severity = "critical" if multiplier >= 4.0 else "warning"
            final_score = max(0.75, min(0.99, iso_score + 0.15))
        elif iso_flag and amt > med * 1.6 and len(cat_amounts[t.category_id]) >= 3:
            # Check if month total also spiked suddenly
            m_key = (t.category_id, t.transaction_at.strftime("%Y-%m"))
            hist_vals = cat_monthly_hist.get(t.category_id, [])
            m_avg = float(np.mean(hist_vals)) if hist_vals else med
            m_curr = monthly_cat_spend.get(m_key, amt)
            if len(hist_vals) >= 3 and m_curr > m_avg * 1.75:
                kind = "sudden_increase"
                cat_name = t.category.name if t.category else "this category"
                reason = (
                    f"Sudden spending increase in {cat_name}: monthly spend reached ₹{m_curr:,.2f} "
                    f"vs historical average ₹{m_avg:,.2f}, driven by ₹{amt:,.2f} at {t.merchant}."
                )
            else:
                kind = "isolation_forest"
                cat_name = t.category.name if t.category else "this category"
                reason = (
                    f"Flagged by Isolation Forest as an outlier pattern in {cat_name}: "
                    f"₹{amt:,.2f} at {t.merchant} vs typical median ₹{med:,.2f}."
                )
            severity = "warning" if multiplier < 4.0 else "critical"

        if not kind or not reason:
            continue

        existing = insight_by_tx.get(t.id)
        if existing:
            # Preserve user confirm/dismiss decision
            if existing.status in ("confirmed", "dismissed"):
                continue
            existing.severity = severity
            existing.description = reason
            existing.anomaly_score = round(final_score, 3)
            existing.metric_value = amt
            existing.metadata_json = {
                "anomaly_kind": kind,
                "historical_baseline": round(med, 2),
                "multiplier": multiplier,
                "z_score": round(z_cat, 2),
            }
        else:
            ins = FinancialInsight(
                user_id=user_id,
                insight_type="anomaly",
                severity=severity,
                title=f"Unusual {t.category.name if t.category else 'Expense'}: {t.merchant}",
                description=reason,
                metric_value=amt,
                anomaly_score=round(final_score, 3),
                metadata_json={
                    "anomaly_kind": kind,
                    "historical_baseline": round(med, 2),
                    "multiplier": multiplier,
                    "z_score": round(z_cat, 2),
                },
                related_transaction_id=t.id,
                status="active",
            )
            db.add(ins)

    db.commit()

    all_anomalies = (
        db.query(FinancialInsight)
        .options(joinedload(FinancialInsight.related_transaction).joinedload(Transaction.category))
        .filter(
            FinancialInsight.user_id == user_id,
            FinancialInsight.insight_type == "anomaly",
            FinancialInsight.related_transaction_id.isnot(None),
        )
        .order_by(FinancialInsight.anomaly_score.desc(), FinancialInsight.created_at.desc())
        .all()
    )

    items = [
        _to_anomaly_item(ins, ins.related_transaction)
        for ins in all_anomalies
        if ins.related_transaction is not None
    ]
    active_count = sum(1 for i in items if i.status == "active")

    return AnomalyScanResponse(
        scanned_transactions=len(txs),
        anomalies_detected=active_count,
        anomalies=items,
        note=(
            "Anomalies combine Isolation Forest outlier scoring, robust category Z-scores (MAD), "
            "sudden monthly increases, and near-duplicate detection. Flagged items require user review."
        ),
    )


def update_anomaly_status(db: Session, user_id: int, insight_id: int, action: str) -> AnomalyItem:
    ins = (
        db.query(FinancialInsight)
        .options(joinedload(FinancialInsight.related_transaction).joinedload(Transaction.category))
        .filter(
            FinancialInsight.id == insight_id,
            FinancialInsight.user_id == user_id,
            FinancialInsight.insight_type == "anomaly",
        )
        .first()
    )
    if not ins or not ins.related_transaction:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Anomaly insight not found")

    ins.status = "confirmed" if action == "confirm" else "dismissed"
    db.commit()
    db.refresh(ins)
    return _to_anomaly_item(ins, ins.related_transaction)
