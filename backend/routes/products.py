"""
Products routes — CRUD for products & business-scoped inventory movements.
"""
import os
import sys
from typing import Optional, List
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
from models import Business, Product, InventoryMovement, User
from schemas import ProductCreate, ProductOut, ProductUpdate, StockAdjustmentRequest, InventoryMovementOut
from routes.auth import get_current_user_dep
from services.receipt_service import apply_stock_movement

router = APIRouter(prefix="/businesses/{business_id}/products", tags=["products"])


def _check_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


@router.get("", response_model=list[ProductOut])
def list_products(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return db.query(Product).filter(Product.business_id == business_id).order_by(Product.name.asc()).all()


@router.post("", response_model=ProductOut)
def create_product(
    business_id: int,
    data: ProductCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    payload = data.model_dump()
    if payload.get("verified_stock") is None and payload.get("current_stock", 0) > 0:
        payload["verified_stock"] = payload["current_stock"]
        payload["last_verified_at"] = datetime.now(timezone.utc).replace(tzinfo=None)
    p = Product(business_id=business_id, **payload)
    db.add(p)
    db.flush()
    if p.current_stock and p.current_stock > 0:
        db.add(InventoryMovement(
            business_id=business_id,
            product_id=p.id,
            movement_type="stock_in",
            quantity_change=p.current_stock,
            previous_stock=0.0,
            new_stock=p.current_stock,
            stock_source="manual_verified",
            reference_type="product",
            reference_id=p.id,
            notes="Initial stock on product creation",
        ))
    db.commit()
    db.refresh(p)
    return p


@router.get("/movements/all", response_model=List[InventoryMovementOut])
def list_all_movements(
    business_id: int,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    rows = (
        db.query(InventoryMovement)
        .filter(InventoryMovement.business_id == business_id)
        .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": m.id,
            "business_id": m.business_id,
            "product_id": m.product_id,
            "product_name": m.product.name if m.product else None,
            "movement_type": m.movement_type,
            "quantity_change": m.quantity_change,
            "previous_stock": m.previous_stock,
            "new_stock": m.new_stock,
            "stock_source": m.stock_source,
            "reference_type": m.reference_type,
            "reference_id": m.reference_id,
            "notes": m.notes,
            "created_at": m.created_at,
        }
        for m in rows
    ]


@router.get("/{product_id}", response_model=ProductOut)
def get_product(
    business_id: int,
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    p = db.query(Product).filter(Product.id == product_id, Product.business_id == business_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    return p


@router.put("/{product_id}", response_model=ProductOut)
def update_product(
    business_id: int,
    product_id: int,
    data: ProductUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    p = db.query(Product).filter(Product.id == product_id, Product.business_id == business_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    prev_stock = float(p.current_stock or 0.0)
    updates = data.model_dump(exclude_unset=True)
    for k, v in updates.items():
        setattr(p, k, v)
    if "current_stock" in updates and updates["current_stock"] is not None:
        new_stock = float(updates["current_stock"])
        if abs(new_stock - prev_stock) > 1e-6:
            db.add(InventoryMovement(
                business_id=business_id,
                product_id=p.id,
                movement_type="adjustment",
                quantity_change=round(new_stock - prev_stock, 3),
                previous_stock=prev_stock,
                new_stock=new_stock,
                stock_source="manual_entry",
                reference_type="product",
                reference_id=p.id,
                notes="Updated via product edit",
            ))
    db.commit()
    db.refresh(p)
    return p


@router.post("/{product_id}/adjust", response_model=ProductOut)
def adjust_stock(
    business_id: int,
    product_id: int,
    payload: StockAdjustmentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    p = db.query(Product).filter(Product.id == product_id, Product.business_id == business_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")

    if payload.movement_type == "stock_in":
        if payload.quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity for stock_in must be positive")
        delta = payload.quantity
        source = "manual_entry"
    elif payload.movement_type == "stock_out":
        if payload.quantity <= 0:
            raise HTTPException(status_code=400, detail="Quantity for stock_out must be positive")
        delta = -payload.quantity
        source = "manual_entry"
    elif payload.movement_type == "physical_audit":
        if payload.quantity < 0:
            raise HTTPException(status_code=400, detail="Verified physical stock cannot be negative")
        delta = payload.quantity - float(p.current_stock or 0.0)
        source = "manual_verified"
    else:
        delta = payload.quantity
        source = "manual_entry"

    apply_stock_movement(
        db=db,
        business_id=business_id,
        product=p,
        movement_type=payload.movement_type,
        quantity_delta=delta,
        stock_source=source,
        reference_type="product",
        reference_id=p.id,
        notes=payload.notes,
    )
    db.commit()
    db.refresh(p)
    return p


@router.delete("/{product_id}")
def delete_product(
    business_id: int,
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    p = db.query(Product).filter(Product.id == product_id, Product.business_id == business_id).first()
    if not p:
        raise HTTPException(status_code=404, detail="Product not found")
    db.delete(p)
    db.commit()
    return {"message": "Product deleted"}
