"""
AI Social Media Reel & Short Video Generator Service
Creates business-grounded multi-scene promotional reel storyboards, captions,
and downloadable video files tailored to Instagram Reels, Facebook Reels,
LinkedIn Video, YouTube Shorts, WhatsApp Status, and X Video.

- Uses LLM (Gemini/OpenAI) for tailored scripts/captions when configured,
  with deterministic multilingual fallbacks (English, Hindi, Marathi).
- Uses Gemini Imagen for bespoke visual backgrounds when configured,
  and renders crisp branded scene visuals with Pillow.
- Encodes a real downloadable video file (.webm / .mp4) on disk when OpenCV is
  available, and returns structured scene keyframes + palette metadata so the
  browser Canvas/MediaRecorder engine can also preview and export HD video.
"""
import os
import re
import json
import uuid
import base64
import logging
from io import BytesIO
from typing import Optional, Dict, Any, List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import Business, Product
from services.ai_service import (
    _call_llm,
    _strip_json_fences,
    is_demo_mode,
    normalize_language,
    language_prompt_instruction,
)
from services.poster_generator import (
    DESIGN_STYLES,
    _load_font,
    _has_devanagari,
    _create_gradient_bg,
    _draw_wrapped_text,
    _try_generate_imagen_background,
)
from services.social_generator import _build_hashtags

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REELS_DIR = os.path.join(BASE_DIR, "uploads", "reels")
os.makedirs(REELS_DIR, exist_ok=True)

REEL_PLATFORMS: Dict[str, Dict[str, Any]] = {
    "Instagram": {
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "label": "Instagram Reel (9:16 Vertical)",
        "music": "Upbeat Trending Retail Pop · 118 BPM",
    },
    "Facebook": {
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "label": "Facebook Reel (9:16 Vertical)",
        "music": "Warm Acoustic Groove · 110 BPM",
    },
    "YouTube Shorts": {
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "label": "YouTube Shorts (9:16 Vertical)",
        "music": "Energetic Modern Synth · 122 BPM",
    },
    "WhatsApp": {
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "label": "WhatsApp Status Video (9:16)",
        "music": "Friendly Percussion Beat · 108 BPM",
    },
    "LinkedIn": {
        "aspect": "16:9",
        "width": 1280,
        "height": 720,
        "label": "LinkedIn Promo Video (16:9 Landscape)",
        "music": "Clean Corporate Ambient · 100 BPM",
    },
    "X": {
        "aspect": "16:9",
        "width": 1280,
        "height": 720,
        "label": "X (Twitter) Video (16:9 Landscape)",
        "music": "Fast Punchy Electronic · 124 BPM",
    },
}


def _normalize_reel_platform(platform: Optional[str]) -> str:
    raw = (platform or "Instagram").strip().lower()
    aliases = {
        "instagram": "Instagram",
        "instagram reels": "Instagram",
        "insta": "Instagram",
        "facebook": "Facebook",
        "facebook reels": "Facebook",
        "fb": "Facebook",
        "youtube": "YouTube Shorts",
        "youtube shorts": "YouTube Shorts",
        "yt": "YouTube Shorts",
        "whatsapp": "WhatsApp",
        "whatsapp status": "WhatsApp",
        "linkedin": "LinkedIn",
        "x": "X",
        "twitter": "X",
        "x (twitter)": "X",
    }
    if raw in aliases:
        return aliases[raw]
    raise HTTPException(
        status_code=400,
        detail=f"Unsupported reel platform '{platform}'. Choose from: {', '.join(REEL_PLATFORMS.keys())}.",
    )


def _rgb_to_hex(rgb: Tuple[int, ...]) -> str:
    return "#{:02x}{:02x}{:02x}".format(rgb[0], rgb[1], rgb[2])


def _allocate_scene_durations(count: int, total_sec: int) -> List[float]:
    base = round(total_sec / max(1, count), 1)
    durations = [base] * count
    diff = round(total_sec - sum(durations), 1)
    if durations:
        durations[-1] = round(max(1.5, durations[-1] + diff), 1)
    return durations


def _deterministic_reel_script(
    business: Business,
    product: Optional[Product],
    featured_products: List[Product],
    platform: str,
    tone: str,
    language: str,
    duration_seconds: int,
    headline: str,
    offer_text: Optional[str],
    audience: str,
    objective: str,
    cta_text: str,
    contact_text: str,
    campaign_context: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    lang = normalize_language(language)
    currency = business.currency or "INR"
    sym = "Rs. " if currency == "INR" else f"{currency} "
    prod_label = product.name if product else (featured_products[0].name if featured_products else business.business_name)
    price_str = (
        f"{sym}{product.selling_price:,.2f}"
        if product and product.selling_price is not None
        else (
            f"{sym}{featured_products[0].selling_price:,.2f}"
            if featured_products and featured_products[0].selling_price is not None
            else ""
        )
    )
    catalog_preview = ", ".join(p.name for p in featured_products[:3]) if featured_products else prod_label
    hashtags = _build_hashtags(business, product, "Instagram" if platform == "YouTube Shorts" else platform)
    reel_tag = "#Reels" if platform in ("Instagram", "Facebook") else ("#Shorts" if platform == "YouTube Shorts" else "#Video")
    if reel_tag not in hashtags:
        hashtags = ([reel_tag] + hashtags)[:8]
    hashtag_line = " ".join(hashtags)
    durations = _allocate_scene_durations(4, duration_seconds)

    if lang == "Hindi":
        hook = f"{business.business_name} पर {prod_label} का खास अनुभव पाएं!"
        scenes = [
            {
                "scene_number": 1,
                "title": "ध्यान दें",
                "overlay_text": headline,
                "subtext": f"{business.business_name} · {business.business_type.title()}",
                "voiceover": hook,
                "badge": offer_text or business.business_type.upper(),
                "duration_sec": durations[0],
                "animation": "zoom_in",
            },
            {
                "scene_number": 2,
                "title": "उत्पाद हाइलाइट",
                "overlay_text": prod_label,
                "subtext": f"कीमत: {price_str}" if price_str else f"श्रेणी: {catalog_preview}",
                "voiceover": f"ताज़ा और विश्वसनीय {prod_label} अब {business.business_name} पर उपलब्ध है।",
                "badge": offer_text or "BESTSELLER",
                "duration_sec": durations[1],
                "animation": "slide_up",
            },
            {
                "scene_number": 3,
                "title": "खास लाभ",
                "overlay_text": offer_text or objective,
                "subtext": f"{audience} के लिए उपयुक्त",
                "voiceover": f"{audience} के लिए खास तौर पर तैयार — {objective}।",
                "badge": offer_text or tone.upper(),
                "duration_sec": durations[2],
                "animation": "pan_right",
            },
            {
                "scene_number": 4,
                "title": "अभी ऑर्डर करें",
                "overlay_text": cta_text,
                "subtext": contact_text,
                "voiceover": f"{cta_text}। {contact_text}।",
                "badge": business.business_name.upper(),
                "duration_sec": durations[3],
                "animation": "cta_pop",
            },
        ]
        caption = (
            f"{hook}\n"
            f"{prod_label}{(' — ' + price_str) if price_str else ''}"
            f"{(' | ऑफर: ' + offer_text) if offer_text else ''}\n"
            f"{cta_text}\n\n{hashtag_line}"
        )
    elif lang == "Marathi":
        hook = f"{business.business_name} मध्ये {prod_label} चा सर्वोत्तम अनुभव घ्या!"
        scenes = [
            {
                "scene_number": 1,
                "title": "खास आकर्षण",
                "overlay_text": headline,
                "subtext": f"{business.business_name} · {business.business_type.title()}",
                "voiceover": hook,
                "badge": offer_text or business.business_type.upper(),
                "duration_sec": durations[0],
                "animation": "zoom_in",
            },
            {
                "scene_number": 2,
                "title": "उत्पादन वैशिष्ट्य",
                "overlay_text": prod_label,
                "subtext": f"दर: {price_str}" if price_str else f"निवड: {catalog_preview}",
                "voiceover": f"दर्जेदार {prod_label} आता {business.business_name} मध्ये उपलब्ध आहे.",
                "badge": offer_text or "TOP PICK",
                "duration_sec": durations[1],
                "animation": "slide_up",
            },
            {
                "scene_number": 3,
                "title": "फायदे व ऑफर",
                "overlay_text": offer_text or objective,
                "subtext": f"{audience} साठी खास",
                "voiceover": f"{audience} साठी खास निवड — {objective}.",
                "badge": offer_text or tone.upper(),
                "duration_sec": durations[2],
                "animation": "pan_right",
            },
            {
                "scene_number": 4,
                "title": "आजच संपर्क साधा",
                "overlay_text": cta_text,
                "subtext": contact_text,
                "voiceover": f"{cta_text}. {contact_text}.",
                "badge": business.business_name.upper(),
                "duration_sec": durations[3],
                "animation": "cta_pop",
            },
        ]
        caption = (
            f"{hook}\n"
            f"{prod_label}{(' — ' + price_str) if price_str else ''}"
            f"{(' | ऑफर: ' + offer_text) if offer_text else ''}\n"
            f"{cta_text}\n\n{hashtag_line}"
        )
    else:
        hook = f"Upgrade your day with {prod_label} from {business.business_name}!"
        scenes = [
            {
                "scene_number": 1,
                "title": "STOP & LOOK",
                "overlay_text": headline,
                "subtext": f"{business.business_name} · {business.business_type.title()}",
                "voiceover": hook,
                "badge": offer_text or business.business_type.upper(),
                "duration_sec": durations[0],
                "animation": "zoom_in",
            },
            {
                "scene_number": 2,
                "title": "FEATURED PICK",
                "overlay_text": prod_label,
                "subtext": f"Now at {price_str}" if price_str else f"Featuring: {catalog_preview}",
                "voiceover": f"Meet {prod_label}" + (f", priced at {price_str}." if price_str else f" at {business.business_name}."),
                "badge": offer_text or "IN STOCK NOW",
                "duration_sec": durations[1],
                "animation": "slide_up",
            },
            {
                "scene_number": 3,
                "title": "WHY CUSTOMERS LOVE IT",
                "overlay_text": offer_text or objective,
                "subtext": f"Crafted for {audience}",
                "voiceover": f"Designed for {audience} to {objective.lower()}.",
                "badge": offer_text or tone.upper(),
                "duration_sec": durations[2],
                "animation": "pan_right",
            },
            {
                "scene_number": 4,
                "title": "CLAIM YOURS TODAY",
                "overlay_text": cta_text,
                "subtext": contact_text,
                "voiceover": f"{cta_text} Reach us at {contact_text}.",
                "badge": business.business_name.upper(),
                "duration_sec": durations[3],
                "animation": "cta_pop",
            },
        ]
        camp_note = f" ({campaign_context['campaign_title']})" if campaign_context and campaign_context.get("campaign_title") else ""
        caption = (
            f"{hook}{camp_note}\n"
            f"Featured: {prod_label}{(' — ' + price_str) if price_str else ''}"
            f"{(' | ' + offer_text) if offer_text else ''}\n"
            f"{cta_text}\n\n{hashtag_line}"
        )

    return {
        "hook": hook,
        "scenes": scenes,
        "caption": caption,
        "hashtags": hashtags,
        "call_to_action": cta_text,
    }


def _render_scene_frame(
    width: int,
    height: int,
    palette: Dict[str, Any],
    business_name: str,
    scene: Dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    ai_bg: Optional[Image.Image] = None,
) -> Image.Image:
    if ai_bg is not None:
        bg = ai_bg.resize((width, height), Image.Resampling.LANCZOS).convert("RGBA")
        tint = Image.new("RGBA", (width, height), (10, 15, 30, 130))
        canvas = Image.alpha_composite(bg, tint)
    else:
        bg_rgb = _create_gradient_bg(width, height, palette["bg_top"], palette["bg_bottom"])
        canvas = bg_rgb.convert("RGBA")
        deco = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d_draw = ImageDraw.Draw(deco)
        accent = palette["accent"]
        shift = (scene_idx * 0.14) % 0.6
        d_draw.ellipse(
            [int(width * (0.45 - shift)), -int(height * 0.1), int(width * (1.05 - shift)), int(height * 0.45)],
            fill=(accent[0], accent[1], accent[2], 65),
        )
        d_draw.ellipse(
            [-int(width * 0.15), int(height * (0.55 + shift * 0.3)), int(width * 0.5), int(height * 1.1)],
            fill=(accent[0], accent[1], accent[2], 50),
        )
        deco = deco.filter(ImageFilter.GaussianBlur(radius=20))
        canvas = Image.alpha_composite(canvas, deco)

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    pad = int(min(width, height) * 0.07)
    card_top = int(height * 0.12)
    card_bot = int(height * 0.86)
    draw.rounded_rectangle(
        [pad, card_top, width - pad, card_bot],
        radius=32,
        fill=palette["card"],
        outline=palette["accent"],
        width=3,
    )

    scale = min(width, height) / 720.0
    inner_x = pad + int(width * 0.06)
    inner_w = width - 2 * inner_x

    title = str(scene.get("title") or "")
    overlay_text = str(scene.get("overlay_text") or "")
    subtext = str(scene.get("subtext") or "")
    badge = str(scene.get("badge") or "")

    font_brand = _load_font(max(18, int(24 * scale)), bold=True, devanagari=_has_devanagari(business_name))
    font_badge = _load_font(max(16, int(22 * scale)), bold=True, devanagari=_has_devanagari(badge))
    font_title = _load_font(max(16, int(22 * scale)), bold=True, devanagari=_has_devanagari(title))
    font_main = _load_font(max(28, int(46 * scale)), bold=True, devanagari=_has_devanagari(overlay_text))
    font_sub = _load_font(max(18, int(26 * scale)), bold=False, devanagari=_has_devanagari(subtext))

    # Top brand header
    draw.text((pad, int(height * 0.05)), business_name.upper()[:36], font=font_brand, fill=palette["text_main"])

    # Top progress segments
    seg_y = int(height * 0.09)
    gap = 10
    total_bar_w = width - 2 * pad
    seg_w = max(20, (total_bar_w - gap * (total_scenes - 1)) // max(1, total_scenes))
    for i in range(total_scenes):
        sx = pad + i * (seg_w + gap)
        bar_col = palette["accent"] if i <= scene_idx else (148, 163, 184, 120)
        draw.rounded_rectangle([sx, seg_y, sx + seg_w, seg_y + 6], radius=3, fill=bar_col)

    curr_y = card_top + int(height * 0.05)

    # Badge pill
    if badge:
        b_txt = badge.upper()[:34]
        bb = font_badge.getbbox(b_txt)
        bw = min(inner_w, (bb[2] - bb[0]) + int(32 * scale))
        bh = (bb[3] - bb[1]) + int(18 * scale)
        draw.rounded_rectangle([inner_x, curr_y, inner_x + bw, curr_y + bh], radius=14, fill=palette["badge_bg"])
        draw.text((inner_x + int(16 * scale), curr_y + int(8 * scale)), b_txt, font=font_badge, fill=palette["badge_text"])
        curr_y += bh + int(24 * scale)

    if title:
        draw.text((inner_x, curr_y), title, font=font_title, fill=palette["accent"])
        tb = font_title.getbbox(title)
        curr_y += (tb[3] - tb[1]) + int(18 * scale)

    curr_y = _draw_wrapped_text(
        draw, overlay_text, inner_x, curr_y, inner_w, font_main, palette["text_main"], line_spacing=int(10 * scale), max_lines=4
    )
    curr_y += int(18 * scale)

    if subtext:
        _draw_wrapped_text(
            draw, subtext, inner_x, curr_y, inner_w, font_sub, palette["text_muted"], line_spacing=int(8 * scale), max_lines=3
        )

    return Image.alpha_composite(canvas, overlay).convert("RGB")


def _encode_reel_video(
    scene_images: List[Image.Image],
    scene_durations: List[float],
    reel_id: str,
    width: int,
    height: int,
    fps: int = 15,
) -> Tuple[Optional[str], Optional[str], Optional[str], bool]:
    """
    Encode scene images into an animated video file with crossfade transitions.
    Returns (file_path, fmt, mime_type, browser_playable).
    """
    try:
        import cv2
        if not hasattr(cv2, "cvtColor") or not hasattr(cv2, "VideoWriter"):
            return None, None, None, False
    except ImportError:
        logger.info("OpenCV (cv2) not installed; skipping server-side video encoding (canvas export remains available).")
        return None, None, None, False

    codec_candidates = [
        ("VP80", "webm", "video/webm", True),
        ("avc1", "mp4", "video/mp4", True),
        ("mp4v", "mp4", "video/mp4", False),
    ]

    # Pre-convert PIL images to BGR numpy arrays
    bgr_frames = [cv2.cvtColor(np.array(im.resize((width, height))), cv2.COLOR_RGB2BGR) for im in scene_images]
    if not bgr_frames:
        return None, None, None, False

    for fourcc_str, ext, mime, playable in codec_candidates:
        out_path = os.path.join(REELS_DIR, f"{reel_id}.{ext}")
        try:
            fourcc = cv2.VideoWriter_fourcc(*fourcc_str)
            writer = cv2.VideoWriter(out_path, fourcc, float(fps), (width, height))
            if not writer.isOpened():
                writer.release()
                if os.path.exists(out_path):
                    os.remove(out_path)
                continue

            fade_frames = max(2, int(fps * 0.35))
            for idx, frame in enumerate(bgr_frames):
                dur = scene_durations[idx] if idx < len(scene_durations) else 3.0
                total_f = max(fps, int(round(dur * fps)))
                next_frame = bgr_frames[idx + 1] if idx + 1 < len(bgr_frames) else None

                for f_i in range(total_f):
                    if next_frame is not None and f_i >= total_f - fade_frames:
                        alpha = (f_i - (total_f - fade_frames) + 1) / float(fade_frames)
                        blended = cv2.addWeighted(frame, 1.0 - alpha, next_frame, alpha, 0)
                        writer.write(blended)
                    else:
                        writer.write(frame)

            writer.release()
            if os.path.isfile(out_path) and os.path.getsize(out_path) > 512:
                return out_path, ext, mime, playable
            if os.path.exists(out_path):
                os.remove(out_path)
        except Exception as exc:
            logger.warning("Codec %s unavailable for reel encoding: %s", fourcc_str, exc)
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass

    return None, None, None, False


def generate_promotional_reel(
    db: Session,
    business: Business,
    product_id: Optional[int] = None,
    platform: str = "Instagram",
    style: str = "modern_gradient",
    tone: str = "Friendly",
    duration_seconds: int = 15,
    headline: Optional[str] = None,
    promotional_offer: Optional[str] = None,
    target_audience: Optional[str] = None,
    marketing_objective: Optional[str] = None,
    call_to_action: Optional[str] = None,
    contact_info: Optional[str] = None,
    language: str = "English",
    campaign_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate a business-tailored reel storyboard, caption, scene frames, and downloadable video."""
    plat = _normalize_reel_platform(platform)
    plat_cfg = REEL_PLATFORMS[plat]
    lang = normalize_language(language)
    camp = campaign_context or {}
    dur_sec = max(5, min(30, int(duration_seconds or 15)))

    style_key = (style or "modern_gradient").strip().lower()
    palette = DESIGN_STYLES.get(style_key, DESIGN_STYLES["modern_gradient"])

    product: Optional[Product] = None
    if product_id is not None:
        product = db.query(Product).filter(
            Product.id == product_id, Product.business_id == business.id
        ).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product #{product_id} not found in this business.")
    elif camp.get("selected_products"):
        sp = camp["selected_products"][0]
        if isinstance(sp, dict) and sp.get("id"):
            product = db.query(Product).filter(
                Product.id == sp["id"], Product.business_id == business.id
            ).first()

    featured_products = (
        db.query(Product)
        .filter(Product.business_id == business.id)
        .order_by(Product.current_stock.desc(), Product.id.asc())
        .limit(3)
        .all()
    )
    if product and product not in featured_products:
        featured_products = [product] + featured_products[:2]

    prod_summary = (
        {
            "id": product.id,
            "name": product.name,
            "category": product.category,
            "selling_price": product.selling_price,
            "current_stock": product.current_stock,
            "unit": product.unit,
        }
        if product
        else None
    )

    offer_text = (promotional_offer or camp.get("suggested_discount") or "").strip() or None
    audience = (target_audience or camp.get("target_audience") or f"{business.business_type} shoppers").strip()
    objective = (marketing_objective or camp.get("campaign_objective") or "Showcase top products & grow sales").strip()
    final_headline = (
        (headline or "").strip()
        or (camp.get("campaign_title") or "").strip()
        or (f"Spotlight: {product.name}" if product else f"Welcome to {business.business_name}")
    )
    cta_text = (call_to_action or "").strip() or (
        "Message us on WhatsApp to order!"
        if plat == "WhatsApp"
        else ("Connect or DM for bulk & retail orders!" if plat == "LinkedIn" else "Shop now — DM or visit us today!")
    )
    contact_text = (contact_info or "").strip() or (
        f"{business.business_name} · {business.location}" if business.location else business.business_name
    )

    script_data: Optional[Dict[str, Any]] = None
    mode = "deterministic"

    if not is_demo_mode():
        prompt = f"""
You are a short-form video & reel producer for "{business.business_name}" ({business.business_type}, currency: {business.currency}, location: {business.location or 'Local'}).
Platform: {plat} ({plat_cfg['label']})
Total Duration: {dur_sec} seconds (split evenly across 4 scenes)
Tone: {tone}
Target Audience: {audience}
Marketing Objective: {objective}
Promotional Offer: {offer_text or 'None'}
Headline: {final_headline}
Call to Action: {cta_text}
Contact Info: {contact_text}
Selected Product: {json.dumps(prod_summary)}
Catalog Highlights: {json.dumps([{'name': p.name, 'price': p.selling_price, 'category': p.category} for p in featured_products])}

Rules:
- Ground every business name, product name, price, and offer strictly in the context above; NEVER invent prices or fake claims.
- Keep each scene overlay_text concise (<= 8 words) so it reads cleanly in a video reel.
- {language_prompt_instruction(lang)}

Return ONLY a valid JSON object (keys in English, content in {lang}):
{{
  "hook": "...",
  "scenes": [
    {{
      "scene_number": 1,
      "title": "...",
      "overlay_text": "...",
      "subtext": "...",
      "voiceover": "...",
      "badge": "...",
      "duration_sec": {round(dur_sec / 4.0, 1)},
      "animation": "zoom_in"
    }}
  ],
  "caption": "...",
  "hashtags": ["#Tag1", "#Tag2"],
  "call_to_action": "..."
}}
""".strip()
        raw = _call_llm(prompt)
        if raw:
            try:
                parsed = json.loads(_strip_json_fences(raw))
                if isinstance(parsed, dict) and isinstance(parsed.get("scenes"), list) and len(parsed["scenes"]) >= 2:
                    script_data = parsed
                    mode = "llm"
            except json.JSONDecodeError:
                logger.warning("LLM returned invalid JSON for reel script; using deterministic fallback.")

    if script_data is None:
        script_data = _deterministic_reel_script(
            business=business,
            product=product,
            featured_products=featured_products,
            platform=plat,
            tone=tone,
            language=lang,
            duration_seconds=dur_sec,
            headline=final_headline,
            offer_text=offer_text,
            audience=audience,
            objective=objective,
            cta_text=cta_text,
            contact_text=contact_text,
            campaign_context=camp or None,
        )
        if not is_demo_mode():
            mode = "deterministic_fallback"

    scenes = script_data.get("scenes", [])[:5]
    durations = _allocate_scene_durations(len(scenes), dur_sec)
    for idx, sc in enumerate(scenes):
        sc["scene_number"] = idx + 1
        sc["duration_sec"] = durations[idx]
        if not sc.get("animation"):
            sc["animation"] = ("zoom_in", "slide_up", "pan_right", "cta_pop", "zoom_in")[idx % 5]

    imagen_prompt = (
        f"Vibrant commercial vertical video backdrop for {business.business_name} ({business.business_type}), "
        f"featuring {product.name if product else business.business_type}, style {palette['label']}, "
        f"cinematic lighting, no text, clean space for motion graphics."
    )
    ai_bg = _try_generate_imagen_background(imagen_prompt, plat_cfg["aspect"])

    bg_data_url: Optional[str] = None
    if ai_bg is not None:
        bg_buf = BytesIO()
        ai_bg.resize((plat_cfg["width"], plat_cfg["height"]), Image.Resampling.LANCZOS).save(bg_buf, format="PNG")
        bg_data_url = f"data:image/png;base64,{base64.b64encode(bg_buf.getvalue()).decode('ascii')}"

    scene_images: List[Image.Image] = []
    for idx, sc in enumerate(scenes):
        frame_img = _render_scene_frame(
            width=plat_cfg["width"],
            height=plat_cfg["height"],
            palette=palette,
            business_name=business.business_name,
            scene=sc,
            scene_idx=idx,
            total_scenes=len(scenes),
            ai_bg=ai_bg,
        )
        scene_images.append(frame_img)
        f_buf = BytesIO()
        frame_img.save(f_buf, format="PNG", optimize=True)
        sc["preview_data_url"] = f"data:image/png;base64,{base64.b64encode(f_buf.getvalue()).decode('ascii')}"

    reel_id = str(uuid.uuid4())
    video_path, video_fmt, video_mime, video_playable = _encode_reel_video(
        scene_images=scene_images,
        scene_durations=[sc["duration_sec"] for sc in scenes],
        reel_id=reel_id,
        width=plat_cfg["width"],
        height=plat_cfg["height"],
    )

    source = (
        "gemini_llm_and_imagen"
        if (mode == "llm" and ai_bg is not None)
        else ("gemini_llm_motion_engine" if mode == "llm" else "programmatic_reel_engine")
    )

    return {
        "reel_id": reel_id,
        "platform": plat,
        "platform_format_label": plat_cfg["label"],
        "aspect_ratio": plat_cfg["aspect"],
        "width": plat_cfg["width"],
        "height": plat_cfg["height"],
        "duration_seconds": dur_sec,
        "style": style_key,
        "style_label": palette["label"],
        "palette": {
            "bg_top": _rgb_to_hex(palette["bg_top"]),
            "bg_bottom": _rgb_to_hex(palette["bg_bottom"]),
            "card": _rgb_to_hex(palette["card"]),
            "accent": _rgb_to_hex(palette["accent"]),
            "badge_bg": _rgb_to_hex(palette["badge_bg"]),
            "badge_text": _rgb_to_hex(palette["badge_text"]),
            "text_main": _rgb_to_hex(palette["text_main"]),
            "text_muted": _rgb_to_hex(palette["text_muted"]),
        },
        "tone": tone,
        "language": lang,
        "business_name": business.business_name,
        "business_type": business.business_type,
        "business_location": business.location,
        "currency": business.currency or "INR",
        "product": prod_summary,
        "featured_products": [
            {"id": p.id, "name": p.name, "selling_price": p.selling_price, "category": p.category}
            for p in featured_products
        ],
        "headline": final_headline,
        "offer": offer_text,
        "call_to_action": script_data.get("call_to_action", cta_text),
        "contact_info": contact_text,
        "hook": script_data.get("hook", ""),
        "caption": script_data.get("caption", ""),
        "hashtags": script_data.get("hashtags", []),
        "music_suggestion": plat_cfg["music"],
        "scenes": scenes,
        "background_data_url": bg_data_url,
        "source": source,
        "generation_mode": mode,
        "campaign_linked": bool(camp),
        "video_available": bool(video_path),
        "video_format": video_fmt,
        "video_mime": video_mime,
        "video_browser_playable": video_playable,
        "video_url": f"/api/reels/{reel_id}/video" if video_path else None,
        "download_video_url": f"/api/reels/{reel_id}/video?download=1" if video_path else None,
    }


def load_reel_video_bytes(reel_id: str) -> Tuple[bytes, str, str]:
    """Load a generated reel video (.webm or .mp4) from disk."""
    if not re.fullmatch(r"[a-f0-9-]{36}", reel_id or ""):
        raise HTTPException(status_code=400, detail="Invalid reel_id")
    for ext, mime in (("webm", "video/webm"), ("mp4", "video/mp4")):
        candidate = os.path.join(REELS_DIR, f"{reel_id}.{ext}")
        if os.path.isfile(candidate):
            with open(candidate, "rb") as f:
                return f.read(), mime, f"reel_{reel_id[:8]}.{ext}"
    raise HTTPException(status_code=404, detail="Reel video file not found")
