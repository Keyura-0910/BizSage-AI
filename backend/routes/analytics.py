"""
Analytics routes — dashboard KPIs, charts, trends, product performance, and canonical endpoints.
"""
import os
import sys
from datetime import date
from typing import Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import Business, User, DeletionLog
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services import analytics as svc

router = APIRouter(prefix="/businesses/{business_id}/analytics", tags=["analytics"])
canonical_router = APIRouter(prefix="/analytics", tags=["analytics"])


def _check_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


def _build_dashboard_payload(
    db: Session,
    business_id: int,
    period_days: int,
    start_date: Optional[date],
    end_date: Optional[date],
):
    series_days = max(period_days, 90)
    return {
        "summary": svc.get_summary(db, business_id, period_days, start_date, end_date),
        "top_products": svc.get_top_products(db, business_id, period_days, limit=10, start_date=start_date, end_date=end_date),
        "least_selling_products": svc.get_least_selling_products(db, business_id, period_days, limit=10, start_date=start_date, end_date=end_date),
        "revenue_by_product": svc.get_revenue_by_product(db, business_id, period_days, start_date=start_date, end_date=end_date),
        "low_stock": svc.get_low_stock(db, business_id),
        "nearing_stockout": svc.get_nearing_stockout(db, business_id),
        "inventory_overview": svc.get_inventory_overview(db, business_id),
        "daily_sales": svc.get_daily_sales(db, business_id, series_days, start_date, end_date),
        "weekly_sales": svc.get_weekly_sales(db, business_id, series_days, start_date, end_date),
        "monthly_sales": svc.get_monthly_sales(db, business_id, max(period_days, 365), start_date, end_date),
        "daily_expenses": svc.get_daily_expenses(db, business_id, series_days, start_date, end_date),
        "sales_by_category": svc.get_sales_by_category(db, business_id, period_days, start_date, end_date),
        "expense_by_category": svc.get_expense_by_category(db, business_id, period_days, start_date, end_date),
        "recent_deletions": svc.get_recent_deletions(db, business_id, limit=10),
    }


# ── Business-scoped Analytics Routes ──

@router.get("/summary")
def get_summary(
    business_id: int,
    period_days: int = Query(30, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_summary(db, business_id, period_days, start_date, end_date)


@router.get("/top-products")
def top_products(
    business_id: int,
    period_days: int = Query(30, ge=1, le=3650),
    limit: int = Query(10, ge=1, le=50),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_top_products(db, business_id, period_days, limit, start_date, end_date)


@router.get("/least-selling")
def least_selling(
    business_id: int,
    period_days: int = Query(30, ge=1, le=3650),
    limit: int = Query(10, ge=1, le=50),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_least_selling_products(db, business_id, period_days, limit, start_date, end_date)


@router.get("/low-stock")
def low_stock(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_low_stock(db, business_id)


@router.get("/nearing-stockout")
def nearing_stockout(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_nearing_stockout(db, business_id)


@router.get("/slow-products")
def slow_products(
    business_id: int,
    period_days: int = Query(30, ge=1, le=3650),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_slow_products(db, business_id, period_days)


@router.get("/daily-sales")
def daily_sales(
    business_id: int,
    days: int = Query(90, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_daily_sales(db, business_id, days, start_date, end_date)


@router.get("/daily-expenses")
def daily_expenses(
    business_id: int,
    days: int = Query(90, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_daily_expenses(db, business_id, days, start_date, end_date)


@router.get("/sales-by-category")
def sales_by_category(
    business_id: int,
    period_days: int = Query(30, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_sales_by_category(db, business_id, period_days, start_date, end_date)


@router.get("/expense-by-category")
def expense_by_category(
    business_id: int,
    period_days: int = Query(30, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return svc.get_expense_by_category(db, business_id, period_days, start_date, end_date)


@router.get("/dashboard")
def full_dashboard(
    business_id: int,
    period_days: int = Query(30, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    return _build_dashboard_payload(db, business_id, period_days, start_date, end_date)


# ── Canonical /api/analytics/* Routes ──

@canonical_router.get("/overview")
def analytics_overview(
    business_id: Optional[int] = Query(None),
    period_days: int = Query(30, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    return _build_dashboard_payload(db, biz.id, period_days, start_date, end_date)


@canonical_router.get("/sales")
def analytics_sales(
    business_id: Optional[int] = Query(None),
    period_days: int = Query(90, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    return {
        "summary": svc.get_summary(db, biz.id, period_days, start_date, end_date),
        "daily": svc.get_daily_sales(db, biz.id, period_days, start_date, end_date),
        "weekly": svc.get_weekly_sales(db, biz.id, period_days, start_date, end_date),
        "monthly": svc.get_monthly_sales(db, biz.id, max(period_days, 365), start_date, end_date),
        "by_category": svc.get_sales_by_category(db, biz.id, period_days, start_date, end_date),
    }


@canonical_router.get("/products")
def analytics_products(
    business_id: Optional[int] = Query(None),
    period_days: int = Query(30, ge=1, le=3650),
    start_date: Optional[date] = Query(None),
    end_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    return {
        "top_products": svc.get_top_products(db, biz.id, period_days, limit=10, start_date=start_date, end_date=end_date),
        "least_selling": svc.get_least_selling_products(db, biz.id, period_days, limit=10, start_date=start_date, end_date=end_date),
        "revenue_by_product": svc.get_revenue_by_product(db, biz.id, period_days, start_date=start_date, end_date=end_date),
        "slow_products": svc.get_slow_products(db, biz.id, period_days, start_date, end_date),
    }


@router.delete("/deletions")
def clear_recent_deletions(
    business_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    _check_biz(business_id, current_user, db)
    db.query(DeletionLog).filter(DeletionLog.business_id == business_id).delete(synchronize_session=False)
    db.commit()
    return {"message": "Deletion history cleared"}
