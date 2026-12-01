"""
Social Media Content & Caption Generator Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import get_db
from models import Business, User
from schemas import SocialGenerateRequest
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services import social_generator as svc_social

router = APIRouter(prefix="/businesses/{business_id}/social", tags=["social"])
canonical_router = APIRouter(prefix="/social", tags=["social"])


def _owned_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


@router.post("/generate")
def generate_business_social(
    business_id: int,
    body: SocialGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = _owned_biz(business_id, current_user, db)
    return svc_social.generate_social_content(
        db=db,
        business=biz,
        product_id=body.product_id,
        platform=body.platform,
        target_audience=body.target_audience,
        marketing_objective=body.marketing_objective,
        tone=body.tone,
        content_type=body.content_type,
        language=body.language,
        promotional_offer=body.promotional_offer,
        campaign_context=body.campaign_context,
    )


@canonical_router.post("/generate")
def generate_social_canonical(
    body: SocialGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(body.business_id, current_user, db)
    return svc_social.generate_social_content(
        db=db,
        business=biz,
        product_id=body.product_id,
        platform=body.platform,
        target_audience=body.target_audience,
        marketing_objective=body.marketing_objective,
        tone=body.tone,
        content_type=body.content_type,
        language=body.language,
        promotional_offer=body.promotional_offer,
        campaign_context=body.campaign_context,
    )
