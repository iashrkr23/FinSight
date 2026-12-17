from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.transaction import (
    CSVImportResult,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionSplitsRequest,
    TransactionUpdate,
)
from app.services.transaction_service import (
    clear_transaction_splits,
    create_transaction,
    delete_transaction,
    export_transactions_csv,
    get_transaction,
    import_transactions_csv,
    list_transactions,
    set_transaction_splits,
    update_transaction,
)

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.get("", response_model=TransactionListResponse)
def get_transactions(
    search: Optional[str] = Query(default=None),
    category_id: Optional[int] = Query(default=None),
    type: Optional[str] = Query(default=None, pattern="^(income|expense)$"),
    payment_method: Optional[str] = Query(default=None),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    min_amount: Optional[float] = Query(default=None, ge=0),
    max_amount: Optional[float] = Query(default=None, ge=0),
    sort_by: str = Query(default="transaction_at"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return list_transactions(
        db=db,
        user_id=current_user.id,
        search=search,
        category_id=category_id,
        tx_type=type,
        payment_method=payment_method,
        start_date=start_date,
        end_date=end_date,
        min_amount=min_amount,
        max_amount=max_amount,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
def add_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return create_transaction(db, current_user.id, payload)


@router.get("/export")
def export_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    csv_text = export_transactions_csv(db, current_user.id)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="finsight_transactions.csv"'},
    )


@router.post("/import", response_model=CSVImportResult)
async def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    content = await file.read()
    return import_transactions_csv(db, current_user.id, content)


@router.get("/{tx_id}", response_model=TransactionResponse)
def read_transaction(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return get_transaction(db, current_user.id, tx_id)


@router.patch("/{tx_id}", response_model=TransactionResponse)
def edit_transaction(
    tx_id: int,
    payload: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return update_transaction(db, current_user.id, tx_id, payload)


@router.delete("/{tx_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_transaction(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    delete_transaction(db, current_user.id, tx_id)


@router.post("/{tx_id}/splits", response_model=TransactionResponse)
def split_transaction(
    tx_id: int,
    payload: TransactionSplitsRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return set_transaction_splits(db, current_user.id, tx_id, payload)


@router.delete("/{tx_id}/splits", response_model=TransactionResponse)
def remove_transaction_splits(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return clear_transaction_splits(db, current_user.id, tx_id)
