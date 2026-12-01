"""
Inventory Routes
Canonical inventory endpoints for stock levels, low-stock & stock-out alerts,
manual stock-in/out & physical audits, and movement history.
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Product, InventoryMovement, User
from schemas import ProductOut, StockAdjustmentRequest, InventoryMovementOut
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services import analytics as svc_analytics
from services.receipt_service import apply_stock_movement

router = APIRouter(prefix="/inventory", tags=["inventory"])


def _serialize_movements(rows: List[InventoryMovement]) -> List[dict]:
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


@router.get("")
def get_inventory(
    business_id: Optional[int] = Query(None),
    category: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Return full inventory product list + summary counts."""
    biz = resolve_user_business(business_id, current_user, db)
    q = db.query(Product).filter(Product.business_id == biz.id)
    if category:
        q = q.filter(Product.category == category)
    products = q.order_by(Product.name.asc()).all()
    overview = svc_analytics.get_inventory_overview(db, biz.id)
    return {
        "overview": overview,
        "items": [ProductOut.model_validate(p).model_dump() for p in products],
    }


@router.get("/low-stock")
def get_low_stock_alerts(
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """Return low-stock items and products nearing stock-out based on sales velocity."""
    biz = resolve_user_business(business_id, current_user, db)
    return {
        "low_stock": svc_analytics.get_low_stock(db, biz.id),
        "nearing_stockout": svc_analytics.get_nearing_stockout(db, biz.id),
    }


@router.get("/movements", response_model=List[InventoryMovementOut])
def list_inventory_movements(
    business_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    rows = (
        db.query(InventoryMovement)
        .filter(InventoryMovement.business_id == biz.id)
        .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
        .limit(limit)
        .all()
    )
    return _serialize_movements(rows)


@router.get("/{product_id}/movements", response_model=List[InventoryMovementOut])
def product_movements(
    product_id: int,
    business_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    prod = db.query(Product).filter(
        Product.id == product_id, Product.business_id == biz.id
    ).first()
    if not prod:
        raise HTTPException(status_code=404, detail="Product not found")
    rows = (
        db.query(InventoryMovement)
        .filter(
            InventoryMovement.business_id == biz.id,
            InventoryMovement.product_id == product_id,
        )
        .order_by(InventoryMovement.created_at.desc(), InventoryMovement.id.desc())
        .limit(limit)
        .all()
    )
    return _serialize_movements(rows)


@router.post("/{product_id}/adjust", response_model=ProductOut)
def adjust_product_stock(
    product_id: int,
    payload: StockAdjustmentRequest,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    """
    Perform manual stock-in, stock-out, adjustment, or physical stock verification.
    """
    biz = resolve_user_business(business_id, current_user, db)
    prod = db.query(Product).filter(
        Product.id == product_id, Product.business_id == biz.id
    ).first()
    if not prod:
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
        delta = payload.quantity - float(prod.current_stock or 0.0)
        source = "manual_verified"
    else:  # adjustment
        delta = payload.quantity
        source = "manual_entry"

    apply_stock_movement(
        db=db,
        business_id=biz.id,
        product=prod,
        movement_type=payload.movement_type,
        quantity_delta=delta,
        stock_source=source,
        reference_type="product",
        reference_id=prod.id,
        notes=payload.notes,
    )
    db.commit()
    db.refresh(prod)
    return prod
