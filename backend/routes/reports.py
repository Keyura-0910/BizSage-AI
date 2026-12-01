"""
Reports route — generate a consolidated structured business report.
Reuses deterministic analytics, forecasting, AI insights, campaign planner,
and social content modules without duplicating calculations.
"""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import get_db
from models import Business, Transaction, User
from routes.auth import get_current_user_dep
from services import analytics as svc_analytics
from services import ai_service as svc_ai
from services import campaign_planner as svc_campaign
from services import social_generator as svc_social
from services.forecast import build_forecast

router = APIRouter(prefix="/businesses/{business_id}/reports", tags=["reports"])


@router.get("/full")
def full_report(
    business_id: int,
    period_days: int = Query(30, ge=7, le=365),
    language: str = Query("English"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == current_user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")

    lang = svc_ai.normalize_language(language)
    summary = svc_analytics.get_summary(db, business_id, period_days)
    top_products = svc_analytics.get_top_products(db, business_id, period_days)
    least_selling = svc_analytics.get_least_selling_products(db, business_id, period_days, limit=5)
    low_stock = svc_analytics.get_low_stock(db, business_id)
    nearing_stockout = svc_analytics.get_nearing_stockout(db, business_id)
    inventory_overview = svc_analytics.get_inventory_overview(db, business_id)
    sales_cat = svc_analytics.get_sales_by_category(db, business_id, period_days)
    exp_cat = svc_analytics.get_expense_by_category(db, business_id, period_days)
    daily_sales = svc_analytics.get_daily_sales(db, business_id, 90)

    forecast_result = build_forecast(daily_sales)

    recent_purchases = (
        db.query(Transaction)
        .filter(Transaction.business_id == business_id, Transaction.type == "purchase")
        .order_by(Transaction.date.desc(), Transaction.id.desc())
        .limit(10)
        .all()
    )
    purchase_summary = {
        "total_purchase_expenditure": summary.get("estimated_cogs", 0.0),
        "recent_purchases": [
            {
                "id": p.id,
                "date": str(p.date),
                "product_name": p.product_name,
                "quantity": p.quantity,
                "unit_price": p.unit_price,
                "total_amount": p.total_amount,
            }
            for p in recent_purchases
        ],
    }

    context = svc_analytics.build_llm_context(db, business_id, period_days)
    insights = svc_ai.generate_insights(context, biz.business_name, biz.business_type, language=lang)

    campaign_rec = svc_campaign.generate_campaign(
        db=db,
        business=biz,
        duration_days=14,
        language=lang,
    )
    social_suggestion = svc_social.generate_social_content(
        db=db,
        business=biz,
        platform="Instagram",
        language=lang,
        campaign_context=campaign_rec,
    )

    return {
        "business": {
            "name": biz.business_name,
            "type": biz.business_type,
            "currency": biz.currency,
            "location": biz.location,
        },
        "language": lang,
        "period": {
            "days": period_days,
            "start": summary["period_start"],
            "end": summary["period_end"],
        },
        "summary": summary,
        "top_products": top_products,
        "least_selling_products": least_selling,
        "inventory_overview": inventory_overview,
        "low_stock": low_stock,
        "nearing_stockout": nearing_stockout,
        "purchase_summary": purchase_summary,
        "sales_by_category": sales_cat,
        "expense_by_category": exp_cat,
        "forecast": forecast_result,
        "ai_insights": insights,
        "campaign_recommendation": campaign_rec,
        "social_content_suggestion": social_suggestion,
    }
