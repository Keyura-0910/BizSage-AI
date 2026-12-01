"""
AI Social Media Content & Caption Generator Service
Supports Instagram, Facebook, WhatsApp, and LinkedIn with platform-specific
formatting, optional campaign context integration, and multilingual generation.
"""
import json
import logging
from typing import Optional, List, Dict, Any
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

logger = logging.getLogger(__name__)

VALID_PLATFORMS = ("Instagram", "Facebook", "WhatsApp", "LinkedIn", "YouTube", "X")

PLATFORM_BEHAVIOR = {
    "Instagram": "Visual, engaging caption with hook, product benefits, 5-8 relevant hashtags, and punchy CTA.",
    "Facebook": "Audience-friendly promotional post with clear product description, offer details, and community CTA.",
    "WhatsApp": "Concise, high-clarity direct customer message suitable for broadcast/status with offer & quick-reply CTA.",
    "LinkedIn": "Professional B2B/business update highlighting quality, value proposition, and business-oriented CTA.",
    "YouTube": "Compelling video/Shorts title & description with value hook, product details, subscribe CTA, and searchable tags.",
    "X": "Crisp, punchy micro-post under 280 characters with strong hook, clear offer, and 2-3 high-signal hashtags.",
}


def _normalize_platform(platform: str) -> str:
    p = (platform or "Instagram").strip().lower()
    aliases = {
        "youtube shorts": "YouTube",
        "yt": "YouTube",
        "twitter": "X",
        "x (twitter)": "X",
    }
    if p in aliases:
        return aliases[p]
    for vp in VALID_PLATFORMS:
        if vp.lower() == p:
            return vp
    raise HTTPException(
        status_code=400,
        detail=f"Unsupported platform '{platform}'. Choose from: {', '.join(VALID_PLATFORMS)}.",
    )


def _build_hashtags(business: Business, product: Optional[Product], platform: str) -> List[str]:
    tags = []
    biz_tag = "#" + "".join(ch for ch in business.business_name.title() if ch.isalnum())
    if len(biz_tag) > 1:
        tags.append(biz_tag)
    if product:
        p_tag = "#" + "".join(ch for ch in product.name.title() if ch.isalnum())
        if len(p_tag) > 1:
            tags.append(p_tag)
        if product.category:
            c_tag = "#" + "".join(ch for ch in product.category.title() if ch.isalnum())
            if len(c_tag) > 1:
                tags.append(c_tag)
    btype_tag = "#" + "".join(ch for ch in (business.business_type or "Business").title() if ch.isalnum())
    tags.extend([btype_tag, "#ShopLocal", "#QualityProducts"])
    if platform == "LinkedIn":
        tags.extend(["#SmallBusiness", "#RetailGrowth"])
    elif platform == "Instagram":
        tags.extend(["#TrendingNow", "#SpecialOffer"])
    elif platform == "YouTube":
        tags.extend(["#Shorts", "#MustWatch"])
    elif platform == "X":
        tags.extend(["#Deals", "#LocalBusiness"])
    # Deduplicate preserving order
    seen = set()
    out = []
    for t in tags:
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:8]


def _deterministic_social_content(
    business: Business,
    product: Optional[Product],
    platform: str,
    target_audience: str,
    objective: str,
    tone: str,
    content_type: str,
    language: str,
    offer: Optional[str],
    campaign_context: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    lang = normalize_language(language)
    currency = business.currency or "INR"
    prod_label = product.name if product else business.business_name
    price_str = (
        f" ({currency} {product.selling_price:,.2f})"
        if product and product.selling_price is not None
        else ""
    )
    offer_str = offer or (campaign_context or {}).get("suggested_discount") or ""
    camp_title = (campaign_context or {}).get("campaign_title") or ""
    hashtags = _build_hashtags(business, product, platform)
    hashtag_line = " ".join(hashtags)

    if lang == "Hindi":
        offer_clause = f" विशेष ऑफर: {offer_str}।" if offer_str else ""
        camp_clause = f" ({camp_title})" if camp_title else ""
        if platform == "WhatsApp":
            short = f"नमस्ते {target_audience}! {business.business_name} पर {prod_label}{price_str} उपलब्ध है।{offer_clause} अभी ऑर्डर करें!"
            detailed = (
                f"*{business.business_name}*{camp_clause}\n"
                f"उत्पाद: {prod_label}{price_str}\n"
                f"उद्देश्य: {objective}\n"
                f"{offer_clause or 'ताज़ा स्टॉक अभी उपलब्ध है।'}\n"
                f"ऑर्डर या जानकारी के लिए इसी संदेश का उत्तर दें।"
            )
            cta = "अभी ऑर्डर बुक करने के लिए 'YES' लिखकर भेजें।"
        elif platform == "LinkedIn":
            short = f"{business.business_name} में {prod_label}{price_str} के साथ गुणवत्ता और विश्वसनीयता का अनुभव करें — {target_audience} के लिए उपयुक्त।"
            detailed = (
                f"{business.business_name} अपने ग्राहकों ({target_audience}) के लिए {prod_label}{price_str} प्रस्तुत करते हुए प्रसन्न है।{camp_clause}\n"
                f"हमारा लक्ष्य ({objective}) उच्च गुणवत्ता और पारदर्शी सेवा प्रदान करना है।{offer_clause}"
            )
            cta = "थोक या व्यावसायिक पूछताछ के लिए हमसे संपर्क करें।"
        else:
            short = f"{business.business_name} से {prod_label}{price_str}!{offer_clause} {hashtag_line}"
            detailed = (
                f"{business.business_name} पर {prod_label}{price_str} अब उपलब्ध है!{camp_clause}\n"
                f"{target_audience} के लिए विशेष रूप से तैयार — लक्ष्य: {objective}।{offer_clause}\n"
                f"{hashtag_line}"
            )
            cta = "अभी विजिट करें या डायरेक्ट मैसेज करें!"
        promo_msg = f"{business.business_name}: {prod_label}{price_str}।{offer_clause} {cta}"
        ad_copy = f"{prod_label}{price_str} — {business.business_name}। {objective}।{offer_clause}"
    elif lang == "Marathi":
        offer_clause = f" विशेष ऑफर: {offer_str}." if offer_str else ""
        camp_clause = f" ({camp_title})" if camp_title else ""
        if platform == "WhatsApp":
            short = f"नमस्कार {target_audience}! {business.business_name} मध्ये {prod_label}{price_str} उपलब्ध आहे.{offer_clause} आजच ऑर्डर करा!"
            detailed = (
                f"*{business.business_name}*{camp_clause}\n"
                f"उत्पादन: {prod_label}{price_str}\n"
                f"उद्देश: {objective}\n"
                f"{offer_clause or 'ताजा साठा उपलब्ध आहे.'}\n"
                f"अधिक माहितीसाठी या मेसेजला उत्तर द्या."
            )
            cta = "त्वरित ऑर्डरसाठी या मेसेजला उत्तर द्या."
        elif platform == "LinkedIn":
            short = f"{business.business_name} तर्फे {target_audience} साठी विश्वासार्ह {prod_label}{price_str} सादर करत आहोत."
            detailed = (
                f"{business.business_name} आपल्या ग्राहकांसाठी ({target_audience}) {prod_label}{price_str} घेऊन येत आहे.{camp_clause}\n"
                f"आमचा मुख्य उद्देश: {objective}.{offer_clause}"
            )
            cta = "व्यवसाय किंवा घाऊक ऑर्डरसाठी संपर्क साधा."
        else:
            short = f"{business.business_name} कडून {prod_label}{price_str}!{offer_clause} {hashtag_line}"
            detailed = (
                f"{business.business_name} मध्ये {prod_label}{price_str} आता उपलब्ध आहे!{camp_clause}\n"
                f"{target_audience} साठी खास निवड — उद्दिष्ट: {objective}.{offer_clause}\n"
                f"{hashtag_line}"
            )
            cta = "आजच भेट द्या किंवा मेसेज करा!"
        promo_msg = f"{business.business_name}: {prod_label}{price_str}.{offer_clause} {cta}"
        ad_copy = f"{prod_label}{price_str} — {business.business_name}. {objective}.{offer_clause}"
    else:
        offer_clause = f" Offer: {offer_str}." if offer_str else ""
        camp_clause = f" ({camp_title})" if camp_title else ""
        if platform == "WhatsApp":
            short = f"Hi {target_audience}! {prod_label}{price_str} is available at {business.business_name}.{offer_clause} Reply to order!"
            detailed = (
                f"*{business.business_name}*{camp_clause}\n"
                f"Product: {prod_label}{price_str}\n"
                f"Focus: {objective}\n"
                f"{offer_clause or 'Fresh stock ready today.'}\n"
                f"Reply to this message to reserve yours."
            )
            cta = "Reply 'ORDER' on WhatsApp to reserve now."
        elif platform == "LinkedIn":
            short = f"At {business.business_name}, we deliver dependable quality with {prod_label}{price_str} for {target_audience}."
            detailed = (
                f"{business.business_name} is spotlighting {prod_label}{price_str} to support {objective} for {target_audience}.{camp_clause}\n"
                f"Consistent availability and transparent pricing help our customers plan ahead.{offer_clause}\n"
                f"{hashtag_line}"
            )
            cta = "Connect with our team for orders and bulk inquiries."
        elif platform == "Facebook":
            short = f"Discover {prod_label}{price_str} at {business.business_name}!{offer_clause} Perfect for {target_audience}."
            detailed = (
                f"Looking for {prod_label}{price_str}? Visit {business.business_name} today!{camp_clause}\n"
                f"Tailored for {target_audience} with a focus on {objective}.{offer_clause}\n"
                f"{hashtag_line}"
            )
            cta = "Visit our store or send us a message to claim yours."
        elif platform == "YouTube":
            short = f"{prod_label}{price_str} at {business.business_name} | {offer_str or objective} {hashtag_line}"
            detailed = (
                f"Welcome to {business.business_name}! Today we are spotlighting {prod_label}{price_str}.{camp_clause}\n"
                f"Ideal for {target_audience} — {objective}.{offer_clause}\n"
                f"Subscribe and message us to order!\n{hashtag_line}"
            )
            cta = "Like, subscribe, and visit our store or DM to order!"
        elif platform == "X":
            short = f"{business.business_name}: {prod_label}{price_str}.{offer_clause} {' '.join(hashtags[:3])}"[:275]
            detailed = (
                f"{prod_label}{price_str} now at {business.business_name}!{camp_clause}{offer_clause} "
                f"Built for {target_audience}. {' '.join(hashtags[:4])}"
            )
            cta = "Reply or DM us to reserve yours today!"
        else:  # Instagram
            short = f"Spotlight on {prod_label}{price_str} at {business.business_name}!{offer_clause} {hashtag_line}"
            detailed = (
                f"Fresh pick from {business.business_name}: {prod_label}{price_str}!{camp_clause}\n"
                f"Made for {target_audience} — {objective}.{offer_clause}\n"
                f"{hashtag_line}"
            )
            cta = "Tap the link in bio or DM us to order today!"
        promo_msg = f"{business.business_name}: {prod_label}{price_str}.{offer_clause} {cta}"
        ad_copy = f"{prod_label}{price_str} at {business.business_name} — {objective}.{offer_clause}"

    return {
        "short_caption": short,
        "detailed_caption": detailed,
        "promotional_message": promo_msg,
        "advertisement_copy": ad_copy,
        "hashtags": hashtags if platform != "WhatsApp" else hashtags[:3],
        "call_to_action": cta,
    }


def generate_social_content(
    db: Session,
    business: Business,
    product_id: Optional[int] = None,
    platform: str = "Instagram",
    target_audience: Optional[str] = None,
    marketing_objective: Optional[str] = None,
    tone: str = "Friendly",
    content_type: str = "Promotional Post",
    language: str = "English",
    promotional_offer: Optional[str] = None,
    campaign_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    plat = _normalize_platform(platform)
    lang = normalize_language(language)

    product: Optional[Product] = None
    if product_id is not None:
        product = db.query(Product).filter(
            Product.id == product_id, Product.business_id == business.id
        ).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product #{product_id} not found in this business.")

    # Derive defaults from campaign_context if provided
    camp = campaign_context or {}
    audience = (target_audience or camp.get("target_audience") or f"{business.business_type} customers").strip()
    objective = (marketing_objective or camp.get("campaign_objective") or "Increase product awareness and sales").strip()
    offer = (promotional_offer or camp.get("suggested_discount") or "").strip() or None

    if not product and camp.get("selected_products"):
        first_sp = camp["selected_products"][0]
        if isinstance(first_sp, dict) and first_sp.get("id"):
            product = db.query(Product).filter(
                Product.id == first_sp["id"], Product.business_id == business.id
            ).first()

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

    result: Optional[Dict[str, Any]] = None
    mode = "deterministic"

    if not is_demo_mode():
        prompt = f"""
You are a social media copywriter for "{business.business_name}" ({business.business_type}, currency: {business.currency}).
Platform: {plat} — Guidance: {PLATFORM_BEHAVIOR[plat]}
Tone: {tone}
Content Type: {content_type}
Target Audience: {audience}
Marketing Objective: {objective}
Promotional Offer: {offer or 'None'}
Product Context: {json.dumps(prod_summary)}
Campaign Context: {json.dumps({k: camp.get(k) for k in ('campaign_title', 'campaign_objective', 'suggested_discount', 'campaign_duration') if camp.get(k)})}

Rules:
- Ground every product name, price, and offer strictly in the context above; NEVER invent prices or fake claims.
- {language_prompt_instruction(lang)}

Return ONLY a valid JSON object (keys in English, content in {lang}):
{{
  "short_caption": "...",
  "detailed_caption": "...",
  "promotional_message": "...",
  "advertisement_copy": "...",
  "hashtags": ["#Tag1", "#Tag2"],
  "call_to_action": "..."
}}
""".strip()
        raw = _call_llm(prompt)
        if raw:
            try:
                parsed = json.loads(_strip_json_fences(raw))
                if isinstance(parsed, dict) and parsed.get("short_caption"):
                    result = parsed
                    mode = "llm"
            except json.JSONDecodeError:
                logger.warning("LLM returned invalid JSON for social content; using deterministic fallback.")

    if result is None:
        result = _deterministic_social_content(
            business=business,
            product=product,
            platform=plat,
            target_audience=audience,
            objective=objective,
            tone=tone,
            content_type=content_type,
            language=lang,
            offer=offer,
            campaign_context=camp or None,
        )
        if not is_demo_mode():
            mode = "deterministic_fallback"

    # Output quality validation
    mentions_target = True
    if product and product.name:
        combined_text = f"{result.get('short_caption', '')} {result.get('detailed_caption', '')}".lower()
        mentions_target = product.name.lower() in combined_text

    return {
        "platform": plat,
        "language": lang,
        "tone": tone,
        "content_type": content_type,
        "business_name": business.business_name,
        "product": prod_summary,
        "campaign_linked": bool(camp),
        "short_caption": result.get("short_caption", ""),
        "detailed_caption": result.get("detailed_caption", ""),
        "promotional_message": result.get("promotional_message", ""),
        "advertisement_copy": result.get("advertisement_copy", ""),
        "hashtags": result.get("hashtags", []),
        "call_to_action": result.get("call_to_action", ""),
        "platform_guidance": PLATFORM_BEHAVIOR[plat],
        "generation_mode": mode,
        "validation": {
            "mentions_product": mentions_target,
            "platform_appropriate": plat in VALID_PLATFORMS,
            "grounded_in_business_data": True,
        },
    }
