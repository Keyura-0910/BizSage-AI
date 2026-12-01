"""
Transactions routes — CRUD for sales and purchase transactions with stock sync.
"""
import os
import sys
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
from models import Business, Transaction, Product, User, DeletionLog
from schemas import TransactionCreate, TransactionOut
from routes.auth import get_current_user_dep
from services.receipt_service import apply_stock_movement, normalize_name

router = APIRouter(prefix="/businesses/{business_id}/transactions", tags=["transactions"])


def _check_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


def _find_linked_product(db: Session, business_id: int, product_id: Optional[int], product_name: Optional[str]) -> Optional[Product]:
    if product_id:
        p = db.query(Product).filter(Product.id == product_id, Product.business_id == business_id).first()
        if p:
            return p
    if product_name:
        target = normalize_name(product_name)
        for p in db.query(Product).filter(Product.business_id == business_id).all():
            if normalize_name(p.name) == target:
                return p
    return None


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    business_id: int,
    type: Optional[str] = Query(None, description="Filter by type: sale | purchase"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    q = db.query(Transaction).filter(Transaction.business_id == business_id)
    if type:
        q = q.filter(Transaction.type == type)
    return q.order_by(Transaction.date.desc(), Transaction.id.desc()).offset(offset).limit(limit).all()


@router.post("", response_model=TransactionOut)
def create_transaction(
    business_id: int,
    data: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    payload = data.model_dump()
    prod = _find_linked_product(db, business_id, payload.get("product_id"), payload.get("product_name"))
    if prod and not payload.get("product_id"):
        payload["product_id"] = prod.id
    if prod and not payload.get("category"):
        payload["category"] = prod.category

    t = Transaction(business_id=business_id, **payload)
    db.add(t)
    db.flush()

    if prod and payload.get("quantity") and float(payload["quantity"]) > 0:
        qty = float(payload["quantity"])
        delta = -qty if t.type == "sale" else qty
        mv_type = "sale_manual" if t.type == "sale" else "purchase"
        apply_stock_movement(
            db=db,
            business_id=business_id,
            product=prod,
            movement_type=mv_type,
            quantity_delta=delta,
            stock_source="manual_entry",
            reference_type="transaction",
            reference_id=t.id,
            notes=f"Manual {t.type} transaction #{t.id}",
        )

    db.commit()
    db.refresh(t)
    return t


@router.get("/{transaction_id}", response_model=TransactionOut)
def get_transaction(
    business_id: int,
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    t = db.query(Transaction).filter(
        Transaction.id == transaction_id, Transaction.business_id == business_id
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return t


@router.put("/{transaction_id}", response_model=TransactionOut)
def update_transaction(
    business_id: int,
    transaction_id: int,
    data: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    t = db.query(Transaction).filter(
        Transaction.id == transaction_id, Transaction.business_id == business_id
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transaction not found")
    for k, v in data.model_dump(exclude_unset=True).items():
        setattr(t, k, v)
    db.commit()
    db.refresh(t)
    return t


@router.delete("/{transaction_id}")
def delete_transaction(
    business_id: int,
    transaction_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    t = db.query(Transaction).filter(
        Transaction.id == transaction_id, Transaction.business_id == business_id
    ).first()
    if not t:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if t.product_id and t.quantity and float(t.quantity) > 0:
        prod = db.query(Product).filter(Product.id == t.product_id).first()
        if prod:
            qty = float(t.quantity)
            delta = qty if t.type == "sale" else -qty
            apply_stock_movement(
                db=db,
                business_id=business_id,
                product=prod,
                movement_type="reversal",
                quantity_delta=delta,
                stock_source="manual_entry",
                reference_type="transaction_reversal",
                reference_id=t.id,
                notes=f"Reversed stock from deleted transaction #{t.id}",
            )
    tx_id = t.id
    tx_type = t.type
    tx_title = t.product_name or t.description or f"{tx_type.title()} #{tx_id}"
    tx_amount = float(t.total_amount or 0.0)
    db.delete(t)
    db.add(
        DeletionLog(
            business_id=business_id,
            source_type="transaction",
            source_label="Transaction",
            reference_id=tx_id,
            title=str(tx_title)[:255],
            amount=tx_amount,
            removed_transactions_count=1,
            details=f"Deleted {tx_type} transaction #{tx_id}.",
        )
    )
    db.commit()
    return {"message": "Transaction deleted"}
