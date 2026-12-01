"""
Purchase Management Routes
Records supplier/inventory purchases separately from operating expenses and sales,
updates inventory stock-in only after confirmation, and prevents duplicate stock updates.
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from database import get_db
from models import Product, Transaction, InventoryMovement, User
from schemas import PurchaseCreateRequest, TransactionOut
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services.receipt_service import apply_stock_movement, normalize_name

router = APIRouter(prefix="/purchases", tags=["purchases"])


@router.get("", response_model=List[TransactionOut])
def list_purchases(
    business_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    return (
        db.query(Transaction)
        .filter(Transaction.business_id == biz.id, Transaction.type == "purchase")
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.post("", response_model=dict)
def record_purchase(
    body: PurchaseCreateRequest,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """
    Record a confirmed product purchase, associate/create the product,
    prevent duplicate invoice double-counting, and increment inventory atomically.
    """
    biz = resolve_user_business(body.business_id or business_id, current_user, db)
    if not body.confirmed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Purchase must be confirmed before updating database and inventory.",
        )

    total = (
        round(float(body.total_amount), 2)
        if body.total_amount is not None
        else round(float(body.quantity) * float(body.unit_cost), 2)
    )
    if total < 0:
        raise HTTPException(status_code=400, detail="total_amount cannot be negative.")

    inv_tag = f"INV:{body.invoice_number.strip()}" if body.invoice_number and body.invoice_number.strip() else None

    # Duplicate check by invoice_number + product + date + total
    if not body.allow_duplicate and inv_tag:
        existing = (
            db.query(Transaction)
            .filter(
                Transaction.business_id == biz.id,
                Transaction.type == "purchase",
                Transaction.date == body.date,
                Transaction.description.ilike(f"%{inv_tag}%"),
                Transaction.product_name == body.product_name.strip(),
            )
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Duplicate purchase detected for {inv_tag} and '{body.product_name}' on {body.date}.",
            )

    # Resolve or create Product
    product: Optional[Product] = None
    if body.product_id is not None:
        product = db.query(Product).filter(
            Product.id == body.product_id, Product.business_id == biz.id
        ).first()
        if not product:
            raise HTTPException(status_code=404, detail="Selected product not found in this business.")
    else:
        target = normalize_name(body.product_name)
        for p in db.query(Product).filter(Product.business_id == biz.id).all():
            if normalize_name(p.name) == target:
                product = p
                break
        if product is None:
            product = Product(
                business_id=biz.id,
                name=body.product_name.strip()[:200],
                category=body.category,
                unit="unit",
                cost_price=round(float(body.unit_cost), 2),
                current_stock=0.0,
                reorder_level=5.0,
            )
            db.add(product)
            db.flush()

    desc_parts = []
    if inv_tag:
        desc_parts.append(inv_tag)
    if body.supplier_name:
        desc_parts.append(f"Supplier: {body.supplier_name.strip()}")
    if body.notes:
        desc_parts.append(body.notes.strip())
    description = " | ".join(desc_parts) if desc_parts else "Confirmed stock purchase"

    try:
        if body.unit_cost > 0:
            product.cost_price = round(float(body.unit_cost), 2)

        tx = Transaction(
            business_id=biz.id,
            product_id=product.id,
            date=body.date,
            type="purchase",
            quantity=float(body.quantity),
            unit_price=round(float(body.unit_cost), 2),
            total_amount=total,
            product_name=product.name,
            category=body.category or product.category,
            description=description,
            source="purchase",
        )
        db.add(tx)
        db.flush()

        mv = apply_stock_movement(
            db=db,
            business_id=biz.id,
            product=product,
            movement_type="purchase",
            quantity_delta=float(body.quantity),
            stock_source="manual_entry",
            reference_type="transaction",
            reference_id=tx.id,
            notes=description,
        )
        db.commit()
        db.refresh(tx)
        db.refresh(product)
        return {
            "message": "Purchase recorded and inventory updated.",
            "transaction": TransactionOut.model_validate(tx).model_dump(),
            "product_stock": product.current_stock,
            "movement_id": mv.id,
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to record purchase: {e}")


@router.delete("/{transaction_id}")
def delete_purchase(
    transaction_id: int,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    tx = db.query(Transaction).filter(
        Transaction.id == transaction_id,
        Transaction.business_id == biz.id,
        Transaction.type == "purchase",
    ).first()
    if not tx:
        raise HTTPException(status_code=404, detail="Purchase transaction not found")

    if tx.product_id and tx.quantity and float(tx.quantity) > 0:
        prod = db.query(Product).filter(Product.id == tx.product_id).first()
        if prod:
            apply_stock_movement(
                db=db,
                business_id=biz.id,
                product=prod,
                movement_type="reversal",
                quantity_delta=-float(tx.quantity),
                stock_source="manual_entry",
                reference_type="purchase_reversal",
                reference_id=tx.id,
                notes=f"Reversed stock from deleted purchase #{tx.id}",
            )
    db.delete(tx)
    db.commit()
    return {"message": "Purchase deleted and inventory reversed", "id": transaction_id}
