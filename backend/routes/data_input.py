"""
Data input routes — CSV/Excel upload, OCR receipt upload/confirm, NLP text entry.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date as dt_date
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from sqlalchemy.orm import Session
from database import get_db
from models import Business, User, Transaction
from schemas import ImportRequest, ReceiptConfirmRequest, ReceiptItemInput
from routes.auth import get_current_user_dep
from services import data_import as svc_import
from services import ocr_service as svc_ocr
from services import ai_service as svc_ai
from services import receipt_service as svc_receipt
from services.data_import import STANDARD_FIELDS

router = APIRouter(prefix="/businesses/{business_id}/data-input", tags=["data-input"])


def _check_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


# ── CSV / Excel Upload ──

@router.post("/upload-csv")
async def upload_csv(
    business_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)

    allowed = (".csv", ".xlsx", ".xls")
    filename = file.filename or ""
    if not any(filename.lower().endswith(ext) for ext in allowed):
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Please upload {', '.join(allowed)} files.",
        )

    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large (max 10 MB)")

    result = svc_import.load_file(content, filename)
    if result.get("error"):
        raise HTTPException(status_code=422, detail=result["error"])

    suggested = svc_ai.suggest_column_mappings(result["columns"], STANDARD_FIELDS)

    return {
        "session_id": result["session_id"],
        "columns": result["columns"],
        "preview": result["preview"],
        "row_count": result["row_count"],
        "suggested_mappings": suggested,
        "standard_fields": STANDARD_FIELDS,
    }


@router.post("/validate-csv")
async def validate_csv(
    business_id: int,
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    session_id = body.get("session_id")
    mappings = body.get("mappings", [])
    if not session_id:
        raise HTTPException(status_code=400, detail="session_id required")
    return svc_import.validate_preview(session_id, mappings)


@router.post("/import-csv")
async def import_csv(
    business_id: int,
    body: ImportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    mappings = [m.model_dump() for m in body.mappings]
    result = svc_import.import_with_mappings(body.session_id, business_id, mappings, db)
    if result.get("error"):
        raise HTTPException(status_code=422, detail=result["error"])
    return result


# ── Receipt Image / PDF OCR Upload ──

@router.post("/upload-image")
async def upload_image(
    business_id: int,
    file: UploadFile = File(...),
    document_type: str = Form("printed"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)

    filename = file.filename or ""
    content = await file.read()
    val = svc_ocr.validate_receipt_file(content, filename)
    if not val["valid"]:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=val["error"])

    upload_id = svc_ocr.save_pending_upload(content, filename)
    result = svc_ocr.process_receipt_document(content, filename, document_type=document_type)
    if not result["success"]:
        return {
            "success": False,
            "upload_id": upload_id,
            "extracted_text": "",
            "structured_data": None,
            "error": result["error"],
            "error_code": result.get("error_code"),
        }

    sd = result["structured_data"]
    dup = svc_receipt.check_duplicate_receipt(
        db=db,
        business_id=business_id,
        file_hash=result.get("file_hash"),
        merchant_name=sd.get("merchant_name"),
        receipt_number=sd.get("receipt_number"),
        transaction_date=sd.get("transaction_date"),
        total_amount=sd.get("total_amount"),
    )

    return {
        "success": True,
        "upload_id": upload_id,
        "file_hash": result.get("file_hash"),
        "extracted_text": sd.get("raw_ocr_text", ""),
        "structured_data": sd,
        "duplicate_warning": dup,
        "error": None,
    }


@router.post("/confirm-ocr")
async def confirm_ocr(
    business_id: int,
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Save confirmed OCR receipt (multi-item or single-transaction format) to DB."""
    _check_biz(business_id, current_user, db)

    # Support full ReceiptConfirmRequest directly
    if "items" in body or "merchant_name" in body or "total_amount" in body:
        payload = ReceiptConfirmRequest(business_id=business_id, **{k: v for k, v in body.items() if k != "business_id"})
        rec = svc_receipt.confirm_receipt(db, business_id, current_user.id, payload)
        return {"message": "Receipt confirmed and saved", "id": rec.id, "receipt_id": rec.id}

    # Legacy single-transaction fallback
    data = body.get("transaction", {})
    if not data:
        raise HTTPException(status_code=400, detail="No transaction or receipt data provided")

    total = svc_import._safe_float(data.get("amount")) or svc_import._safe_float(data.get("total_amount"))
    if total is None:
        raise HTTPException(status_code=400, detail="Amount is required")

    t_type = str(data.get("transaction_type") or "sale").lower()
    if t_type not in ("sale", "purchase"):
        t_type = "sale"

    qty = svc_import._safe_float(data.get("quantity")) or 1.0
    unit_p = svc_import._safe_float(data.get("unit_price")) or round(total / qty, 2)
    items = []
    if data.get("product"):
        items.append(ReceiptItemInput(
            product_name=str(data["product"]),
            quantity=qty,
            unit_price=unit_p,
            total_price=total,
            category=data.get("category"),
        ))

    payload = ReceiptConfirmRequest(
        business_id=business_id,
        transaction_date=data.get("date") or dt_date.today().isoformat(),
        transaction_type=t_type,
        total_amount=total,
        subtotal=total,
        items=items,
        raw_ocr_text=data.get("description") or "",
    )
    rec = svc_receipt.confirm_receipt(db, business_id, current_user.id, payload)
    return {"message": "Transaction saved", "id": rec.id, "receipt_id": rec.id}


# ── Natural Language Entry ──

@router.post("/nlp-extract")
async def nlp_extract(
    business_id: int,
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    text = body.get("text", "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text cannot be empty")
    language = body.get("language", "English")
    result = svc_ai.extract_transaction_from_text(text, language=language)
    return {"extracted": result, "original_text": text, "language": language}


@router.post("/confirm-nlp")
async def confirm_nlp(
    business_id: int,
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Save confirmed NLP-extracted transaction."""
    _check_biz(business_id, current_user, db)
    data = body.get("transaction", {})
    if not data:
        raise HTTPException(status_code=400, detail="No transaction data provided")

    total = svc_import._safe_float(data.get("amount")) or svc_import._safe_float(data.get("total_amount"))
    if total is None:
        raise HTTPException(status_code=400, detail="Amount is required")

    t_type = str(data.get("transaction_type") or "sale").lower()
    if t_type not in ("sale", "purchase"):
        t_type = "sale"

    t = Transaction(
        business_id=business_id,
        date=svc_import._parse_date(data.get("date")) or dt_date.today(),
        type=t_type,
        quantity=svc_import._safe_float(data.get("quantity")),
        unit_price=svc_import._safe_float(data.get("unit_price")),
        total_amount=total,
        product_name=data.get("product"),
        category=data.get("category"),
        description=data.get("description"),
        source="nlp",
    )
    db.add(t)
    db.commit()
    db.refresh(t)
    return {"message": "Transaction saved", "id": t.id}
