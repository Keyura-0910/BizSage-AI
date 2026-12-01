"""
Receipt & OCR Routes
Canonical endpoints for receipt upload, OCR extraction, user confirmation,
history retrieval, updates, and deletion.
"""
import os
import re
from datetime import date
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query, status
from sqlalchemy.orm import Session, joinedload

from database import get_db
from models import Business, Receipt, User
from schemas import (
    ReceiptProcessResponse,
    ReceiptConfirmRequest,
    ReceiptOut,
    DuplicateReceiptInfo,
)
from routes.auth import get_current_user_dep
from services import ocr_service as svc_ocr
from services import receipt_service as svc_receipt

router = APIRouter(prefix="/receipts", tags=["receipts"])


def resolve_user_business(
    business_id: Optional[int],
    current_user: User,
    db: Session,
) -> Business:
    if business_id is not None:
        biz = db.query(Business).filter(
            Business.id == business_id, Business.user_id == current_user.id
        ).first()
        if not biz:
            raise HTTPException(status_code=404, detail="Business not found")
        return biz
    biz = db.query(Business).filter(Business.user_id == current_user.id).order_by(Business.id.asc()).first()
    if not biz:
        raise HTTPException(
            status_code=400,
            detail="No business workspace found. Please create a business first.",
        )
    return biz


def _find_pending_file(upload_id: str) -> Optional[tuple[bytes, str]]:
    if not upload_id or not re.fullmatch(r"[a-f0-9-]{36}", upload_id):
        return None
    pending_dir = os.path.join(svc_ocr.RECEIPTS_UPLOAD_DIR, "pending")
    for ext in svc_ocr.ALLOWED_EXTENSIONS:
        path = os.path.join(pending_dir, f"{upload_id}{ext}")
        if os.path.isfile(path):
            with open(path, "rb") as f:
                return f.read(), Path(path).name
    return None


@router.get("/ocr-status")
def ocr_status(current_user: User = Depends(get_current_user_dep)):
    """Check availability of Gemini Vision, Tesseract OCR, PyMuPDF, and OpenCV."""
    return svc_ocr.get_ocr_status()


@router.post("/upload")
async def upload_receipt(
    file: UploadFile = File(...),
    business_id: Optional[int] = Form(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Validate and stage a receipt image/PDF (JPG, JPEG, PNG, PDF) prior to OCR processing."""
    biz = resolve_user_business(business_id, current_user, db)
    filename = file.filename or "receipt.jpg"
    content = await file.read()

    val = svc_ocr.validate_receipt_file(content, filename)
    if not val["valid"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"message": val["error"], "error_code": val["error_code"]},
        )

    upload_id = svc_ocr.save_pending_upload(content, filename)
    dup = svc_receipt.check_duplicate_receipt(db, biz.id, file_hash=val["file_hash"])

    return {
        "success": True,
        "upload_id": upload_id,
        "business_id": biz.id,
        "filename": filename,
        "size_bytes": len(content),
        "file_hash": val["file_hash"],
        "duplicate_warning": dup,
    }


@router.post("/process", response_model=ReceiptProcessResponse)
async def process_receipt(
    file: Optional[UploadFile] = File(None),
    upload_id: Optional[str] = Form(None),
    business_id: Optional[int] = Form(None),
    document_type: str = Form("printed"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """
    Run image preprocessing + OCR + structured extraction on an uploaded receipt
    (accepts either direct multipart `file` or a previously staged `upload_id`).
    Does NOT save to database until `/api/receipts/confirm` is called.
    """
    biz = resolve_user_business(business_id, current_user, db)

    if file is not None:
        filename = file.filename or "receipt.jpg"
        content = await file.read()
        val = svc_ocr.validate_receipt_file(content, filename)
        if not val["valid"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"message": val["error"], "error_code": val["error_code"]},
            )
        upload_id = svc_ocr.save_pending_upload(content, filename)
    elif upload_id:
        found = _find_pending_file(upload_id)
        if not found:
            raise HTTPException(status_code=404, detail="Staged upload not found or expired.")
        content, filename = found
    else:
        raise HTTPException(status_code=400, detail="Provide either 'file' or 'upload_id'.")

    result = svc_ocr.process_receipt_document(content, filename, document_type=document_type)
    if not result["success"]:
        return ReceiptProcessResponse(
            success=False,
            upload_id=upload_id,
            filename=filename,
            file_hash=result.get("file_hash"),
            structured_data=None,
            duplicate_warning=None,
            error=result["error"],
            error_code=result.get("error_code"),
        )

    sd = result["structured_data"]
    dup = svc_receipt.check_duplicate_receipt(
        db=db,
        business_id=biz.id,
        file_hash=result.get("file_hash"),
        merchant_name=sd.get("merchant_name"),
        receipt_number=sd.get("receipt_number"),
        transaction_date=sd.get("transaction_date"),
        total_amount=sd.get("total_amount"),
    )

    return ReceiptProcessResponse(
        success=True,
        upload_id=upload_id,
        filename=filename,
        file_hash=result.get("file_hash"),
        structured_data=sd,
        duplicate_warning=DuplicateReceiptInfo(**dup),
        error=None,
        error_code=None,
    )


@router.post("/confirm", response_model=ReceiptOut)
def confirm_receipt(
    payload: ReceiptConfirmRequest,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Persist user-verified receipt data, line items, transactions, and stock updates."""
    biz = resolve_user_business(payload.business_id or business_id, current_user, db)
    receipt = svc_receipt.confirm_receipt(db, biz.id, current_user.id, payload)
    return (
        db.query(Receipt)
        .options(joinedload(Receipt.items))
        .filter(Receipt.id == receipt.id)
        .first()
    )


@router.get("", response_model=List[ReceiptOut])
def list_receipts(
    business_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """List confirmed receipts for the active business."""
    biz = resolve_user_business(business_id, current_user, db)
    q = (
        db.query(Receipt)
        .options(joinedload(Receipt.items))
        .filter(Receipt.business_id == biz.id)
    )
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (Receipt.merchant_name.ilike(like)) | (Receipt.receipt_number.ilike(like))
        )
    if start_date:
        q = q.filter(Receipt.transaction_date >= start_date)
    if end_date:
        q = q.filter(Receipt.transaction_date <= end_date)
    return (
        q.order_by(Receipt.transaction_date.desc(), Receipt.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/{receipt_id}", response_model=ReceiptOut)
def get_receipt(
    receipt_id: int,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    rec = (
        db.query(Receipt)
        .options(joinedload(Receipt.items))
        .filter(Receipt.id == receipt_id, Receipt.business_id == biz.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Receipt not found")
    return rec


@router.put("/{receipt_id}", response_model=ReceiptOut)
def update_receipt(
    receipt_id: int,
    payload: ReceiptConfirmRequest,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(payload.business_id or business_id, current_user, db)
    rec = svc_receipt.update_receipt(db, biz.id, receipt_id, payload)
    return (
        db.query(Receipt)
        .options(joinedload(Receipt.items))
        .filter(Receipt.id == rec.id)
        .first()
    )


@router.delete("/{receipt_id}")
def delete_receipt(
    receipt_id: int,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    return svc_receipt.delete_receipt(db, biz.id, receipt_id)
