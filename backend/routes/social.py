"""
Social Media Content & Caption Generator + History Routes
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Business, User
from schemas import SocialGenerateRequest
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services import social_generator as svc_social
from services import social_history as svc_history

router = APIRouter(prefix="/businesses/{business_id}/social", tags=["social"])
canonical_router = APIRouter(prefix="/social", tags=["social"])


def _owned_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


def _generate_and_record(biz: Business, body: SocialGenerateRequest, db: Session):
    res = svc_social.generate_social_content(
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
    prod_name = (res.get("product") or {}).get("name")
    title = f"{res['platform']} · {prod_name}" if prod_name else f"{res['platform']} · {biz.business_name}"
    entry = svc_history.record_generation(
        db=db,
        business_id=biz.id,
        generation_type="caption",
        platform=res["platform"],
        language=res["language"],
        title=title,
        summary=res.get("short_caption", ""),
        payload=res,
        product_id=(res.get("product") or {}).get("id") or body.product_id,
        tone=res.get("tone"),
    )
    res["history_id"] = entry.id
    return res


@router.post("/generate")
def generate_business_social(
    business_id: int,
    body: SocialGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = _owned_biz(business_id, current_user, db)
    return _generate_and_record(biz, body, db)


@canonical_router.post("/generate")
def generate_social_canonical(
    body: SocialGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(body.business_id, current_user, db)
    return _generate_and_record(biz, body, db)


@router.get("/history")
def get_business_social_history(
    business_id: int,
    generation_type: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = _owned_biz(business_id, current_user, db)
    return svc_history.list_history(
        db=db,
        business_id=biz.id,
        generation_type=generation_type,
        platform=platform,
        language=language,
        limit=limit,
    )


@canonical_router.get("/history")
def get_social_history_canonical(
    business_id: Optional[int] = Query(None),
    generation_type: Optional[str] = Query(None),
    platform: Optional[str] = Query(None),
    language: Optional[str] = Query(None),
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    return svc_history.list_history(
        db=db,
        business_id=biz.id,
        generation_type=generation_type,
        platform=platform,
        language=language,
        limit=limit,
    )


@router.delete("/history/{history_id}")
def delete_business_social_history(
    business_id: int,
    history_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = _owned_biz(business_id, current_user, db)
    return svc_history.delete_history_entry(db, biz.id, history_id)


@canonical_router.delete("/history/{history_id}")
def delete_social_history_canonical(
    history_id: int,
    business_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(business_id, current_user, db)
    return svc_history.delete_history_entry(db, biz.id, history_id)
