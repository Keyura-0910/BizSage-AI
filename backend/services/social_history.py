"""
Social Media Content Generation History Service
Persists captions, posters, and reels per business so owners can browse,
reload, copy, download, or remove previously generated marketing assets.
"""
import json
from typing import Optional, List, Dict, Any
from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import SocialGeneration


def _compact_payload(generation_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Keep full usable data while omitting redundant base64 blobs when disk URLs exist."""
    data = dict(payload or {})
    if generation_type == "poster":
        if data.get("image_url"):
            data.pop("image_data_url", None)
    elif generation_type == "reel":
        data.pop("background_data_url", None)
        if data.get("voiceover_audio_url"):
            data.pop("voiceover_audio_data_url", None)
        if isinstance(data.get("scenes"), list):
            data["scenes"] = [
                {k: v for k, v in sc.items() if k != "preview_data_url"}
                for sc in data["scenes"]
                if isinstance(sc, dict)
            ]
    return data


def record_generation(
    db: Session,
    business_id: int,
    generation_type: str,
    platform: str,
    language: str,
    title: str,
    summary: Optional[str],
    payload: Dict[str, Any],
    product_id: Optional[int] = None,
    tone: Optional[str] = None,
) -> SocialGeneration:
    compact = _compact_payload(generation_type, payload)
    entry = SocialGeneration(
        business_id=business_id,
        product_id=product_id,
        generation_type=generation_type,
        platform=platform,
        language=language,
        tone=tone,
        title=(title or f"{platform} {generation_type.title()}")[:255],
        summary=(summary or "")[:500],
        payload_json=json.dumps(compact, ensure_ascii=False),
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def serialize_history_entry(entry: SocialGeneration) -> Dict[str, Any]:
    try:
        payload = json.loads(entry.payload_json) if entry.payload_json else {}
    except Exception:
        payload = {}
    return {
        "id": entry.id,
        "business_id": entry.business_id,
        "product_id": entry.product_id,
        "generation_type": entry.generation_type,
        "platform": entry.platform,
        "language": entry.language,
        "tone": entry.tone,
        "title": entry.title,
        "summary": entry.summary,
        "payload": payload,
        "created_at": entry.created_at.isoformat() if entry.created_at else None,
    }


def list_history(
    db: Session,
    business_id: int,
    generation_type: Optional[str] = None,
    platform: Optional[str] = None,
    language: Optional[str] = None,
    limit: int = 30,
) -> List[Dict[str, Any]]:
    q = db.query(SocialGeneration).filter(SocialGeneration.business_id == business_id)
    if generation_type and generation_type != "all":
        q = q.filter(SocialGeneration.generation_type == generation_type)
    if platform and platform != "all":
        q = q.filter(SocialGeneration.platform == platform)
    if language and language != "all":
        q = q.filter(SocialGeneration.language == language)
    rows = q.order_by(SocialGeneration.id.desc()).limit(max(1, min(100, limit))).all()
    return [serialize_history_entry(r) for r in rows]


def delete_history_entry(db: Session, business_id: int, history_id: int) -> Dict[str, Any]:
    entry = (
        db.query(SocialGeneration)
        .filter(SocialGeneration.id == history_id, SocialGeneration.business_id == business_id)
        .first()
    )
    if not entry:
        raise HTTPException(status_code=404, detail="History entry not found")
    db.delete(entry)
    db.commit()
    return {"deleted": True, "id": history_id}
