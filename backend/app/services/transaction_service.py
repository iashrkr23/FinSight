import csv
import io
import math
from datetime import datetime, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.category import Category
from app.models.transaction import Transaction
from app.schemas.transaction import (
    CSVImportResult,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionSummary,
    TransactionUpdate,
)


def _to_response(tx: Transaction) -> TransactionResponse:
    return TransactionResponse(
        id=tx.id,
        user_id=tx.user_id,
        category_id=tx.category_id,
        category_name=tx.category.name if tx.category else None,
        category_color=tx.category.color if tx.category else None,
        amount=float(tx.amount),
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
        amount=round(float(payload.amount), 2),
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
    db.commit()
    db.refresh(tx)
    tx = db.query(Transaction).options(joinedload(Transaction.category)).filter(Transaction.id == tx.id).first()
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
    query = db.query(Transaction).options(joinedload(Transaction.category)).filter(Transaction.user_id == user_id)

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

    # Aggregate summary across all matching rows (before pagination)
    filtered_rows = query.all()
    total = len(filtered_rows)
    total_income = sum(float(r.amount) for r in filtered_rows if r.type == "income")
    total_expenses = sum(float(r.amount) for r in filtered_rows if r.type == "expense")
    net_savings = total_income - total_expenses
    savings_rate = (net_savings / total_income * 100.0) if total_income > 0 else 0.0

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
            total_income=round(total_income, 2),
            total_expenses=round(total_expenses, 2),
            net_savings=round(net_savings, 2),
            savings_rate=round(savings_rate, 2),
            transaction_count=total,
        ),
    )


def get_transaction(db: Session, user_id: int, tx_id: int) -> TransactionResponse:
    tx = (
        db.query(Transaction)
        .options(joinedload(Transaction.category))
        .filter(Transaction.id == tx_id, Transaction.user_id == user_id)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")
    return _to_response(tx)


def update_transaction(
    db: Session, user_id: int, tx_id: int, payload: TransactionUpdate
) -> TransactionResponse:
    tx = db.query(Transaction).filter(Transaction.id == tx_id, Transaction.user_id == user_id).first()
    if not tx:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transaction not found")

    next_type = payload.type or tx.type
    next_cat_id = payload.category_id or tx.category_id
    cat = get_accessible_category(db, user_id, next_cat_id)
    if cat.type != next_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category '{cat.name}' is for {cat.type}, not {next_type}.",
        )

    if payload.amount is not None:
        tx.amount = round(float(payload.amount), 2)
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

    db.commit()
    db.refresh(tx)
    tx = db.query(Transaction).options(joinedload(Transaction.category)).filter(Transaction.id == tx.id).first()
    return _to_response(tx)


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
                except ValueError:
                    raise ValueError(f"Unrecognized date '{date_raw}'")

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
