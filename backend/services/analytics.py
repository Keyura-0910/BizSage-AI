"""
Analytics Engine — all numerical metrics are computed deterministically here.
The LLM receives the output of this module, never raw SQL queries.
"""
from datetime import date, timedelta
from typing import Optional, List, Dict, Any, Tuple
from collections import defaultdict
from sqlalchemy.orm import Session
from sqlalchemy import func

from models import Transaction, Expense, Product, Receipt, DeletionLog


# ─────────────────── Helpers ───────────────────

def _resolve_bounds(
    period_days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> Tuple[date, date, date, date, str]:
    today = date.today()
    curr_end = end_date or today
    if start_date:
        curr_start = start_date
        span = max(1, (curr_end - curr_start).days + 1)
        label = f"{curr_start.isoformat()} to {curr_end.isoformat()}"
    else:
        span = max(1, period_days)
        curr_start = curr_end - timedelta(days=span)
        label = f"Last {period_days} days"

    prev_end = curr_start - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span - 1)
    return curr_start, curr_end, prev_start, prev_end, label


def _safe_growth(current: float, previous: float) -> Optional[float]:
    if previous == 0:
        return None
    return round((current - previous) / previous * 100.0, 2)


# ─────────────────── Core Summary ───────────────────

def get_summary(
    db: Session,
    business_id: int,
    period_days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> dict:
    curr_start, curr_end, prev_start, prev_end, label = _resolve_bounds(
        period_days, start_date, end_date
    )

    curr_sales = (
        db.query(func.sum(Transaction.total_amount))
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
        )
        .scalar()
    ) or 0.0

    prev_sales = (
        db.query(func.sum(Transaction.total_amount))
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= prev_start,
            Transaction.date <= prev_end,
        )
        .scalar()
    ) or 0.0

    curr_expenses = (
        db.query(func.sum(Expense.amount))
        .filter(
            Expense.business_id == business_id,
            Expense.date >= curr_start,
            Expense.date <= curr_end,
        )
        .scalar()
    ) or 0.0

    prev_expenses = (
        db.query(func.sum(Expense.amount))
        .filter(
            Expense.business_id == business_id,
            Expense.date >= prev_start,
            Expense.date <= prev_end,
        )
        .scalar()
    ) or 0.0

    num_sales = (
        db.query(func.count(Transaction.id))
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
        )
        .scalar()
    ) or 0

    total_products_sold = (
        db.query(func.sum(func.coalesce(Transaction.quantity, 1.0)))
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
        )
        .scalar()
    ) or 0.0

    receipts_count = (
        db.query(func.count(Receipt.id))
        .filter(
            Receipt.business_id == business_id,
            Receipt.status == "confirmed",
            Receipt.transaction_date >= curr_start,
            Receipt.transaction_date <= curr_end,
        )
        .scalar()
    ) or 0

    avg_transaction = curr_sales / num_sales if num_sales > 0 else 0.0

    cogs = (
        db.query(func.sum(Transaction.total_amount))
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "purchase",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
        )
        .scalar()
    ) or 0.0

    has_cost_data = cogs > 0
    estimated_profit = (curr_sales - curr_expenses - cogs) if has_cost_data else (curr_sales - curr_expenses)
    profit_is_estimate = not has_cost_data

    return {
        "total_revenue": round(float(curr_sales), 2),
        "total_expenses": round(float(curr_expenses), 2),
        "estimated_cogs": round(float(cogs), 2),
        "estimated_profit": round(float(estimated_profit), 2),
        "profit_is_estimate": profit_is_estimate,
        "num_transactions": int(num_sales),
        "total_products_sold": round(float(total_products_sold), 2),
        "receipts_count": int(receipts_count),
        "avg_transaction_value": round(float(avg_transaction), 2),
        "sales_growth_pct": _safe_growth(float(curr_sales), float(prev_sales)),
        "expense_growth_pct": _safe_growth(float(curr_expenses), float(prev_expenses)),
        "period_label": label,
        "period_start": str(curr_start),
        "period_end": str(curr_end),
        "prev_revenue": round(float(prev_sales), 2),
        "prev_expenses": round(float(prev_expenses), 2),
    }


# ─────────────────── Product Performance ───────────────────

def get_revenue_by_product(
    db: Session,
    business_id: int,
    period_days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    curr_start, curr_end, _, _, _ = _resolve_bounds(period_days, start_date, end_date)
    rows = (
        db.query(
            Transaction.product_name,
            func.max(Transaction.category).label("category"),
            func.sum(func.coalesce(Transaction.quantity, 1.0)).label("total_qty"),
            func.sum(Transaction.total_amount).label("total_rev"),
            func.count(Transaction.id).label("tx_count"),
        )
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
            Transaction.product_name.isnot(None),
        )
        .group_by(Transaction.product_name)
        .order_by(func.sum(Transaction.total_amount).desc())
        .limit(limit)
        .all()
    )
    total_rev_sum = sum(float(r.total_rev or 0) for r in rows) or 1.0
    return [
        {
            "product_name": r.product_name,
            "category": r.category or "Uncategorized",
            "total_quantity": round(float(r.total_qty or 0), 2),
            "total_revenue": round(float(r.total_rev or 0), 2),
            "transaction_count": int(r.tx_count or 0),
            "revenue_share_pct": round(float(r.total_rev or 0) / total_rev_sum * 100.0, 1),
        }
        for r in rows
    ]


def get_top_products(
    db: Session,
    business_id: int,
    period_days: int = 30,
    limit: int = 5,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    return get_revenue_by_product(db, business_id, period_days, start_date, end_date, limit=limit)


def get_least_selling_products(
    db: Session,
    business_id: int,
    period_days: int = 30,
    limit: int = 10,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    """
    Return products sorted from lowest units sold / revenue (including zero-sale catalog products).
    """
    curr_start, curr_end, _, _, _ = _resolve_bounds(period_days, start_date, end_date)
    sales_rows = (
        db.query(
            Transaction.product_name,
            func.sum(func.coalesce(Transaction.quantity, 1.0)).label("total_qty"),
            func.sum(Transaction.total_amount).label("total_rev"),
        )
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
            Transaction.product_name.isnot(None),
        )
        .group_by(Transaction.product_name)
        .all()
    )
    sales_map = {
        r.product_name.lower(): {
            "product_name": r.product_name,
            "total_quantity": round(float(r.total_qty or 0), 2),
            "total_revenue": round(float(r.total_rev or 0), 2),
        }
        for r in sales_rows
    }

    catalog = db.query(Product).filter(Product.business_id == business_id).all()
    combined: Dict[str, Dict[str, Any]] = {}
    for p in catalog:
        key = p.name.lower()
        if key in sales_map:
            entry = dict(sales_map[key])
            entry["category"] = p.category or "Uncategorized"
            entry["current_stock"] = round(float(p.current_stock or 0), 2)
        else:
            entry = {
                "product_name": p.name,
                "category": p.category or "Uncategorized",
                "total_quantity": 0.0,
                "total_revenue": 0.0,
                "current_stock": round(float(p.current_stock or 0), 2),
            }
        combined[key] = entry

    for key, val in sales_map.items():
        if key not in combined:
            combined[key] = {**val, "category": "Uncategorized", "current_stock": None}

    sorted_items = sorted(
        combined.values(),
        key=lambda x: (x["total_quantity"], x["total_revenue"], x["product_name"]),
    )
    return sorted_items[:limit]


def get_slow_products(
    db: Session,
    business_id: int,
    period_days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[str]:
    curr_start, curr_end, _, _, _ = _resolve_bounds(period_days, start_date, end_date)
    all_products = db.query(Product).filter(Product.business_id == business_id).all()
    sold_names = {
        r[0].lower()
        for r in db.query(Transaction.product_name)
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
            Transaction.product_name.isnot(None),
        )
        .distinct()
        .all()
        if r[0]
    }
    return [p.name for p in all_products if p.name.lower() not in sold_names]


# ─────────────────── Inventory & Stock-Out Alerts ───────────────────

def get_low_stock(db: Session, business_id: int) -> List[Dict[str, Any]]:
    products = (
        db.query(Product)
        .filter(
            Product.business_id == business_id,
            Product.reorder_level > 0,
            Product.current_stock <= Product.reorder_level,
        )
        .order_by((Product.current_stock - Product.reorder_level).asc())
        .all()
    )
    return [
        {
            "id": p.id,
            "name": p.name,
            "category": p.category,
            "current_stock": round(float(p.current_stock or 0), 2),
            "reorder_level": round(float(p.reorder_level or 0), 2),
            "verified_stock": p.verified_stock,
            "inferred_stock_delta": round(float(p.inferred_stock_delta or 0), 2),
            "unit": p.unit or "unit",
        }
        for p in products
    ]


def get_nearing_stockout(
    db: Session,
    business_id: int,
    lookback_days: int = 30,
    threshold_days: float = 14.0,
) -> List[Dict[str, Any]]:
    """
    Estimate days until stock-out based on recent sales velocity.
    Includes products with <= threshold_days of stock remaining or low relative to reorder_level.
    """
    since = date.today() - timedelta(days=lookback_days)
    products = db.query(Product).filter(Product.business_id == business_id).all()
    if not products:
        return []

    sales_by_name = {}
    rows = (
        db.query(
            Transaction.product_id,
            Transaction.product_name,
            func.sum(func.coalesce(Transaction.quantity, 1.0)).label("qty"),
        )
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= since,
        )
        .group_by(Transaction.product_id, Transaction.product_name)
        .all()
    )
    sales_by_pid = defaultdict(float)
    for r in rows:
        q = float(r.qty or 0)
        if r.product_id:
            sales_by_pid[r.product_id] += q
        if r.product_name:
            sales_by_name[r.product_name.lower()] = sales_by_name.get(r.product_name.lower(), 0.0) + q

    alerts: List[Dict[str, Any]] = []
    for p in products:
        sold_qty = sales_by_pid.get(p.id, 0.0) or sales_by_name.get(p.name.lower(), 0.0)
        daily_rate = sold_qty / max(1, lookback_days)
        stock = float(p.current_stock or 0.0)
        reorder = float(p.reorder_level or 0.0)

        days_rem: Optional[float] = None
        if daily_rate > 0:
            days_rem = round(stock / daily_rate, 1)

        is_low = reorder > 0 and stock <= reorder * 1.5
        is_fast_burn = days_rem is not None and days_rem <= threshold_days

        if is_low or is_fast_burn:
            alerts.append({
                "id": p.id,
                "name": p.name,
                "category": p.category,
                "unit": p.unit or "unit",
                "current_stock": round(stock, 2),
                "reorder_level": round(reorder, 2),
                "daily_sales_rate": round(daily_rate, 2),
                "days_until_stockout": days_rem,
                "status": "out_of_stock" if stock <= 0 else ("critical" if (days_rem is not None and days_rem <= 5) or (reorder > 0 and stock <= reorder) else "warning"),
            })

    alerts.sort(key=lambda x: (x["days_until_stockout"] if x["days_until_stockout"] is not None else 9999, x["current_stock"]))
    return alerts


def get_inventory_overview(db: Session, business_id: int) -> Dict[str, Any]:
    products = db.query(Product).filter(Product.business_id == business_id).all()
    total_skus = len(products)
    total_units = sum(float(p.current_stock or 0) for p in products)
    stock_value = sum(
        float(p.current_stock or 0) * float(p.cost_price or p.selling_price or 0)
        for p in products
    )
    low_count = sum(1 for p in products if (p.reorder_level or 0) > 0 and (p.current_stock or 0) <= p.reorder_level)
    out_count = sum(1 for p in products if (p.current_stock or 0) <= 0)
    verified_count = sum(1 for p in products if p.verified_stock is not None)
    return {
        "total_skus": total_skus,
        "total_units": round(total_units, 2),
        "estimated_stock_value": round(stock_value, 2),
        "low_stock_count": low_count,
        "out_of_stock_count": out_count,
        "physically_verified_count": verified_count,
    }


# ─────────────────── Time Series (Daily / Weekly / Monthly) ───────────────────

def get_daily_sales(
    db: Session,
    business_id: int,
    days: int = 90,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    curr_start, curr_end, _, _, _ = _resolve_bounds(days, start_date, end_date)
    rows = (
        db.query(
            Transaction.date,
            func.sum(Transaction.total_amount).label("total"),
            func.count(Transaction.id).label("tx_count"),
        )
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
        )
        .group_by(Transaction.date)
        .order_by(Transaction.date)
        .all()
    )
    return [
        {"date": str(r.date), "amount": round(float(r.total or 0), 2), "transactions": int(r.tx_count or 0)}
        for r in rows
    ]


def get_weekly_sales(
    db: Session,
    business_id: int,
    days: int = 90,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    daily = get_daily_sales(db, business_id, days, start_date, end_date)
    buckets: Dict[str, Dict[str, Any]] = {}
    for row in daily:
        d = date.fromisoformat(row["date"])
        week_start = d - timedelta(days=d.weekday())
        key = week_start.isoformat()
        if key not in buckets:
            buckets[key] = {"week_start": key, "label": f"W/C {key}", "amount": 0.0, "transactions": 0}
        buckets[key]["amount"] = round(buckets[key]["amount"] + row["amount"], 2)
        buckets[key]["transactions"] += row["transactions"]
    return [buckets[k] for k in sorted(buckets.keys())]


def get_monthly_sales(
    db: Session,
    business_id: int,
    days: int = 365,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    daily = get_daily_sales(db, business_id, days, start_date, end_date)
    buckets: Dict[str, Dict[str, Any]] = {}
    for row in daily:
        ym = row["date"][:7]
        if ym not in buckets:
            buckets[ym] = {"month": ym, "label": ym, "amount": 0.0, "transactions": 0}
        buckets[ym]["amount"] = round(buckets[ym]["amount"] + row["amount"], 2)
        buckets[ym]["transactions"] += row["transactions"]
    return [buckets[k] for k in sorted(buckets.keys())]


def get_daily_expenses(
    db: Session,
    business_id: int,
    days: int = 90,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    curr_start, curr_end, _, _, _ = _resolve_bounds(days, start_date, end_date)
    rows = (
        db.query(
            Expense.date,
            func.sum(Expense.amount).label("total"),
        )
        .filter(
            Expense.business_id == business_id,
            Expense.date >= curr_start,
            Expense.date <= curr_end,
        )
        .group_by(Expense.date)
        .order_by(Expense.date)
        .all()
    )
    return [{"date": str(r.date), "amount": round(float(r.total or 0), 2)} for r in rows]


# ─────────────────── Category Breakdowns ───────────────────

def get_sales_by_category(
    db: Session,
    business_id: int,
    period_days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    curr_start, curr_end, _, _, _ = _resolve_bounds(period_days, start_date, end_date)
    rows = (
        db.query(
            Transaction.category,
            func.sum(Transaction.total_amount).label("total"),
            func.sum(func.coalesce(Transaction.quantity, 1.0)).label("qty"),
        )
        .filter(
            Transaction.business_id == business_id,
            Transaction.type == "sale",
            Transaction.date >= curr_start,
            Transaction.date <= curr_end,
        )
        .group_by(Transaction.category)
        .order_by(func.sum(Transaction.total_amount).desc())
        .all()
    )
    return [
        {
            "category": r.category or "Uncategorized",
            "total": round(float(r.total or 0), 2),
            "quantity": round(float(r.qty or 0), 2),
        }
        for r in rows
    ]


def get_expense_by_category(
    db: Session,
    business_id: int,
    period_days: int = 30,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
) -> List[Dict[str, Any]]:
    curr_start, curr_end, _, _, _ = _resolve_bounds(period_days, start_date, end_date)
    rows = (
        db.query(
            Expense.category,
            func.sum(Expense.amount).label("total"),
        )
        .filter(
            Expense.business_id == business_id,
            Expense.date >= curr_start,
            Expense.date <= curr_end,
        )
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount).desc())
        .all()
    )
    return [{"category": r.category, "total": round(float(r.total or 0), 2)} for r in rows]


# ─────────────────── Full Context Bundle for LLM ───────────────────

def build_llm_context(db: Session, business_id: int, period_days: int = 30) -> Dict[str, Any]:
    """Return a comprehensive, deterministic dict of verified metrics ready to pass to the LLM."""
    summary = get_summary(db, business_id, period_days)
    last_7_summary = get_summary(db, business_id, period_days=7)
    top_products = get_top_products(db, business_id, period_days, limit=10)
    least_selling = get_least_selling_products(db, business_id, period_days, limit=10)
    low_stock = get_low_stock(db, business_id)
    nearing_stockout = get_nearing_stockout(db, business_id)
    slow_products = get_slow_products(db, business_id, period_days)
    by_category = get_sales_by_category(db, business_id, period_days)
    exp_category = get_expense_by_category(db, business_id, period_days)
    inventory_overview = get_inventory_overview(db, business_id)
    weekly_sales = get_weekly_sales(db, business_id, days=56)
    monthly_sales = get_monthly_sales(db, business_id, days=180)

    recent_receipts = (
        db.query(Receipt)
        .filter(Receipt.business_id == business_id, Receipt.status == "confirmed")
        .order_by(Receipt.transaction_date.desc(), Receipt.id.desc())
        .limit(5)
        .all()
    )
    receipts_snapshot = [
        {
            "id": r.id,
            "merchant": r.merchant_name,
            "date": str(r.transaction_date) if r.transaction_date else None,
            "total": float(r.total_amount),
            "tax": float(r.tax or 0),
        }
        for r in recent_receipts
    ]

    return {
        "summary": summary,
        "last_7_days_summary": last_7_summary,
        "top_products": top_products,
        "least_selling_products": least_selling,
        "low_stock_products": low_stock,
        "nearing_stockout": nearing_stockout,
        "slow_moving_products": slow_products,
        "sales_by_category": by_category,
        "expense_by_category": exp_category,
        "inventory_overview": inventory_overview,
        "weekly_sales": weekly_sales[-6:],
        "monthly_sales": monthly_sales[-6:],
        "recent_receipts": receipts_snapshot,
    }


def get_recent_deletions(db: Session, business_id: int, limit: int = 10) -> List[Dict[str, Any]]:
    """Return recent receipt/dataset/transaction deletions so the dashboard reflects removals."""
    rows = (
        db.query(DeletionLog)
        .filter(DeletionLog.business_id == business_id)
        .order_by(DeletionLog.created_at.desc(), DeletionLog.id.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "id": row.id,
            "source_type": row.source_type,
            "source_label": row.source_label,
            "reference_id": row.reference_id,
            "title": row.title,
            "amount": round(float(row.amount or 0.0), 2),
            "removed_transactions_count": int(row.removed_transactions_count or 0),
            "details": row.details,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]
