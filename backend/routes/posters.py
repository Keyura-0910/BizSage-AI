"""
AI Promotional Poster Generation & Image Download Routes
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from database import get_db
from models import Business, User
from schemas import PosterGenerateRequest
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services import poster_generator as svc_poster
from services import social_history as svc_history

router = APIRouter(prefix="/businesses/{business_id}/posters", tags=["posters"])
canonical_router = APIRouter(prefix="/posters", tags=["posters"])


def _owned_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


def _generate_and_record(biz: Business, body: PosterGenerateRequest, db: Session):
    res = svc_poster.generate_promotional_poster(
        db=db,
        business=biz,
        product_id=body.product_id,
        platform=body.platform,
        layout=body.layout,
        style=body.style,
        headline=body.headline,
        promotional_offer=body.promotional_offer,
        target_audience=body.target_audience,
        marketing_objective=body.marketing_objective,
        call_to_action=body.call_to_action,
        contact_info=body.contact_info,
        language=body.language,
        campaign_context=body.campaign_context,
    )
    entry = svc_history.record_generation(
        db=db,
        business_id=biz.id,
        generation_type="poster",
        platform=res["platform"],
        language=res["language"],
        title=res.get("headline") or f"{res['platform']} Poster",
        summary=f"{res.get('layout_label', '')} · {res.get('style_label', '')}".strip(" ·"),
        payload=res,
        product_id=body.product_id,
        tone=res.get("style"),
    )
    res["history_id"] = entry.id
    return res


@router.post("/generate")
def generate_business_poster(
    business_id: int,
    body: PosterGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = _owned_biz(business_id, current_user, db)
    return _generate_and_record(biz, body, db)


@canonical_router.post("/generate")
def generate_poster_canonical(
    body: PosterGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(body.business_id, current_user, db)
    return _generate_and_record(biz, body, db)


@canonical_router.get("/{poster_id}/image")
def get_poster_image(
    poster_id: str,
    format: str = Query("png", description="png or jpg"),
    download: int = Query(0, description="Set to 1 to force download"),
):
    """Serve generated poster image bytes (PNG or JPG) for preview and download."""
    data, media_type, filename = svc_poster.load_poster_bytes(poster_id, fmt=format)
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return Response(content=data, media_type=media_type, headers=headers)
