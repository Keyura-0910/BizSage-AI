"""
Receipt Persistence, Duplicate Detection & Inventory Integration Service
Handles atomic confirmation, update, and deletion of receipts along with
merchant linking, product matching, transaction creation, and inventory movements.
"""
import os
import re
import hashlib
import logging
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional, List, Dict, Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from rapidfuzz import fuzz

from models import (
    Business,
    Merchant,
    Product,
    Receipt,
    ReceiptItem,
    Transaction,
    InventoryMovement,
    DeletionLog,
)
from schemas import ReceiptConfirmRequest
from services.ocr_service import finalize_pending_upload, BASE_DIR

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def normalize_name(val: Optional[str]) -> str:
    if not val:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", val.lower()).strip()


def compute_dedup_signature(
    business_id: int,
    merchant_name: Optional[str],
    receipt_number: Optional[str],
    tx_date: Optional[date],
    total_amount: float,
) -> str:
    m_norm = normalize_name(merchant_name)
    r_norm = re.sub(r"[^a-z0-9]+", "", (receipt_number or "").lower())
    d_str = tx_date.isoformat() if tx_date else ""
    amt_str = f"{round(float(total_amount), 2):.2f}"
    raw = f"{business_id}|{m_norm}|{r_norm}|{d_str}|{amt_str}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def parse_tx_date(val: Optional[str]) -> date:
    if not val:
        return date.today()
    try:
        return date.fromisoformat(str(val)[:10])
    except ValueError:
        from services.receipt_parser import parse_receipt_date
        iso = parse_receipt_date(val)
        if iso:
            return date.fromisoformat(iso)
        return date.today()


def check_duplicate_receipt(
    db: Session,
    business_id: int,
    file_hash: Optional[str] = None,
    merchant_name: Optional[str] = None,
    receipt_number: Optional[str] = None,
    transaction_date: Optional[str] = None,
    total_amount: Optional[float] = None,
    exclude_receipt_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Detect duplicate receipts by:
      1. Exact uploaded file SHA-256 hash.
      2. Same business + receipt_number + merchant_name (when receipt_number is present).
      3. Same business + normalized dedup_signature (merchant + receipt_number + date + total).
    """
    base_q = db.query(Receipt).filter(
        Receipt.business_id == business_id,
        Receipt.status != "cancelled",
    )
    if exclude_receipt_id is not None:
        base_q = base_q.filter(Receipt.id != exclude_receipt_id)

    if file_hash:
        match = base_q.filter(Receipt.file_hash == file_hash).first()
        if match:
            return {
                "is_duplicate": True,
                "reason": "Identical receipt file was already uploaded and confirmed.",
                "existing_receipt_id": match.id,
                "existing_date": str(match.transaction_date) if match.transaction_date else None,
                "existing_total": float(match.total_amount),
                "existing_merchant": match.merchant_name,
            }

    parsed_date = None
    if transaction_date:
        try:
            parsed_date = parse_tx_date(transaction_date)
        except Exception:
            parsed_date = None

    if receipt_number and receipt_number.strip():
        r_clean = receipt_number.strip()
        candidates = base_q.filter(Receipt.receipt_number == r_clean).all()
        m_norm = normalize_name(merchant_name)
        for cand in candidates:
            cand_m_norm = normalize_name(cand.merchant_name)
            if not m_norm or not cand_m_norm or m_norm == cand_m_norm or fuzz.ratio(m_norm, cand_m_norm) >= 85:
                return {
                    "is_duplicate": True,
                    "reason": f"Receipt #{r_clean} from '{cand.merchant_name or 'same merchant'}' already exists.",
                    "existing_receipt_id": cand.id,
                    "existing_date": str(cand.transaction_date) if cand.transaction_date else None,
                    "existing_total": float(cand.total_amount),
                    "existing_merchant": cand.merchant_name,
                }

    if total_amount is not None and total_amount > 0 and parsed_date is not None and merchant_name:
        sig = compute_dedup_signature(business_id, merchant_name, receipt_number, parsed_date, total_amount)
        match = base_q.filter(Receipt.dedup_signature == sig).first()
        if match:
            return {
                "is_duplicate": True,
                "reason": "A receipt with identical merchant, date, and total amount already exists.",
                "existing_receipt_id": match.id,
                "existing_date": str(match.transaction_date) if match.transaction_date else None,
                "existing_total": float(match.total_amount),
                "existing_merchant": match.merchant_name,
            }

    return {"is_duplicate": False}


def _get_or_create_merchant(db: Session, business_id: int, merchant_name: Optional[str]) -> Optional[Merchant]:
    if not merchant_name or not merchant_name.strip():
        return None
    clean_name = merchant_name.strip()
    norm = normalize_name(clean_name)
    if not norm:
        return None
    existing = db.query(Merchant).filter(
        Merchant.business_id == business_id,
        Merchant.normalized_name == norm,
    ).first()
    if existing:
        return existing
    m = Merchant(business_id=business_id, name=clean_name, normalized_name=norm)
    db.add(m)
    db.flush()
    return m


def _match_or_create_product(
    db: Session,
    business_id: int,
    product_id: Optional[int],
    product_name: str,
    category: Optional[str],
    unit_price: float,
    tx_type: str,
    auto_create: bool,
) -> Optional[Product]:
    if product_id:
        p = db.query(Product).filter(
            Product.id == product_id, Product.business_id == business_id
        ).first()
        if p:
            return p

    target_norm = normalize_name(product_name)
    if not target_norm:
        return None

    products = db.query(Product).filter(Product.business_id == business_id).all()
    for p in products:
        if normalize_name(p.name) == target_norm:
            return p

    best_prod = None
    best_score = 0.0
    for p in products:
        score = fuzz.token_sort_ratio(target_norm, normalize_name(p.name))
        if score > best_score:
            best_score = score
            best_prod = p
    if best_prod is not None and best_score >= 88.0:
        return best_prod

    if not auto_create:
        return None

    new_prod = Product(
        business_id=business_id,
        name=product_name.strip()[:200],
        category=category,
        unit="piece",
        selling_price=unit_price if tx_type == "sale" and unit_price > 0 else None,
        cost_price=unit_price if tx_type == "purchase" and unit_price > 0 else None,
        current_stock=0.0,
        reorder_level=5.0,
        inferred_stock_delta=0.0,
    )
    db.add(new_prod)
    db.flush()
    return new_prod


def apply_stock_movement(
    db: Session,
    business_id: int,
    product: Product,
    movement_type: str,
    quantity_delta: float,
    stock_source: str,
    reference_type: str,
    reference_id: int,
    notes: Optional[str] = None,
) -> InventoryMovement:
    """Adjust product stock and record an immutable InventoryMovement entry."""
    prev_stock = float(product.current_stock or 0.0)
    new_stock = round(max(0.0, prev_stock + quantity_delta), 3)
    product.current_stock = new_stock

    if stock_source == "receipt_inferred":
        product.inferred_stock_delta = round(float(product.inferred_stock_delta or 0.0) + quantity_delta, 3)
    elif stock_source == "manual_verified":
        product.verified_stock = new_stock
        product.last_verified_at = _utc_now()
        product.inferred_stock_delta = 0.0

    mv = InventoryMovement(
        business_id=business_id,
        product_id=product.id,
        movement_type=movement_type,
        quantity_change=round(quantity_delta, 3),
        previous_stock=round(prev_stock, 3),
        new_stock=new_stock,
        stock_source=stock_source,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
    )
    db.add(mv)
    return mv


def _apply_receipt_items_and_ledger(
    db: Session,
    receipt: Receipt,
    items_input: List[Any],
    tx_date: date,
    tx_type: str,
    auto_create_products: bool,
    update_inventory: bool,
):
    """Create ReceiptItem, Transaction, and InventoryMovement rows for a receipt."""
    if not items_input:
        # Create a single summary transaction so analytics still captures the receipt
        tx = Transaction(
            business_id=receipt.business_id,
            receipt_id=receipt.id,
            date=tx_date,
            type=tx_type,
            quantity=1.0,
            unit_price=float(receipt.total_amount),
            total_amount=float(receipt.total_amount),
            product_name=receipt.merchant_name or "Receipt Summary",
            category="General",
            description=f"Receipt #{receipt.receipt_number or receipt.id} ({receipt.merchant_name or 'Unknown'})",
            source="ocr",
        )
        db.add(tx)
        return

    for item in items_input:
        qty = float(item.quantity or 1.0)
        unit_price = float(item.unit_price or 0.0)
        line_total = float(item.total_price) if item.total_price is not None else round(qty * unit_price, 2)
        if unit_price == 0.0 and line_total > 0 and qty > 0:
            unit_price = round(line_total / qty, 2)

        product = _match_or_create_product(
            db=db,
            business_id=receipt.business_id,
            product_id=getattr(item, "product_id", None),
            product_name=item.product_name,
            category=item.category,
            unit_price=unit_price,
            tx_type=tx_type,
            auto_create=auto_create_products,
        )

        r_item = ReceiptItem(
            receipt_id=receipt.id,
            product_id=product.id if product else None,
            product_name=item.product_name.strip(),
            category=item.category or (product.category if product else None),
            quantity=qty,
            unit_price=Decimal(f"{unit_price:.2f}"),
            total_price=Decimal(f"{line_total:.2f}"),
            confidence=float(getattr(item, "confidence", 100.0) or 100.0),
            uncertain=bool(getattr(item, "uncertain", False)),
        )
        db.add(r_item)
        db.flush()

        tx = Transaction(
            business_id=receipt.business_id,
            product_id=product.id if product else None,
            receipt_id=receipt.id,
            receipt_item_id=r_item.id,
            date=tx_date,
            type=tx_type,
            quantity=qty,
            unit_price=unit_price,
            total_amount=line_total,
            product_name=r_item.product_name,
            category=r_item.category,
            description=f"Receipt #{receipt.receipt_number or receipt.id} — {receipt.merchant_name or 'Merchant'}",
            source="ocr",
        )
        db.add(tx)

        if update_inventory and product is not None:
            delta = -qty if tx_type == "sale" else qty
            mv_type = "sale_receipt" if tx_type == "sale" else "purchase"
            apply_stock_movement(
                db=db,
                business_id=receipt.business_id,
                product=product,
                movement_type=mv_type,
                quantity_delta=delta,
                stock_source="receipt_inferred",
                reference_type="receipt",
                reference_id=receipt.id,
                notes=f"Auto-updated from confirmed receipt #{receipt.id}",
            )


def _reverse_receipt_inventory(db: Session, receipt_id: int, business_id: int):
    """Reverse all inventory movements previously triggered by a receipt."""
    movements = db.query(InventoryMovement).filter(
        InventoryMovement.business_id == business_id,
        InventoryMovement.reference_type == "receipt",
        InventoryMovement.reference_id == receipt_id,
    ).all()
    for mv in movements:
        if mv.movement_type == "reversal":
            continue
        prod = db.query(Product).filter(Product.id == mv.product_id).first()
        if prod:
            apply_stock_movement(
                db=db,
                business_id=business_id,
                product=prod,
                movement_type="reversal",
                quantity_delta=-float(mv.quantity_change),
                stock_source="receipt_inferred",
                reference_type="receipt_reversal",
                reference_id=receipt_id,
                notes=f"Reversed stock from receipt #{receipt_id}",
            )


def confirm_receipt(
    db: Session,
    business_id: int,
    user_id: int,
    payload: ReceiptConfirmRequest,
) -> Receipt:
    """Confirm and persist a user-validated receipt atomically."""
    if not payload.allow_duplicate:
        dup = check_duplicate_receipt(
            db=db,
            business_id=business_id,
            file_hash=payload.file_hash,
            merchant_name=payload.merchant_name,
            receipt_number=payload.receipt_number,
            transaction_date=payload.transaction_date,
            total_amount=payload.total_amount,
        )
        if dup["is_duplicate"]:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "message": dup["reason"],
                    "duplicate_info": dup,
                },
            )

    tx_date = parse_tx_date(payload.transaction_date)

    # Recompute subtotal from items if missing
    items_sum = round(
        sum(
            float(i.total_price if i.total_price is not None else round(i.quantity * i.unit_price, 2))
            for i in payload.items
        ),
        2,
    )
    subtotal = payload.subtotal if payload.subtotal > 0 else items_sum
    tax = max(0.0, float(payload.tax or 0.0))
    discount = max(0.0, float(payload.discount or 0.0))
    total_amount = float(payload.total_amount)
    if total_amount == 0.0 and (subtotal > 0 or tax > 0):
        total_amount = round(max(0.0, subtotal + tax - discount), 2)

    if total_amount <= 0 and not payload.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Receipt must have either a positive total_amount or at least one line item.",
        )

    dedup_sig = compute_dedup_signature(
        business_id, payload.merchant_name, payload.receipt_number, tx_date, total_amount
    )

    try:
        merchant = _get_or_create_merchant(db, business_id, payload.merchant_name)

        receipt = Receipt(
            business_id=business_id,
            merchant_id=merchant.id if merchant else None,
            user_id=user_id,
            merchant_name=(payload.merchant_name or "").strip() or None,
            receipt_number=(payload.receipt_number or "").strip() or None,
            transaction_date=tx_date,
            transaction_time=payload.transaction_time,
            transaction_type=payload.transaction_type,
            currency=(payload.currency or "INR").upper(),
            subtotal=Decimal(f"{subtotal:.2f}"),
            tax=Decimal(f"{tax:.2f}"),
            discount=Decimal(f"{discount:.2f}"),
            total_amount=Decimal(f"{total_amount:.2f}"),
            payment_method=payload.payment_method,
            raw_ocr_text=payload.raw_ocr_text or "",
            overall_confidence=float(payload.overall_confidence or 0.0),
            ocr_engine=payload.ocr_engine or "manual",
            file_hash=payload.file_hash,
            dedup_signature=dedup_sig,
            status="confirmed",
            needs_review=False,
            confirmed_at=_utc_now(),
        )
        db.add(receipt)
        db.flush()

        stored_rel_path = finalize_pending_upload(payload.upload_id, receipt.id)
        if stored_rel_path:
            receipt.image_path = stored_rel_path

        _apply_receipt_items_and_ledger(
            db=db,
            receipt=receipt,
            items_input=payload.items,
            tx_date=tx_date,
            tx_type=payload.transaction_type,
            auto_create_products=payload.auto_create_products,
            update_inventory=payload.update_inventory,
        )

        db.commit()
        db.refresh(receipt)
        return receipt
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        logger.exception("Failed to confirm receipt")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to save receipt to database: {e}",
        )


def update_receipt(
    db: Session,
    business_id: int,
    receipt_id: int,
    payload: ReceiptConfirmRequest,
) -> Receipt:
    """Update a confirmed receipt and atomically reconcile its items, transactions, and stock."""
    receipt = db.query(Receipt).filter(
        Receipt.id == receipt_id, Receipt.business_id == business_id
    ).first()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")

    tx_date = parse_tx_date(payload.transaction_date)
    items_sum = round(
        sum(
            float(i.total_price if i.total_price is not None else round(i.quantity * i.unit_price, 2))
            for i in payload.items
        ),
        2,
    )
    subtotal = payload.subtotal if payload.subtotal > 0 else items_sum
    tax = max(0.0, float(payload.tax or 0.0))
    discount = max(0.0, float(payload.discount or 0.0))
    total_amount = float(payload.total_amount)
    if total_amount == 0.0 and (subtotal > 0 or tax > 0):
        total_amount = round(max(0.0, subtotal + tax - discount), 2)

    try:
        # Reverse prior inventory changes and delete prior items & transactions
        _reverse_receipt_inventory(db, receipt.id, business_id)
        db.query(Transaction).filter(Transaction.receipt_id == receipt.id).delete()
        db.query(ReceiptItem).filter(ReceiptItem.receipt_id == receipt.id).delete()
        db.flush()

        merchant = _get_or_create_merchant(db, business_id, payload.merchant_name)
        receipt.merchant_id = merchant.id if merchant else None
        receipt.merchant_name = (payload.merchant_name or "").strip() or None
        receipt.receipt_number = (payload.receipt_number or "").strip() or None
        receipt.transaction_date = tx_date
        receipt.transaction_time = payload.transaction_time
        receipt.transaction_type = payload.transaction_type
        receipt.currency = (payload.currency or "INR").upper()
        receipt.subtotal = Decimal(f"{subtotal:.2f}")
        receipt.tax = Decimal(f"{tax:.2f}")
        receipt.discount = Decimal(f"{discount:.2f}")
        receipt.total_amount = Decimal(f"{total_amount:.2f}")
        receipt.payment_method = payload.payment_method
        receipt.dedup_signature = compute_dedup_signature(
            business_id, payload.merchant_name, payload.receipt_number, tx_date, total_amount
        )

        _apply_receipt_items_and_ledger(
            db=db,
            receipt=receipt,
            items_input=payload.items,
            tx_date=tx_date,
            tx_type=payload.transaction_type,
            auto_create_products=payload.auto_create_products,
            update_inventory=payload.update_inventory,
        )

        db.commit()
        db.refresh(receipt)
        return receipt
    except Exception as e:
        db.rollback()
        logger.exception("Failed to update receipt %s", receipt_id)
        raise HTTPException(status_code=500, detail=f"Failed to update receipt: {e}")


def delete_receipt(db: Session, business_id: int, receipt_id: int) -> Dict[str, Any]:
    """Delete a receipt, reverse its stock adjustments, remove linked transactions, and log deletion."""
    receipt = db.query(Receipt).filter(
        Receipt.id == receipt_id, Receipt.business_id == business_id
    ).first()
    if not receipt:
        raise HTTPException(status_code=404, detail="Receipt not found")

    image_path = receipt.image_path
    is_hw = bool(
        getattr(receipt, "is_handwritten", False)
        or "handwritten" in (receipt.ocr_engine or "").lower()
    )
    source_type = "handwritten_receipt" if is_hw else "printed_receipt"
    source_label = "Handwritten Record" if is_hw else "Printed Receipt"
    title = f"{receipt.receipt_number or f'Receipt #{receipt.id}'} · {receipt.merchant_name or 'Unknown Merchant'}"
    amount = float(receipt.total_amount or 0.0)

    try:
        # 1. Remove linked transactions first (both by receipt_id and receipt_item_id) to avoid FK violations in PostgreSQL
        item_ids = [
            row[0]
            for row in db.query(ReceiptItem.id).filter(ReceiptItem.receipt_id == receipt.id).all()
        ]
        removed_tx_count = int(
            db.query(Transaction)
            .filter(Transaction.business_id == business_id, Transaction.receipt_id == receipt.id)
            .delete(synchronize_session=False)
            or 0
        )
        if item_ids:
            db.query(Transaction).filter(
                Transaction.business_id == business_id,
                Transaction.receipt_item_id.in_(item_ids),
            ).update({"receipt_item_id": None}, synchronize_session=False)
            db.query(ReceiptItem).filter(ReceiptItem.receipt_id == receipt.id).delete(synchronize_session=False)

        # 2. Reverse inventory movements created by this receipt
        _reverse_receipt_inventory(db, receipt.id, business_id)

        # 3. Delete the receipt row itself cleanly without conflicting ORM cascades
        db.query(Receipt).filter(Receipt.id == receipt.id, Receipt.business_id == business_id).delete(
            synchronize_session=False
        )

        # 4. Record deletion log so Dashboard reflects the removal
        db.add(
            DeletionLog(
                business_id=business_id,
                source_type=source_type,
                source_label=source_label,
                reference_id=receipt_id,
                title=title[:255],
                amount=amount,
                removed_transactions_count=removed_tx_count,
                details=f"Removed {removed_tx_count} linked transaction(s) and reversed stock adjustments.",
            )
        )
        db.commit()
    except Exception as e:
        db.rollback()
        logger.exception("Failed to delete receipt %s", receipt_id)
        raise HTTPException(status_code=500, detail=f"Failed to delete receipt: {e}")

    if image_path:
        abs_img = os.path.join(BASE_DIR, image_path)
        if os.path.isfile(abs_img):
            try:
                os.unlink(abs_img)
            except Exception:
                pass

    return {
        "message": "Receipt deleted, linked transactions removed, and inventory reversed",
        "id": receipt_id,
        "removed_transactions": removed_tx_count,
        "source_type": source_type,
    }
