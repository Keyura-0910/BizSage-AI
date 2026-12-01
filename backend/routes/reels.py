"""
AI Promotional Reel & Short Video + Voiceover Generation Routes
"""
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from database import get_db
from models import Business, User
from schemas import ReelGenerateRequest
from routes.auth import get_current_user_dep
from routes.receipts import resolve_user_business
from services import reel_generator as svc_reel
from services import social_history as svc_history

router = APIRouter(prefix="/businesses/{business_id}/reels", tags=["reels"])
canonical_router = APIRouter(prefix="/reels", tags=["reels"])


def _owned_biz(business_id: int, user: User, db: Session) -> Business:
    biz = db.query(Business).filter(Business.id == business_id, Business.user_id == user.id).first()
    if not biz:
        raise HTTPException(status_code=404, detail="Business not found")
    return biz


def _generate_and_record(biz: Business, body: ReelGenerateRequest, db: Session):
    res = svc_reel.generate_promotional_reel(
        db=db,
        business=biz,
        product_id=body.product_id,
        platform=body.platform,
        style=body.style,
        tone=body.tone,
        duration_seconds=body.duration_seconds,
        include_voiceover=body.include_voiceover,
        voice_style=body.voice_style,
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
        generation_type="reel",
        platform=res["platform"],
        language=res["language"],
        title=res.get("headline") or f"{res['platform']} Reel",
        summary=res.get("voiceover_script") or res.get("caption", ""),
        payload=res,
        product_id=(res.get("product") or {}).get("id") or body.product_id,
        tone=res.get("tone"),
    )
    res["history_id"] = entry.id
    return res


@router.post("/generate")
def generate_business_reel(
    business_id: int,
    body: ReelGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = _owned_biz(business_id, current_user, db)
    return _generate_and_record(biz, body, db)


@canonical_router.post("/generate")
def generate_reel_canonical(
    body: ReelGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_dep),
):
    biz = resolve_user_business(body.business_id, current_user, db)
    return _generate_and_record(biz, body, db)


@canonical_router.get("/{reel_id}/video")
def get_reel_video(
    reel_id: str,
    download: int = Query(0, description="Set to 1 to force download"),
):
    """Serve generated reel video bytes (.webm or .mp4) for preview and download."""
    data, media_type, filename = svc_reel.load_reel_video_bytes(reel_id)
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return Response(content=data, media_type=media_type, headers=headers)


@canonical_router.get("/{reel_id}/audio")
def get_reel_audio(
    reel_id: str,
    download: int = Query(0, description="Set to 1 to force download"),
):
    """Serve generated business voiceover WAV audio for preview and download."""
    data, media_type, filename = svc_reel.load_reel_audio_bytes(reel_id)
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{filename}"'
    return Response(content=data, media_type=media_type, headers=headers)
