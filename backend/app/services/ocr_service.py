import io
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from fastapi import HTTPException, UploadFile, status
from PIL import Image, ImageOps
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.category import Category
from app.models.receipt import ReceiptUpload
from app.schemas.receipt import ReceiptItem, ReceiptScanResponse

ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
ALLOWED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

_RAPID_OCR_INSTANCE = None


def _get_rapid_ocr():
    global _RAPID_OCR_INSTANCE
    if _RAPID_OCR_INSTANCE is None:
        from rapidocr_onnxruntime import RapidOCR

        _RAPID_OCR_INSTANCE = RapidOCR()
    return _RAPID_OCR_INSTANCE


def _run_ocr_on_image_bytes(image_bytes: bytes) -> tuple[str, str, float]:
    """Run local open-source OCR using RapidOCR (ONNX) with fallback handling."""
    img = Image.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img).convert("RGB")
    import numpy as np

    img_arr = np.array(img)
    try:
        ocr = _get_rapid_ocr()
        result, _ = ocr(img_arr)
        if result:
            lines = [item[1] for item in result if len(item) >= 2 and item[1]]
            scores = [float(item[2]) for item in result if len(item) >= 3 and item[2] is not None]
            avg_conf = sum(scores) / len(scores) if scores else 0.75
            return "\n".join(lines), "rapidocr-onnxruntime", round(avg_conf, 3)
    except Exception:
        pass

    # Fallback: try pytesseract if tesseract binary is installed
    try:
        import pytesseract

        text = pytesseract.image_to_string(img)
        if text.strip():
            return text.strip(), "pytesseract", 0.72
    except Exception:
        pass

    return "", "rapidocr-onnxruntime", 0.0


def _suggest_category_slug(merchant: Optional[str], raw_text: str) -> str:
    combined = f"{merchant or ''} {raw_text}".lower()
    rules = [
        ("groceries", ["bigbasket", "blinkit", "zepto", "dmart", "supermarket", "mart", "grocery", "kirana", "reliance fresh"]),
        ("food", ["swiggy", "zomato", "restaurant", "cafe", "coffee", "bakery", "pizza", "biryani", "hotel", "dining", "chai", "tea"]),
        ("healthcare", ["apollo", "pharma", "pharmacy", "1mg", "medplus", "hospital", "clinic", "diagnostic", "medical"]),
        ("transportation", ["uber", "ola", "metro", "petrol", "diesel", "fuel", "indian oil", "hpcl", "bpcl", "parking", "toll"]),
        ("shopping", ["amazon", "flipkart", "myntra", "croma", "reliance digital", "decathlon", "apparel", "mall", "electronics"]),
        ("entertainment", ["pvr", "inox", "cinema", "bookmyshow", "theatre", "ticket", "gaming"]),
        ("utilities", ["electricity", "bescom", "airtel", "jio", "broadband", "water", "gas", "bill"]),
        ("education", ["book", "stationery", "tuition", "course", "udemy", "college"]),
    ]
    for slug, keywords in rules:
        if any(kw in combined for kw in keywords):
            return slug
    return "shopping"


def parse_indian_receipt_text(raw_text: str) -> dict[str, Any]:
    """Parse merchant, date, total, and line items from OCR text (Indian receipt conventions)."""
    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    merchant: Optional[str] = None
    skip_words = ("tax invoice", "receipt", "gstin", "cash memo", "bill", "welcome", "phone", "tel:")
    for ln in lines[:6]:
        low = ln.lower()
        if len(ln) >= 3 and not any(sw in low for sw in skip_words) and not re.fullmatch(r"[\d\W]+", ln):
            merchant = ln[:160]
            break

    # Extract Date
    extracted_date: Optional[str] = None
    date_patterns = [
        r"\b(\d{4}[-/]\d{2}[-/]\d{2})\b",
        r"\b(\d{2}[-/]\d{2}[-/]\d{4})\b",
        r"\b(\d{2}[-/]\d{2}[-/]\d{2})\b",
    ]
    for pat in date_patterns:
        m = re.search(pat, raw_text)
        if m:
            raw_d = m.group(1)
            for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y"):
                try:
                    dt = datetime.strptime(raw_d, fmt)
                    extracted_date = dt.strftime("%Y-%m-%d")
                    break
                except ValueError:
                    continue
            if extracted_date:
                break

    # Extract Total Amount (prioritize Grand Total / Net Amount / Total Payable)
    extracted_total: Optional[float] = None
    total_keywords = ("grand total", "net payable", "net amount", "total payable", "amount payable", "total")
    amount_regex = re.compile(r"(?:rs\.?|inr|₹)?\s*([0-9]{1,3}(?:,[0-9]{2,3})*(?:\.[0-9]{1,2})|[0-9]+(?:\.[0-9]{1,2})?)", re.I)

    for ln in reversed(lines):
        low = ln.lower()
        if "subtotal" in low or "sub total" in low or "cgst" in low or "sgst" in low:
            continue
        if any(kw in low for kw in total_keywords):
            matches = amount_regex.findall(ln)
            if matches:
                try:
                    val = float(matches[-1].replace(",", ""))
                    if val > 0:
                        extracted_total = round(val, 2)
                        break
                except ValueError:
                    pass

    if extracted_total is None:
        # Fallback: pick largest reasonable monetary value with decimals or currency prefix
        candidates: list[float] = []
        for ln in lines:
            for m in re.finditer(r"(?:₹|rs\.?|inr)\s*([0-9,]+\.[0-9]{2}|[0-9,]+)", ln, re.I):
                try:
                    candidates.append(float(m.group(1).replace(",", "")))
                except ValueError:
                    pass
        if not candidates:
            for ln in lines:
                for m in re.finditer(r"\b([0-9,]+\.[0-9]{2})\b", ln):
                    try:
                        candidates.append(float(m.group(1).replace(",", "")))
                    except ValueError:
                        pass
        if candidates:
            extracted_total = round(max(candidates), 2)

    # Extract Line Items (e.g., "Masala Dosa  2  180.00" or "Coffee 120.00")
    items: list[ReceiptItem] = []
    ignore_item_words = ("total", "gst", "tax", "discount", "round", "change", "cash", "upi", "card", "gstin")
    item_line_re = re.compile(r"^([A-Za-z][A-Za-z0-9\s\-\.&/]{2,45}?)\s+(?:(\d+)\s*[xX*]?\s+)?(?:₹|rs\.?)?\s*([0-9,]+\.[0-9]{2}|[0-9]{2,6})$", re.I)
    for ln in lines:
        low = ln.lower()
        if any(w in low for w in ignore_item_words):
            continue
        m = item_line_re.match(ln)
        if m:
            name = m.group(1).strip()
            qty = float(m.group(2)) if m.group(2) else 1.0
            try:
                price = float(m.group(3).replace(",", ""))
                if 1.0 <= price <= 500000.0 and (extracted_total is None or price <= extracted_total):
                    items.append(ReceiptItem(name=name, quantity=qty, price=round(price, 2)))
            except ValueError:
                pass

    return {
        "merchant": merchant,
        "date": extracted_date,
        "total": extracted_total,
        "items": items[:15],
        "suggested_slug": _suggest_category_slug(merchant, raw_text),
    }


async def process_receipt_upload(db: Session, user_id: int, file: UploadFile) -> ReceiptScanResponse:
    settings = get_settings()
    orig_name = Path(file.filename or "receipt.png").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS or (file.content_type and file.content_type.lower() not in ALLOWED_MIME_TYPES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Upload a PNG, JPG, JPEG, or WEBP receipt image.",
        )

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if not content or len(content) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File must be non-empty and under {settings.MAX_UPLOAD_MB} MB.",
        )

    # Verify actual image integrity
    try:
        with Image.open(io.BytesIO(content)) as verify_img:
            verify_img.verify()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupted or invalid image file.",
        ) from exc

    user_dir = settings.upload_path / f"user_{user_id}"
    user_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}{ext}"
    stored_path = user_dir / safe_name
    stored_path.write_bytes(content)

    raw_text, engine_name, confidence = _run_ocr_on_image_bytes(content)
    parsed = parse_indian_receipt_text(raw_text)

    # Match suggested category
    slug = parsed["suggested_slug"]
    cat = (
        db.query(Category)
        .filter(
            Category.type == "expense",
            Category.slug == slug,
            or_(Category.user_id.is_(None), Category.user_id == user_id),
        )
        .first()
    )
    if not cat:
        cat = (
            db.query(Category)
            .filter(
                Category.type == "expense",
                or_(Category.user_id.is_(None), Category.user_id == user_id),
            )
            .first()
        )

    receipt = ReceiptUpload(
        user_id=user_id,
        filename=orig_name[:255],
        stored_path=str(stored_path),
        mime_type=file.content_type or "image/png",
        file_size_bytes=len(content),
        ocr_engine=engine_name,
        raw_text=raw_text or None,
        extracted_merchant=parsed["merchant"],
        extracted_date=parsed["date"],
        extracted_total=parsed["total"],
        extracted_items_json=[item.model_dump() for item in parsed["items"]],
        suggested_category=cat.name if cat else "Shopping",
        confidence=confidence,
        status="pending_review",
    )
    db.add(receipt)
    db.commit()
    db.refresh(receipt)

    return ReceiptScanResponse(
        id=receipt.id,
        filename=receipt.filename,
        ocr_engine=receipt.ocr_engine,
        raw_text=receipt.raw_text,
        extracted_merchant=receipt.extracted_merchant,
        extracted_date=receipt.extracted_date,
        extracted_total=float(receipt.extracted_total) if receipt.extracted_total is not None else None,
        extracted_items=parsed["items"],
        suggested_category_id=cat.id if cat else None,
        suggested_category=receipt.suggested_category,
        confidence=receipt.confidence,
        status=receipt.status,
        created_at=receipt.created_at,
    )
