from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.category import Category
from app.models.receipt import ReceiptUpload
from app.models.user import User
from app.schemas.receipt import ReceiptConfirmRequest, ReceiptItem, ReceiptScanResponse
from app.schemas.transaction import TransactionCreate, TransactionResponse
from app.services.ocr_service import process_receipt_upload
from app.services.transaction_service import create_transaction

router = APIRouter(prefix="/receipts", tags=["Receipt OCR"])


def _receipt_to_response(db: Session, user_id: int, r: ReceiptUpload) -> ReceiptScanResponse:
    cat = None
    if r.suggested_category:
        cat = (
            db.query(Category)
            .filter(
                Category.name == r.suggested_category,
                Category.type == "expense",
                or_(Category.user_id.is_(None), Category.user_id == user_id),
            )
            .first()
        )
    items = [ReceiptItem(**it) for it in (r.extracted_items_json or [])]
    return ReceiptScanResponse(
        id=r.id,
        filename=r.filename,
        ocr_engine=r.ocr_engine,
        raw_text=r.raw_text,
        extracted_merchant=r.extracted_merchant,
        extracted_date=r.extracted_date,
        extracted_total=float(r.extracted_total) if r.extracted_total is not None else None,
        extracted_items=items,
        suggested_category_id=cat.id if cat else None,
        suggested_category=r.suggested_category,
        confidence=r.confidence,
        status=r.status,
        created_at=r.created_at,
    )


@router.get("", response_model=list[ReceiptScanResponse])
def list_receipts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(ReceiptUpload)
        .filter(ReceiptUpload.user_id == current_user.id)
        .order_by(ReceiptUpload.created_at.desc())
        .limit(20)
        .all()
    )
    return [_receipt_to_response(db, current_user.id, r) for r in rows]


@router.post("/scan", response_model=ReceiptScanResponse, status_code=status.HTTP_201_CREATED)
async def scan_receipt(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await process_receipt_upload(db, current_user.id, file)


@router.post("/{receipt_id}/confirm", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
def confirm_receipt(
    receipt_id: int,
    payload: ReceiptConfirmRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    receipt = (
        db.query(ReceiptUpload)
        .filter(ReceiptUpload.id == receipt_id, ReceiptUpload.user_id == current_user.id)
        .first()
    )
    if not receipt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")

    tx = create_transaction(
        db,
        current_user.id,
        TransactionCreate(
            amount=payload.amount,
            type="expense",
            category_id=payload.category_id,
            merchant=payload.merchant,
            description=f"Receipt scan: {receipt.filename}",
            transaction_at=payload.transaction_at,
            payment_method=payload.payment_method,
            notes=payload.notes,
            is_recurring=False,
            source="receipt",
            receipt_id=receipt.id,
        ),
    )
    receipt.status = "saved"
    db.commit()
    return tx


@router.post("/{receipt_id}/discard", status_code=status.HTTP_204_NO_CONTENT)
def discard_receipt(
    receipt_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    receipt = (
        db.query(ReceiptUpload)
        .filter(ReceiptUpload.id == receipt_id, ReceiptUpload.user_id == current_user.id)
        .first()
    )
    if not receipt:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Receipt not found")
    receipt.status = "discarded"
    db.commit()
