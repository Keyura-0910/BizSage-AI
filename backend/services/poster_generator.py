"""
AI Social Media Promotional Poster Generator Service
Generates real downloadable PNG/JPG promotional posters tailored to social media
platform dimensions, design style, business branding, product, offer, and CTA.

- Uses Google Imagen (google-genai SDK) for bespoke visual backgrounds when
  configured, and composites crisp branding/typography via Pillow.
- When no image-generation API key is configured or Imagen is unavailable,
  renders a full-resolution graphic poster programmatically via Pillow
  (never uses static placeholder URLs or HTML-only previews).
"""
import os
import re
import uuid
import base64
import logging
import textwrap
from io import BytesIO
from typing import Optional, Dict, Any, Tuple, List

from PIL import Image, ImageDraw, ImageFont, ImageFilter
from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import Business, Product
from services.ai_service import _get_llm_config, normalize_language

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTERS_DIR = os.path.join(BASE_DIR, "uploads", "posters")
os.makedirs(POSTERS_DIR, exist_ok=True)

POSTER_LAYOUTS: Dict[str, Dict[str, Any]] = {
    "instagram_post": {"platform": "Instagram", "width": 1080, "height": 1080, "aspect": "1:1", "label": "Instagram Post (1080×1080)"},
    "instagram_story": {"platform": "Instagram", "width": 1080, "height": 1920, "aspect": "9:16", "label": "Instagram Story (1080×1920)"},
    "facebook_post": {"platform": "Facebook", "width": 1200, "height": 630, "aspect": "16:9", "label": "Facebook Post (1200×630)"},
    "whatsapp_promo": {"platform": "WhatsApp", "width": 1080, "height": 1350, "aspect": "3:4", "label": "WhatsApp Promo (1080×1350)"},
    "linkedin_post": {"platform": "LinkedIn", "width": 1200, "height": 628, "aspect": "16:9", "label": "LinkedIn Post (1200×628)"},
    "youtube_thumbnail": {"platform": "YouTube", "width": 1280, "height": 720, "aspect": "16:9", "label": "YouTube Thumbnail (1280×720)"},
    "x_post": {"platform": "X", "width": 1200, "height": 675, "aspect": "16:9", "label": "X (Twitter) Post (1200×675)"},
}

DEFAULT_LAYOUT_FOR_PLATFORM = {
    "instagram": "instagram_post",
    "facebook": "facebook_post",
    "whatsapp": "whatsapp_promo",
    "linkedin": "linkedin_post",
    "youtube": "youtube_thumbnail",
    "youtube shorts": "instagram_story",
    "x": "x_post",
    "twitter": "x_post",
}

DESIGN_STYLES: Dict[str, Dict[str, Any]] = {
    "modern_gradient": {
        "label": "Modern Indigo",
        "bg_top": (30, 27, 75),
        "bg_bottom": (79, 70, 229),
        "card": (15, 23, 42, 215),
        "accent": (16, 185, 129),
        "badge_bg": (245, 158, 11),
        "badge_text": (15, 23, 42),
        "text_main": (255, 255, 255),
        "text_muted": (203, 213, 225),
    },
    "minimalist_studio": {
        "label": "Minimalist Studio",
        "bg_top": (248, 250, 252),
        "bg_bottom": (226, 232, 240),
        "card": (255, 255, 255, 235),
        "accent": (79, 70, 229),
        "badge_bg": (15, 23, 42),
        "badge_text": (255, 255, 255),
        "text_main": (15, 23, 42),
        "text_muted": (71, 85, 105),
    },
    "luxury_editorial": {
        "label": "Luxury Gold & Obsidian",
        "bg_top": (12, 12, 16),
        "bg_bottom": (38, 32, 24),
        "card": (20, 20, 26, 225),
        "accent": (217, 179, 98),
        "badge_bg": (217, 179, 98),
        "badge_text": (15, 15, 18),
        "text_main": (250, 246, 238),
        "text_muted": (200, 190, 170),
    },
    "vibrant_pop": {
        "label": "Vibrant Pop",
        "bg_top": (109, 40, 217),
        "bg_bottom": (236, 72, 153),
        "card": (17, 24, 39, 210),
        "accent": (34, 211, 238),
        "badge_bg": (250, 204, 21),
        "badge_text": (17, 24, 39),
        "text_main": (255, 255, 255),
        "text_muted": (226, 232, 240),
    },
    "festive_flyer": {
        "label": "Festive Celebration",
        "bg_top": (127, 29, 29),
        "bg_bottom": (180, 83, 9),
        "card": (42, 14, 14, 215),
        "accent": (251, 191, 36),
        "badge_bg": (251, 191, 36),
        "badge_text": (69, 10, 10),
        "text_main": (255, 251, 235),
        "text_muted": (253, 230, 138),
    },
}


def _has_devanagari(text: Optional[str]) -> bool:
    return bool(text and any("\u0900" <= ch <= "\u097F" for ch in text))


def _load_font(size: int, bold: bool = False, devanagari: bool = False) -> ImageFont.FreeTypeFont:
    dev_candidates = (
        [
            r"C:\Windows\Fonts\NirmalaB.ttf",
            r"C:\Windows\Fonts\Nirmala.ttf",
            r"C:\Windows\Fonts\mangalb.ttf",
            r"C:\Windows\Fonts\mangal.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
            "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\Nirmala.ttf",
            r"C:\Windows\Fonts\mangal.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
            "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
        ]
    )
    candidates = (dev_candidates if devanagari else []) + (
        [
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\segoeuib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\segoeui.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]
    )
    for path in candidates:
        if os.path.isfile(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _create_gradient_bg(width: int, height: int, top_rgb: Tuple[int, int, int], bot_rgb: Tuple[int, int, int]) -> Image.Image:
    base = Image.new("RGB", (width, height), top_rgb)
    draw = ImageDraw.Draw(base)
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(top_rgb[0] * (1 - t) + bot_rgb[0] * t)
        g = int(top_rgb[1] * (1 - t) + bot_rgb[1] * t)
        b = int(top_rgb[2] * (1 - t) + bot_rgb[2] * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    return base


def _try_generate_imagen_background(
    prompt: str,
    aspect_ratio: str,
) -> Optional[Image.Image]:
    """Attempt real image generation via Google GenAI Imagen when Gemini API key is configured."""
    provider, api_key, _ = _get_llm_config()
    if not api_key or provider != "gemini":
        return None
    env_model = (os.getenv("GEMINI_IMAGE_MODEL") or os.getenv("IMAGEN_MODEL") or "").strip()
    candidates = [m for m in (env_model, "gemini-nano-banana-2.1", "gemini-3.1-flash-lite-image") if m and "imagen-3.0" not in m]
    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        for img_model in candidates:
            try:
                resp = client.models.generate_content(
                    model=img_model,
                    contents=f"{prompt} Aspect ratio {aspect_ratio}.",
                    config=types.GenerateContentConfig(response_modalities=["IMAGE"]),
                )
                cands = getattr(resp, "candidates", None) or []
                for cand in cands:
                    parts = getattr(getattr(cand, "content", None), "parts", None) or []
                    for part in parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            return Image.open(BytesIO(inline.data)).convert("RGB")
            except Exception as exc:
                logger.info("AI image background skipped on %s (%s); using programmatic engine.", img_model, exc)
                if "429" in str(exc) or "RESOURCE_EXHAUSTED" in str(exc):
                    break
    except Exception as e:
        logger.info("AI image background unavailable (%s); rendering programmatic poster.", e)
    return None


def _draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    max_width: int,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, ...],
    line_spacing: int = 8,
    max_lines: int = 4,
) -> int:
    avg_char_w = max(8, font.getbbox("Ag")[2] // 2)
    wrap_chars = max(14, int(max_width / avg_char_w))
    lines = textwrap.wrap(text or "", width=wrap_chars)[:max_lines]
    curr_y = y
    for ln in lines:
        draw.text((x, curr_y), ln, font=font, fill=fill)
        bbox = font.getbbox(ln)
        curr_y += (bbox[3] - bbox[1]) + line_spacing
    return curr_y


def _render_poster_image(
    width: int,
    height: int,
    palette: Dict[str, Any],
    business_name: str,
    business_type: str,
    headline: str,
    product_line: Optional[str],
    offer_text: Optional[str],
    details_text: str,
    cta_text: str,
    contact_text: Optional[str],
    ai_bg: Optional[Image.Image] = None,
) -> Image.Image:
    if ai_bg is not None:
        bg = ai_bg.resize((width, height), Image.Resampling.LANCZOS).convert("RGBA")
        # Slight darken overlay for crisp typography contrast
        tint = Image.new("RGBA", (width, height), (10, 15, 28, 120))
        canvas = Image.alpha_composite(bg, tint)
    else:
        bg_rgb = _create_gradient_bg(width, height, palette["bg_top"], palette["bg_bottom"])
        canvas = bg_rgb.convert("RGBA")
        # Decorative soft geometric circles
        deco = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        d_draw = ImageDraw.Draw(deco)
        accent = palette["accent"]
        d_draw.ellipse(
            [int(width * 0.62), -int(height * 0.15), int(width * 1.15), int(height * 0.45)],
            fill=(accent[0], accent[1], accent[2], 55),
        )
        d_draw.ellipse(
            [-int(width * 0.2), int(height * 0.65), int(width * 0.35), int(height * 1.15)],
            fill=(accent[0], accent[1], accent[2], 45),
        )
        deco = deco.filter(ImageFilter.GaussianBlur(radius=18))
        canvas = Image.alpha_composite(canvas, deco)

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    pad = int(min(width, height) * 0.065)
    card_box = [pad, pad, width - pad, height - pad]
    draw.rounded_rectangle(card_box, radius=32, fill=palette["card"], outline=palette["accent"], width=3)

    inner_x = pad + int(width * 0.05)
    inner_w = width - 2 * inner_x
    scale = min(width, height) / 1080.0

    font_brand = _load_font(max(22, int(28 * scale)), bold=True, devanagari=_has_devanagari(business_name))
    font_sub = _load_font(max(16, int(20 * scale)), bold=False, devanagari=_has_devanagari(business_type) or _has_devanagari(contact_text))
    font_badge = _load_font(max(20, int(26 * scale)), bold=True, devanagari=_has_devanagari(offer_text))
    font_head = _load_font(max(32, int(52 * scale)), bold=True, devanagari=_has_devanagari(headline))
    font_prod = _load_font(max(22, int(30 * scale)), bold=True, devanagari=_has_devanagari(product_line))
    font_body = _load_font(max(18, int(24 * scale)), bold=False, devanagari=_has_devanagari(details_text))
    font_cta = _load_font(max(20, int(26 * scale)), bold=True, devanagari=_has_devanagari(cta_text))







    curr_y = pad + int(height * 0.05)

    # Brand header + type pill
    draw.text((inner_x, curr_y), business_name.upper(), font=font_brand, fill=palette["accent"])
    bbox_b = font_brand.getbbox(business_name.upper())
    curr_y += (bbox_b[3] - bbox_b[1]) + 8
    if business_type:
        draw.text((inner_x, curr_y), business_type.title(), font=font_sub, fill=palette["text_muted"])
        curr_y += int(30 * scale)

    # Offer / Discount pill badge
    if offer_text:
        curr_y += int(14 * scale)
        badge_txt = offer_text.upper()[:40]
        bb = font_badge.getbbox(badge_txt)
        bw = (bb[2] - bb[0]) + int(36 * scale)
        bh = (bb[3] - bb[1]) + int(22 * scale)
        draw.rounded_rectangle(
            [inner_x, curr_y, min(width - inner_x, inner_x + bw), curr_y + bh],
            radius=16,
            fill=palette["badge_bg"],
        )
        draw.text((inner_x + int(18 * scale), curr_y + int(10 * scale)), badge_txt, font=font_badge, fill=palette["badge_text"])
        curr_y += bh + int(24 * scale)
    else:
        curr_y += int(24 * scale)

    # Main Promotional Headline
    curr_y = _draw_wrapped_text(
        draw, headline, inner_x, curr_y, inner_w, font_head, palette["text_main"], line_spacing=int(10 * scale), max_lines=3
    )
    curr_y += int(16 * scale)

    # Product & Price Spotlight
    if product_line:
        curr_y = _draw_wrapped_text(
            draw, product_line, inner_x, curr_y, inner_w, font_prod, palette["accent"], line_spacing=int(6 * scale), max_lines=2
        )
        curr_y += int(12 * scale)

    # Promotional Details
    if details_text:
        curr_y = _draw_wrapped_text(
            draw, details_text, inner_x, curr_y, inner_w, font_body, palette["text_muted"], line_spacing=int(8 * scale), max_lines=3
        )

    # Bottom CTA button + Contact footer
    footer_y = height - pad - int(height * 0.14)
    cta_label = cta_text[:48]
    cb = font_cta.getbbox(cta_label)
    cw = min(inner_w, (cb[2] - cb[0]) + int(56 * scale))
    ch = (cb[3] - cb[1]) + int(28 * scale)
    cta_y = max(curr_y + int(18 * scale), footer_y - ch - int(18 * scale))
    if cta_y + ch < height - pad - 20:
        draw.rounded_rectangle(
            [inner_x, cta_y, inner_x + cw, cta_y + ch],
            radius=20,
            fill=palette["accent"],
        )
        draw.text((inner_x + int(26 * scale), cta_y + int(12 * scale)), cta_label, font=font_cta, fill=(15, 23, 42))

    if contact_text:
        draw.text((inner_x, height - pad - int(38 * scale)), contact_text[:72], font=font_sub, fill=palette["text_muted"])

    final = Image.alpha_composite(canvas, overlay).convert("RGB")
    return final


def generate_promotional_poster(
    db: Session,
    business: Business,
    product_id: Optional[int] = None,
    platform: str = "Instagram",
    layout: Optional[str] = None,
    style: str = "modern_gradient",
    headline: Optional[str] = None,
    promotional_offer: Optional[str] = None,
    target_audience: Optional[str] = None,
    marketing_objective: Optional[str] = None,
    call_to_action: Optional[str] = None,
    contact_info: Optional[str] = None,
    language: str = "English",
    campaign_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate and persist a real PNG promotional poster image on disk."""
    lang = normalize_language(language)
    camp = campaign_context or {}

    layout_key = (layout or "").strip().lower()
    if not layout_key:
        layout_key = DEFAULT_LAYOUT_FOR_PLATFORM.get((platform or "instagram").strip().lower(), "instagram_post")
    if layout_key not in POSTER_LAYOUTS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported poster layout '{layout_key}'. Valid: {', '.join(POSTER_LAYOUTS.keys())}",
        )
    layout_cfg = POSTER_LAYOUTS[layout_key]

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

    currency = business.currency or "INR"
    sym = "Rs. " if currency == "INR" else f"{currency} "
    product_line = None
    if product:
        price_part = f" — {sym}{product.selling_price:,.2f}" if product.selling_price is not None else ""
        product_line = f"{product.name}{price_part}"

    _BIZ_TYPE_I18N = {
        "Hindi": {
            "grocery": "किराना स्टोर",
            "clothing": "कपड़ों का शोरूम",
            "restaurant": "रेस्टोरेंट",
            "retail": "रिटेल स्टोर",
            "other": "व्यापार",
        },
        "Marathi": {
            "grocery": "किराणा दुकान",
            "clothing": "कपड्यांचे दालन",
            "restaurant": "रेस्टॉरंट",
            "retail": "रिटेल दुकान",
            "other": "व्यवसाय",
        },
    }
    btype_display = _BIZ_TYPE_I18N.get(lang, {}).get((business.business_type or "").lower(), business.business_type)

    offer_text = (promotional_offer or camp.get("suggested_discount") or "").strip() or None
    if (headline or "").strip():
        final_headline = headline.strip()
    elif (camp.get("campaign_title") or "").strip():
        final_headline = camp["campaign_title"].strip()
    elif lang == "Hindi":
        final_headline = f"विशेष आकर्षण: {product.name}" if product else f"{business.business_name} पर खास ऑफ़र"
    elif lang == "Marathi":
        final_headline = f"विशेष आकर्षण: {product.name}" if product else f"{business.business_name} मध्ये खास सवलत"
    else:
        final_headline = f"Spotlight: {product.name}" if product else f"Special Deals at {business.business_name}"
    audience = (target_audience or camp.get("target_audience") or "").strip()
    objective = (marketing_objective or camp.get("campaign_objective") or "").strip()

    detail_parts: List[str] = []
    if objective:
        detail_parts.append(objective)
    if audience:
        prefix = "लक्ष्य:" if lang == "Hindi" else ("ग्राहक:" if lang == "Marathi" else "For:")
        detail_parts.append(f"{prefix} {audience}")
    if camp.get("campaign_duration"):
        v_prefix = "अवधि:" if lang == "Hindi" else ("कालावधी:" if lang == "Marathi" else "Valid:")
        detail_parts.append(f"{v_prefix} {camp['campaign_duration']}")
    if detail_parts:
        details_text = " · ".join(detail_parts)
    elif lang == "Hindi":
        details_text = f"{business.business_name} पर गुणवत्तापूर्ण {btype_display} उत्पाद अब उपलब्ध हैं।"
    elif lang == "Marathi":
        details_text = f"{business.business_name} मध्ये दर्जेदार {btype_display} उत्पादने आता उपलब्ध आहेत."
    else:
        details_text = f"Fresh quality {business.business_type} essentials available now."

    if (call_to_action or "").strip():
        cta_text = call_to_action.strip()
    elif lang == "Hindi":
        cta_text = "व्हाट्सएप पर अभी ऑर्डर करें" if layout_cfg["platform"] == "WhatsApp" else "अभी संपर्क करें या स्टोर पर आएं"
    elif lang == "Marathi":
        cta_text = "व्हॉट्सअॅपवर आत्ताच ऑर्डर करा" if layout_cfg["platform"] == "WhatsApp" else "आजच संपर्क साधा किंवा भेट द्या"
    else:
        cta_text = "Order on WhatsApp Now" if layout_cfg["platform"] == "WhatsApp" else "Visit Us or Message to Order"
    contact_text = (contact_info or "").strip() or (
        f"{business.business_name} · {business.location}" if business.location else business.business_name
    )

    imagen_prompt = (
        f"Clean commercial advertising background visual for {business.business_name} ({business.business_type}), "
        f"featuring {product.name if product else business.business_type} theme, style {palette['label']}, "
        f"modern lighting, no embedded text, leaving clean dark space for promotional overlay."
    )
    ai_bg = _try_generate_imagen_background(imagen_prompt, layout_cfg["aspect"])
    source = "gemini_imagen_composed" if ai_bg is not None else "programmatic_poster_engine"

    img = _render_poster_image(
        width=layout_cfg["width"],
        height=layout_cfg["height"],
        palette=palette,
        business_name=business.business_name,
        business_type=btype_display,
        headline=final_headline,
        product_line=product_line,
        offer_text=offer_text,
        details_text=details_text,
        cta_text=cta_text,
        contact_text=contact_text,
        ai_bg=ai_bg,
    )

    poster_id = str(uuid.uuid4())
    png_path = os.path.join(POSTERS_DIR, f"{poster_id}.png")
    img.save(png_path, format="PNG", optimize=True)

    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    return {
        "poster_id": poster_id,
        "platform": layout_cfg["platform"],
        "layout": layout_key,
        "layout_label": layout_cfg["label"],
        "style": style_key,
        "style_label": palette["label"],
        "width": layout_cfg["width"],
        "height": layout_cfg["height"],
        "language": lang,
        "business_name": business.business_name,
        "product_name": product.name if product else None,
        "headline": final_headline,
        "offer": offer_text,
        "call_to_action": cta_text,
        "contact_info": contact_text,
        "source": source,
        "campaign_linked": bool(camp),
        "image_url": f"/api/posters/{poster_id}/image",
        "download_png_url": f"/api/posters/{poster_id}/image?format=png&download=1",
        "download_jpg_url": f"/api/posters/{poster_id}/image?format=jpg&download=1",
        "image_data_url": f"data:image/png;base64,{b64}",
    }


def load_poster_bytes(poster_id: str, fmt: str = "png") -> Tuple[bytes, str, str]:
    """Load a generated poster from disk and encode as PNG or JPG."""
    if not re.fullmatch(r"[a-f0-9-]{36}", poster_id or ""):
        raise HTTPException(status_code=400, detail="Invalid poster_id")
    png_path = os.path.join(POSTERS_DIR, f"{poster_id}.png")
    if not os.path.isfile(png_path):
        raise HTTPException(status_code=404, detail="Poster image not found")

    fmt_low = (fmt or "png").lower().strip()
    if fmt_low in ("jpg", "jpeg"):
        with Image.open(png_path) as im:
            buf = BytesIO()
            im.convert("RGB").save(buf, format="JPEG", quality=92)
            return buf.getvalue(), "image/jpeg", f"poster_{poster_id[:8]}.jpg"

    with open(png_path, "rb") as f:
        return f.read(), "image/png", f"poster_{poster_id[:8]}.png"
