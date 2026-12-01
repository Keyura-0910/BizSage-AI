"""
Marketing Campaign Generator Routes
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Business, User
from schemas import CampaignGenerateRequest
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services import campaign_planner as svc_campaign

router = APIRouter(prefix="/businesses/{business_id}/campaigns", tags=["campaigns"])
canonical_router = APIRouter(prefix="/campaigns", tags=["campaigns"])


def _owned_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


@router.post("/generate")
def generate_business_campaign(
    business_id: int,
    body: CampaignGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = _owned_biz(business_id, current_user, db)
    return svc_campaign.generate_campaign(
        db=db,
        business=biz,
        product_ids=body.product_ids,
        objective=body.objective,
        target_audience=body.target_audience,
        discount_pct=body.discount_pct,
        budget=body.budget,
        channel_allocations=body.channel_allocations,
        duration_days=body.duration_days,
        channels=body.channels,
        language=body.language,
    )


@canonical_router.post("/generate")
def generate_campaign_canonical(
    body: CampaignGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(body.business_id, current_user, db)
    return svc_campaign.generate_campaign(
        db=db,
        business=biz,
        product_ids=body.product_ids,
        objective=body.objective,
        target_audience=body.target_audience,
        discount_pct=body.discount_pct,
        budget=body.budget,
        channel_allocations=body.channel_allocations,
        duration_days=body.duration_days,
        channels=body.channels,
        language=body.language,
    )
