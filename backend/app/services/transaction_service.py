import csv
import io
import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, or_
from sqlalchemy.orm import Session, joinedload

from app.core.money import decimal_sum, money_to_float, quantize_money
from app.models.category import Category
from app.models.transaction import Transaction, TransactionSplit
from app.schemas.transaction import (
    CSVImportResult,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionSplitResponse,
    TransactionSplitsRequest,
    TransactionSummary,
    TransactionUpdate,
)
from app.services.categorization_service import learn_category_rule


def _to_response(tx: Transaction) -> TransactionResponse:
    splits = [
        TransactionSplitResponse(
            id=sp.id,
            category_id=sp.category_id,
            category_name=sp.category.name if sp.category else None,
            category_color=sp.category.color if sp.category else None,
            amount=money_to_float(sp.amount),
            notes=sp.notes,
        )
        for sp in (tx.splits or [])
    ]
    return TransactionResponse(
        id=tx.id,
        user_id=tx.user_id,
        category_id=tx.category_id,
        category_name=tx.category.name if tx.category else None,
        category_color=tx.category.color if tx.category else None,
        amount=money_to_float(tx.amount),
        type=tx.type,
        merchant=tx.merchant,
        description=tx.description,
        transaction_at=tx.transaction_at,
        payment_method=tx.payment_method,
        notes=tx.notes,
        is_recurring=tx.is_recurring,
        subscription_id=tx.subscription_id,
        receipt_id=tx.receipt_id,
        source=tx.source,
        is_split=len(splits) > 0,
        splits=splits,
        created_at=tx.created_at,
        updated_at=tx.updated_at,
    )


def get_accessible_category(db: Session, user_id: int, category_id: int) -> Category:
    cat = (
        db.query(Category)
        .filter(
            Category.id == category_id,
            or_(Category.user_id.is_(None), Category.user_id == user_id),
        )
        .first()
    )
    if not cat:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return cat


def list_categories(db: Session, user_id: int) -> list[Category]:
    return (
        db.query(Category)
        .filter(or_(Category.user_id.is_(None), Category.user_id == user_id))
        .order_by(Category.type.asc(), Category.name.asc())
        .all()
    )


def create_transaction(db: Session, user_id: int, payload: TransactionCreate) -> TransactionResponse:
    cat = get_accessible_category(db, user_id, payload.category_id)
    if cat.type != payload.type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category '{cat.name}' is for {cat.type}, not {payload.type}.",
        )
    tx_dt = payload.transaction_at
    if tx_dt.tzinfo is None:
        tx_dt = tx_dt.replace(tzinfo=timezone.utc)

    tx = Transaction(
        user_id=user_id,
        category_id=payload.category_id,
        amount=quantize_money(payload.amount),
        type=payload.type,
        merchant=payload.merchant.strip(),
        description=payload.description.strip() if payload.description else None,
        transaction_at=tx_dt,
        payment_method=payload.payment_method.strip(),
        notes=payload.notes.strip() if payload.notes else None,
        is_recurring=payload.is_recurring,
        source=payload.source,
        receipt_id=payload.receipt_id,
    )
    db.add(tx)
    learn_category_rule(db, user_id, tx.merchant, tx.category_id, tx.type, commit=False)
    db.commit()
    db.refresh(tx)
    tx = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.category),
            joinedload(Transaction.splits).joinedload(TransactionSplit.category),
        )
        .filter(Transaction.id == tx.id)
        .first()
    )
    return _to_response(tx)


def list_transactions(
    db: Session,
    user_id: int,
    search: Optional[str] = None,
    category_id: Optional[int] = None,
    tx_type: Optional[str] = None,
    payment_method: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    min_amount: Optional[float] = None,
    max_amount: Optional[float] = None,
    sort_by: str = "transaction_at",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 20,
) -> TransactionListResponse:
    query = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.category),
            joinedload(Transaction.splits).joinedload(TransactionSplit.category),
        )
        .filter(Transaction.user_id == user_id)
    )

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Transaction.merchant.ilike(term),
                Transaction.description.ilike(term),
                Transaction.notes.ilike(term),
            )
        )
    if category_id is not None:
        query = query.filter(Transaction.category_id == category_id)
    if tx_type in ("income", "expense"):
        query = query.filter(Transaction.type == tx_type)
    if payment_method:
        query = query.filter(Transaction.payment_method == payment_method)
    if start_date:
        query = query.filter(Transaction.transaction_at >= start_date)
    if end_date:
        query = query.filter(Transaction.transaction_at <= end_date)
    if min_amount is not None:
        query = query.filter(Transaction.amount >= min_amount)
    if max_amount is not None:
        query = query.filter(Transaction.amount <= max_amount)

    # Aggregate summary across all matching rows (before pagination) using Decimal
    filtered_rows = query.all()
    total = len(filtered_rows)
    total_income_dec = decimal_sum(r.amount for r in filtered_rows if r.type == "income")
    total_expenses_dec = decimal_sum(r.amount for r in filtered_rows if r.type == "expense")
    net_savings_dec = total_income_dec - total_expenses_dec
    savings_rate = (
        float((net_savings_dec / total_income_dec) * Decimal("100"))
        if total_income_dec > Decimal("0")
        else 0.0
    )

    sort_col_map = {
        "transaction_at": Transaction.transaction_at,
        "amount": Transaction.amount,
        "merchant": Transaction.merchant,
        "type": Transaction.type,
        "created_at": Transaction.created_at,
    }
    sort_col = sort_col_map.get(sort_by, Transaction.transaction_at)
    order_fn = desc if sort_dir.lower() == "desc" else asc

    offset = (page - 1) * page_size
    paged_rows = query.order_by(order_fn(sort_col), Transaction.id.desc()).offset(offset).limit(page_size).all()
    total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1

    return TransactionListResponse(
        items=[_to_response(tx) for tx in paged_rows],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
        summary=TransactionSummary(
            total_income=money_to_float(total_income_dec),
            total_expenses=money_to_float(total_expenses_dec),
            net_savings=money_to_float(net_savings_dec),
            savings_rate=round(savings_rate, 2),
            transaction_count=total,
        ),
    )


def get_transaction(db: Session, user_id: int, tx_id: int) -> TransactionResponse:
    tx = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.category),
            joinedload(Transaction.splits).joinedload(TransactionSplit.category),
        )
        .filter(Transaction.id == tx_id, Transaction.user_id == user_id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return _to_response(tx)


def update_transaction(
    db: Session, user_id: int, tx_id: int, payload: TransactionUpdate
) -> TransactionResponse:
    tx = (
        db.query(Transaction)
        .options(joinedload(Transaction.splits))
        .filter(Transaction.id == tx_id, Transaction.user_id == user_id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    if tx.splits:
        if payload.amount is not None and quantize_money(payload.amount) != quantize_money(tx.amount):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Clear or update transaction splits before changing the total transaction amount.",
            )
        if payload.type is not None and payload.type != tx.type:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Clear transaction splits before changing the transaction type.",
            )

    next_type = payload.type or tx.type
    next_cat_id = payload.category_id or tx.category_id
    cat = get_accessible_category(db, user_id, next_cat_id)
    if cat.type != next_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category '{cat.name}' is for {cat.type}, not {next_type}.",
        )

    if payload.amount is not None:
        tx.amount = quantize_money(payload.amount)
    if payload.type is not None:
        tx.type = payload.type
    if payload.category_id is not None:
        tx.category_id = payload.category_id
    if payload.merchant is not None:
        tx.merchant = payload.merchant.strip()
    if payload.description is not None:
        tx.description = payload.description.strip()
    if payload.transaction_at is not None:
        dt = payload.transaction_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        tx.transaction_at = dt
    if payload.payment_method is not None:
        tx.payment_method = payload.payment_method.strip()
    if payload.notes is not None:
        tx.notes = payload.notes.strip()
    if payload.is_recurring is not None:
        tx.is_recurring = payload.is_recurring

    if payload.category_id is not None or payload.merchant is not None:
        learn_category_rule(db, user_id, tx.merchant, tx.category_id, tx.type, commit=False)

    db.commit()
    db.refresh(tx)
    tx = (
        db.query(Transaction)
        .options(
            joinedload(Transaction.category),
            joinedload(Transaction.splits).joinedload(TransactionSplit.category),
        )
        .filter(Transaction.id == tx.id)
        .first()
    )
    return _to_response(tx)


def set_transaction_splits(
    db: Session, user_id: int, tx_id: int, payload: TransactionSplitsRequest
) -> TransactionResponse:
    tx = (
        db.query(Transaction)
        .options(joinedload(Transaction.splits))
        .filter(Transaction.id == tx_id, Transaction.user_id == user_id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    tx_total = quantize_money(tx.amount)
    split_total = decimal_sum(s.amount for s in payload.splits)
    if split_total != tx_total:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Split amounts must sum to the original transaction total "
                f"(expected {tx_total}, got {split_total})."
            ),
        )

    for s in payload.splits:
        cat = get_accessible_category(db, user_id, s.category_id)
        if cat.type != tx.type:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Category '{cat.name}' is for {cat.type}, not {tx.type}.",
            )

    # Replace existing splits cleanly
    db.query(TransactionSplit).filter(
        TransactionSplit.transaction_id == tx.id,
        TransactionSplit.user_id == user_id,
    ).delete()

    for s in payload.splits:
        db.add(
            TransactionSplit(
                transaction_id=tx.id,
                user_id=user_id,
                category_id=s.category_id,
                amount=quantize_money(s.amount),
                notes=s.notes.strip() if s.notes else None,
            )
        )

    db.commit()
    return get_transaction(db, user_id, tx.id)


def clear_transaction_splits(db: Session, user_id: int, tx_id: int) -> TransactionResponse:
    tx = db.query(Transaction).filter(Transaction.id == tx_id, Transaction.user_id == user_id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    db.query(TransactionSplit).filter(
        TransactionSplit.transaction_id == tx.id,
        TransactionSplit.user_id == user_id,
    ).delete()
    db.commit()
    return get_transaction(db, user_id, tx.id)


def delete_transaction(db: Session, user_id: int, tx_id: int) -> None:
    tx = db.query(Transaction).filter(Transaction.id == tx_id, Transaction.user_id == user_id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    db.delete(tx)
    db.commit()


def import_transactions_csv(db: Session, user_id: int, raw_bytes: bytes) -> CSVImportResult:
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise HTTPException(status_code=400, detail="CSV file is empty or missing headers.")

    categories = list_categories(db, user_id)
    cat_by_name_type = {(c.name.lower(), c.type): c for c in categories}
    cat_by_slug_type = {(c.slug.lower(), c.type): c for c in categories}
    fallback_expense = next((c for c in categories if c.type == "expense"), None)
    fallback_income = next((c for c in categories if c.type == "income"), None)

    imported = 0
    skipped = 0
    errors: list[str] = []

    for idx, row in enumerate(reader, start=2):
        try:
            norm_row = {k.strip().lower(): (v.strip() if v else "") for k, v in row.items() if k}
            amount_str = norm_row.get("amount", "").replace(",", "").replace("₹", "").strip()
            amount = float(amount_str)
            if amount <= 0:
                raise ValueError("Amount must be positive")

            tx_type = norm_row.get("type", "expense").lower()
            if tx_type not in ("income", "expense"):
                raise ValueError(f"Invalid type '{tx_type}'")

            merchant = norm_row.get("merchant") or norm_row.get("description") or "Imported Merchant"
            description = norm_row.get("description") or merchant
            cat_raw = norm_row.get("category", "").lower()

            cat = (
                cat_by_name_type.get((cat_raw, tx_type))
                or cat_by_slug_type.get((cat_raw, tx_type))
                or next(
                    (c for (name, t), c in cat_by_name_type.items() if t == tx_type and cat_raw and cat_raw in name),
                    None,
                )
            )
            if not cat:
                cat = fallback_income if tx_type == "income" else fallback_expense
            if not cat:
                raise ValueError("No matching category found")

            date_raw = norm_row.get("date") or norm_row.get("transaction_at") or ""
            tx_dt = None
            for fmt in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d",
                "%d-%m-%Y %H:%M",
                "%d-%m-%Y",
                "%d/%m/%Y",
            ):
                try:
                    tx_dt = datetime.strptime(date_raw, fmt).replace(tzinfo=timezone.utc)
                    break
                except ValueError:
                    continue
            if tx_dt is None:
                try:
                    tx_dt = datetime.fromisoformat(date_raw)
                    if tx_dt.tzinfo is None:
                        tx_dt = tx_dt.replace(tzinfo=timezone.utc)
                except ValueError as exc:
                    raise ValueError(f"Unrecognized date '{date_raw}'") from exc

            payment_method = norm_row.get("payment_method") or "UPI"
            notes = norm_row.get("notes") or None
            is_rec = norm_row.get("is_recurring", "").lower() in ("true", "1", "yes")

            tx = Transaction(
                user_id=user_id,
                category_id=cat.id,
                amount=round(amount, 2),
                type=tx_type,
                merchant=merchant[:160],
                description=description[:300],
                transaction_at=tx_dt,
                payment_method=payment_method[:40],
                notes=notes,
                is_recurring=is_rec,
                source="csv",
            )
            db.add(tx)
            imported += 1
        except Exception as exc:
            skipped += 1
            if len(errors) < 20:
                errors.append(f"Row {idx}: {exc}")

    db.commit()
    return CSVImportResult(imported_count=imported, skipped_count=skipped, errors=errors)


def export_transactions_csv(db: Session, user_id: int) -> str:
    rows = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.user_id == user_id)
        .order_by(Transaction.transaction_at.desc())
        .all()
    )
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "date",
            "type",
            "category",
            "merchant",
            "description",
            "amount",
            "payment_method",
            "is_recurring",
            "notes",
            "source",
        ]
    )
    for r in rows:
        writer.writerow(
            [
                r.id,
                r.transaction_at.strftime("%Y-%m-%d %H:%M:%S"),
                r.type,
                r.category.name if r.category else "",
                r.merchant,
                r.description or "",
                f"{float(r.amount):.2f}",
                r.payment_method,
                str(r.is_recurring).lower(),
                r.notes or "",
                r.source,
            ]
        )
    return output.getvalue()
