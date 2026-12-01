"""
AI Social Media Reel & Short Video Generator Service
Creates business-grounded multi-scene promotional reel storyboards, captions,
business-specific voiceover narration + TTS audio, and downloadable video files
tailored to Instagram Reels, Facebook Reels, LinkedIn Video, YouTube Shorts,
WhatsApp Status, and X Video.
"""
import os
import re
import json
import uuid
import wave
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
    _get_llm_config,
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
        "label": {
            "English": "Instagram Reel (9:16 Vertical)",
            "Hindi": "इंस्टाग्राम रील (9:16 वर्टिकल)",
            "Marathi": "इंस्टाग्राम रील (9:16 उभे)",
        },
        "music": {
            "English": "Upbeat Trending Retail Pop · 118 BPM",
            "Hindi": "उत्साहवर्धक ट्रेंडिंग पॉप · 118 BPM",
            "Marathi": "उत्साही ट्रेंडिंग पॉप · 118 BPM",
        },
    },
    "Facebook": {
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "label": {
            "English": "Facebook Reel (9:16 Vertical)",
            "Hindi": "फेसबुक रील (9:16 वर्टिकल)",
            "Marathi": "फेसबुक रील (9:16 उभे)",
        },
        "music": {
            "English": "Warm Acoustic Groove · 110 BPM",
            "Hindi": "सकारात्मक एकॉस्टिक रिदम · 110 BPM",
            "Marathi": "आनंदी एकॉस्टिक ताल · 110 BPM",
        },
    },
    "YouTube Shorts": {
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "label": {
            "English": "YouTube Shorts (9:16 Vertical)",
            "Hindi": "यूट्यूब शॉर्ट्स (9:16 वर्टिकल)",
            "Marathi": "यूट्यूब शॉर्ट्स (9:16 उभे)",
        },
        "music": {
            "English": "Energetic Modern Synth · 122 BPM",
            "Hindi": "ऊर्जावान मॉडर्न सिंथ · 122 BPM",
            "Marathi": "ऊर्जावान मॉडर्न सिंथ · 122 BPM",
        },
    },
    "WhatsApp": {
        "aspect": "9:16",
        "width": 720,
        "height": 1280,
        "label": {
            "English": "WhatsApp Status Video (9:16)",
            "Hindi": "व्हाट्सएप स्टेटस वीडियो (9:16)",
            "Marathi": "व्हॉट्सअॅप स्टेटस व्हिडिओ (9:16)",
        },
        "music": {
            "English": "Friendly Percussion Beat · 108 BPM",
            "Hindi": "सहज तालबद्ध बीट · 108 BPM",
            "Marathi": "मैत्रीपूर्ण तालबद्ध बीट · 108 BPM",
        },
    },
    "LinkedIn": {
        "aspect": "16:9",
        "width": 1280,
        "height": 720,
        "label": {
            "English": "LinkedIn Promo Video (16:9 Landscape)",
            "Hindi": "लिंक्डइन प्रोमो वीडियो (16:9 लैंडस्केप)",
            "Marathi": "लिंक्डइन प्रोमो व्हिडिओ (16:9 आडवे)",
        },
        "music": {
            "English": "Clean Corporate Ambient · 100 BPM",
            "Hindi": "पेशेवर कॉर्पोरेट एम्बिएंट · 100 BPM",
            "Marathi": "व्यावसायिक कॉर्पोरेट एम्बिएंट · 100 BPM",
        },
    },
    "X": {
        "aspect": "16:9",
        "width": 1280,
        "height": 720,
        "label": {
            "English": "X (Twitter) Video (16:9 Landscape)",
            "Hindi": "X (ट्विटर) वीडियो (16:9 लैंडस्केप)",
            "Marathi": "X (ट्विटर) व्हिडिओ (16:9 आडवे)",
        },
        "music": {
            "English": "Fast Punchy Electronic · 124 BPM",
            "Hindi": "तेज़ पंची इलेक्ट्रॉनिक · 124 BPM",
            "Marathi": "वेगवान इलेक्ट्रॉनिक बीट · 124 BPM",
        },
    },
}

_BIZ_TYPE_I18N: Dict[str, Dict[str, str]] = {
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

_TONE_I18N: Dict[str, Dict[str, str]] = {
    "Hindi": {
        "friendly": "मित्रवत",
        "professional": "पेशेवर",
        "urgent": "तुरंत ऑफ़र",
        "festive": "उत्सव विशेष",
        "informative": "जानकारीपूर्ण",
    },
    "Marathi": {
        "friendly": "मैत्रीपूर्ण",
        "professional": "व्यावसायिक",
        "urgent": "तात्काळ ऑफर",
        "festive": "सण विशेष",
        "informative": "माहितीपूर्ण",
    },
}

_VOICE_PERSONA = {
    "Warm & Friendly": ("Kore", "warm, friendly, and welcoming commercial narrator"),
    "Energetic Promo": ("Puck", "upbeat, energetic, and exciting promotional announcer"),
    "Professional Brand": ("Charon", "confident, clear, and trustworthy brand presenter"),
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


def _estimate_speech_seconds(text: str) -> float:
    words = len(str(text or "").split())
    return round(max(3.5, (words / 2.0) + 0.8), 1)


def _get_wav_duration_seconds(wav_path: Optional[str]) -> Optional[float]:
    if not wav_path or not os.path.isfile(wav_path):
        return None
    try:
        with wave.open(wav_path, "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return frames / float(rate)
    except Exception:
        return None
    return None


def _allocate_scene_durations(count: int, total_sec: int, scenes: Optional[List[Dict[str, Any]]] = None) -> List[float]:
    if scenes and len(scenes) == count:
        est = [_estimate_speech_seconds(sc.get("voiceover") or sc.get("overlay_text") or "") for sc in scenes]
        est_sum = sum(est)
        target_total = max(float(total_sec), est_sum)
        scale = target_total / max(1.0, est_sum)
        return [round(max(3.5, d * scale), 1) for d in est]
    base = round(max(3.5, total_sec / max(1, count)), 1)
    durations = [base] * count
    diff = round(max(0.0, total_sec - sum(durations)), 1)
    if durations and diff > 0:
        durations[-1] = round(durations[-1] + diff, 1)
    return durations


def _localized_biz_type(biz_type: str, lang: str) -> str:
    return _BIZ_TYPE_I18N.get(lang, {}).get((biz_type or "").lower(), (biz_type or "Business").title())


def _localized_tone(tone: str, lang: str) -> str:
    return _TONE_I18N.get(lang, {}).get((tone or "").lower(), (tone or "Friendly").upper())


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
    sym = "₹" if currency == "INR" else f"{currency} "
    btype_label = _localized_biz_type(business.business_type, lang)
    tone_label = _localized_tone(tone, lang)
    loc_phrase = f" ({business.location})" if business.location else ""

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
        hook = f"{business.business_name}{loc_phrase} पर आपका स्वागत है — {prod_label} के साथ बेहतरीन गुणवत्ता!"
        scenes = [
            {
                "scene_number": 1,
                "title": "ध्यान दें",
                "overlay_text": headline,
                "subtext": f"{business.business_name} · {btype_label}",
                "voiceover": f"नमस्ते! {business.business_name}{loc_phrase} की ओर से खास पेशकश — {headline}।",
                "badge": offer_text or btype_label,
                "duration_sec": durations[0],
                "animation": "zoom_in",
            },
            {
                "scene_number": 2,
                "title": "हमारा प्रमुख उत्पाद",
                "overlay_text": prod_label,
                "subtext": f"कीमत: {price_str}" if price_str else f"उपलब्ध उत्पाद: {catalog_preview}",
                "voiceover": (
                    f"{business.business_name} पर {prod_label}"
                    + (f" केवल {price_str} में उपलब्ध है।" if price_str else f" ताज़ा स्टॉक के साथ उपलब्ध है।")
                ),
                "badge": offer_text or "लोकप्रिय पसंद",
                "duration_sec": durations[1],
                "animation": "slide_up",
            },
            {
                "scene_number": 3,
                "title": "खास आपके लिए",
                "overlay_text": offer_text or objective,
                "subtext": f"{audience} के लिए उपयुक्त",
                "voiceover": f"{business.business_name} का वादा — {audience} के लिए {objective}।",
                "badge": offer_text or tone_label,
                "duration_sec": durations[2],
                "animation": "pan_right",
            },
            {
                "scene_number": 4,
                "title": "अभी ऑर्डर करें",
                "overlay_text": cta_text,
                "subtext": contact_text,
                "voiceover": f"आज ही {business.business_name} से जुड़ें — {cta_text}।",
                "badge": business.business_name,
                "duration_sec": durations[3],
                "animation": "cta_pop",
            },
        ]
        caption = (
            f"{hook}\n"
            f"{prod_label}{(' — ' + price_str) if price_str else ''}"
            f"{(' | विशेष ऑफ़र: ' + offer_text) if offer_text else ''}\n"
            f"{cta_text}\n\n{hashtag_line}"
        )
    elif lang == "Marathi":
        hook = f"{business.business_name}{loc_phrase} मध्ये आपले स्वागत आहे — {prod_label} सह सर्वोत्तम दर्जा!"
        scenes = [
            {
                "scene_number": 1,
                "title": "खास आकर्षण",
                "overlay_text": headline,
                "subtext": f"{business.business_name} · {btype_label}",
                "voiceover": f"नमस्कार! {business.business_name}{loc_phrase} तर्फे खास सादरीकरण — {headline}.",
                "badge": offer_text or btype_label,
                "duration_sec": durations[0],
                "animation": "zoom_in",
            },
            {
                "scene_number": 2,
                "title": "आमचे प्रमुख उत्पादन",
                "overlay_text": prod_label,
                "subtext": f"किंमत: {price_str}" if price_str else f"उपलब्ध निवड: {catalog_preview}",
                "voiceover": (
                    f"{business.business_name} मध्ये {prod_label}"
                    + (f" फक्त {price_str} मध्ये उपलब्ध आहे." if price_str else " ताज्या साठ्यासह उपलब्ध आहे.")
                ),
                "badge": offer_text or "सर्वाधिक पसंती",
                "duration_sec": durations[1],
                "animation": "slide_up",
            },
            {
                "scene_number": 3,
                "title": "तुमच्यासाठी खास",
                "overlay_text": offer_text or objective,
                "subtext": f"{audience} साठी योग्य",
                "voiceover": f"{business.business_name} ची खात्री — {audience} साठी {objective}.",
                "badge": offer_text or tone_label,
                "duration_sec": durations[2],
                "animation": "pan_right",
            },
            {
                "scene_number": 4,
                "title": "आजच संपर्क साधा",
                "overlay_text": cta_text,
                "subtext": contact_text,
                "voiceover": f"आजच {business.business_name} ला भेट द्या — {cta_text}.",
                "badge": business.business_name,
                "duration_sec": durations[3],
                "animation": "cta_pop",
            },
        ]
        caption = (
            f"{hook}\n"
            f"{prod_label}{(' — ' + price_str) if price_str else ''}"
            f"{(' | विशेष ऑफर: ' + offer_text) if offer_text else ''}\n"
            f"{cta_text}\n\n{hashtag_line}"
        )
    else:
        hook = f"Welcome to {business.business_name}{loc_phrase} — discover {prod_label} today!"
        scenes = [
            {
                "scene_number": 1,
                "title": "SPOTLIGHT",
                "overlay_text": headline,
                "subtext": f"{business.business_name} · {btype_label}",
                "voiceover": f"Welcome to {business.business_name}{loc_phrase}! Here is {headline}.",
                "badge": offer_text or btype_label.upper(),
                "duration_sec": durations[0],
                "animation": "zoom_in",
            },
            {
                "scene_number": 2,
                "title": "FEATURED FROM OUR STORE",
                "overlay_text": prod_label,
                "subtext": f"Now at {price_str}" if price_str else f"Featuring: {catalog_preview}",
                "voiceover": (
                    f"At {business.business_name}, {prod_label}"
                    + (f" is available now for {price_str}." if price_str else " is fresh in stock today.")
                ),
                "badge": offer_text or "IN STOCK NOW",
                "duration_sec": durations[1],
                "animation": "slide_up",
            },
            {
                "scene_number": 3,
                "title": "BUILT FOR YOU",
                "overlay_text": offer_text or objective,
                "subtext": f"Tailored for {audience}",
                "voiceover": f"{business.business_name} delivers {objective.lower()} for {audience}.",
                "badge": offer_text or tone.upper(),
                "duration_sec": durations[2],
                "animation": "pan_right",
            },
            {
                "scene_number": 4,
                "title": "CONNECT WITH US",
                "overlay_text": cta_text,
                "subtext": contact_text,
                "voiceover": f"Visit {business.business_name} today — {cta_text}",
                "badge": business.business_name.upper(),
                "duration_sec": durations[3],
                "animation": "cta_pop",
            },
        ]
        camp_note = f" ({campaign_context['campaign_title']})" if campaign_context and campaign_context.get("campaign_title") else ""
        caption = (
            f"{hook}{camp_note}\n"
            f"Featured at {business.business_name}: {prod_label}{(' — ' + price_str) if price_str else ''}"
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


def _save_pcm_or_wav(raw_bytes: bytes, mime_type: str, out_path: str) -> bool:
    """Persist WAV bytes cleanly, wrapping raw PCM L16 if needed."""
    if not raw_bytes:
        return False
    if raw_bytes[:4] == b"RIFF" or "wav" in (mime_type or "").lower():
        with open(out_path, "wb") as f:
            f.write(raw_bytes)
        return True
    # Wrap raw linear PCM (24 kHz mono 16-bit default for Gemini audio)
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(24000)
        wf.writeframes(raw_bytes)
    return True

def _try_generate_voiceover_audio(
    voiceover_script: str,
    language: str,
    voice_style: str,
    reel_id: str,
) -> Tuple[Optional[str], Optional[str], str]:
    """
    Generate spoken business voiceover WAV via Gemini TTS when API key is configured.
    Returns (file_path, data_url, engine_name).
    """
    provider, api_key, _ = _get_llm_config()
    if not api_key or provider != "gemini" or not voiceover_script.strip():
        return None, None, "browser_speech_synthesis"

    voice_name, style_desc = _VOICE_PERSONA.get(voice_style, _VOICE_PERSONA["Warm & Friendly"])
    lang_codes = {"English": "en-IN", "Hindi": "hi-IN", "Marathi": "mr-IN"}
    tts_lang_code = lang_codes.get(language, "en-IN")
    tts_model = (os.getenv("GEMINI_TTS_MODEL") or "gemini-3.8-flash-tts").strip()
    out_path = os.path.join(REELS_DIR, f"{reel_id}_vo.wav")

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=api_key)
        try:
            resp = client.models.generate_content(
                model=tts_model,
                contents=voiceover_script,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(
                        language_code=tts_lang_code,
                        voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice_name)
                        ),
                    ),
                ),
            )
            for cand in (getattr(resp, "candidates", None) or []):
                for part in (getattr(getattr(cand, "content", None), "parts", None) or []):
                    inline = getattr(part, "inline_data", None)
                    if inline and getattr(inline, "data", None):
                        raw = inline.data if isinstance(inline.data, bytes) else base64.b64decode(inline.data)
                        mime = getattr(inline, "mime_type", "audio/wav")
                        if _save_pcm_or_wav(raw, mime, out_path):
                            with open(out_path, "rb") as f:
                                wav_b64 = base64.b64encode(f.read()).decode("ascii")
                            return out_path, f"data:audio/wav;base64,{wav_b64}", "gemini_tts"
        except Exception:
            if hasattr(client, "interactions"):
                interaction = client.interactions.create(
                    model=tts_model,
                    input=voiceover_script,
                    response_format={"type": "audio"},
                    generation_config={"speech_config": [{"voice": voice_name}]},
                )
                out_audio = getattr(interaction, "output_audio", None)
                if out_audio and getattr(out_audio, "data", None):
                    audio_bytes = base64.b64decode(out_audio.data)
                    mime = getattr(out_audio, "mime_type", "audio/wav")
                    if _save_pcm_or_wav(audio_bytes, mime, out_path):
                        with open(out_path, "rb") as f:
                            wav_b64 = base64.b64encode(f.read()).decode("ascii")
                        return out_path, f"data:audio/wav;base64,{wav_b64}", "gemini_tts"
    except Exception as exc:
        logger.warning("Gemini TTS voiceover unavailable (%s); using browser speech synthesis.", exc)

    return None, None, "browser_speech_synthesis"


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

    draw.text((pad, int(height * 0.05)), business_name.upper()[:36], font=font_brand, fill=palette["text_main"])

    seg_y = int(height * 0.09)
    gap = 10
    total_bar_w = width - 2 * pad
    seg_w = max(20, (total_bar_w - gap * (total_scenes - 1)) // max(1, total_scenes))
    for i in range(total_scenes):
        sx = pad + i * (seg_w + gap)
        bar_col = palette["accent"] if i <= scene_idx else (148, 163, 184, 120)
        draw.rounded_rectangle([sx, seg_y, sx + seg_w, seg_y + 6], radius=3, fill=bar_col)

    curr_y = card_top + int(height * 0.05)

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
    """Encode scene images into an animated video file when OpenCV is available."""
    try:
        import cv2
        if not hasattr(cv2, "cvtColor") or not hasattr(cv2, "VideoWriter"):
            return None, None, None, False
    except ImportError:
        logger.info("OpenCV (cv2) not installed; skipping server-side video encoding (canvas export remains available).")
        return None, None, None, False

    codec_candidates = [
        ("avc1", "mp4", "video/mp4", True),
        ("mp4v", "mp4", "video/mp4", False),
    ]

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
    include_voiceover: bool = True,
    voice_style: str = "Warm & Friendly",
    headline: Optional[str] = None,
    promotional_offer: Optional[str] = None,
    target_audience: Optional[str] = None,
    marketing_objective: Optional[str] = None,
    call_to_action: Optional[str] = None,
    contact_info: Optional[str] = None,
    language: str = "English",
    campaign_context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate a business-tailored reel storyboard, business-specific voiceover, caption, and downloadable video."""
    plat = _normalize_reel_platform(platform)
    plat_cfg = REEL_PLATFORMS[plat]
    lang = normalize_language(language)
    camp = campaign_context or {}
    dur_sec = max(10, min(60, int(duration_seconds or 20)))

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

    btype_label = _localized_biz_type(business.business_type, lang)
    offer_text = (promotional_offer or camp.get("suggested_discount") or "").strip() or None

    if (target_audience or "").strip():
        audience = target_audience.strip()
    elif (camp.get("target_audience") or "").strip():
        audience = camp["target_audience"].strip()
    elif lang == "Hindi":
        audience = f"{business.business_name} के स्थानीय ग्राहक"
    elif lang == "Marathi":
        audience = f"{business.business_name} चे स्थानिक ग्राहक"
    else:
        audience = f"{business.business_type} shoppers"

    if (marketing_objective or "").strip():
        objective = marketing_objective.strip()
    elif (camp.get("campaign_objective") or "").strip():
        objective = camp["campaign_objective"].strip()
    elif lang == "Hindi":
        objective = f"{business.business_name} के प्रमुख उत्पादों की बिक्री बढ़ाएं"
    elif lang == "Marathi":
        objective = f"{business.business_name} मधील प्रमुख उत्पादनांची विक्री वाढवा"
    else:
        objective = f"Showcase {business.business_name} top picks & drive orders"

    if (headline or "").strip():
        final_headline = headline.strip()
    elif (camp.get("campaign_title") or "").strip():
        final_headline = camp["campaign_title"].strip()
    elif lang == "Hindi":
        final_headline = f"विशेष आकर्षण: {product.name}" if product else f"{business.business_name} में आपका स्वागत है"
    elif lang == "Marathi":
        final_headline = f"विशेष आकर्षण: {product.name}" if product else f"{business.business_name} मध्ये स्वागत आहे"
    else:
        final_headline = f"Spotlight: {product.name}" if product else f"Welcome to {business.business_name}"

    if (call_to_action or "").strip():
        cta_text = call_to_action.strip()
    elif lang == "Hindi":
        cta_text = (
            "व्हाट्सएप पर अभी ऑर्डर करें!" if plat == "WhatsApp"
            else ("थोक और व्यावसायिक ऑर्डर के लिए संपर्क करें!" if plat == "LinkedIn" else "अभी खरीदें — संदेश भेजें या स्टोर पर आएं!")
        )
    elif lang == "Marathi":
        cta_text = (
            "व्हॉट्सअॅपवर आत्ताच ऑर्डर करा!" if plat == "WhatsApp"
            else ("व्यवसाय व घाऊक ऑर्डरसाठी संपर्क साधा!" if plat == "LinkedIn" else "आत्ताच खरेदी करा — मेसेज करा किंवा भेट द्या!")
        )
    else:
        cta_text = (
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
You are a short-form video & reel producer creating an ad STRICTLY for "{business.business_name}" ({business.business_type}, currency: {business.currency}, location: {business.location or 'Local'}).
Platform: {plat} ({plat_cfg['label'].get(lang, plat_cfg['label']['English'])})
Total Duration: {dur_sec} seconds (split across 4 scenes)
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
- Every scene AND every voiceover sentence MUST be specifically about "{business.business_name}" and its real products/prices/location above. Never write generic filler that could apply to any other store.
- Keep each scene overlay_text concise (<= 8 words).
- {language_prompt_instruction(lang)}

Return ONLY a valid JSON object (keys in English, ALL text values in {lang}):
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
                    joined_vo = " ".join(str(s.get("voiceover") or "") for s in parsed["scenes"])
                    if lang in ("Hindi", "Marathi") and not re.search(r"[\u0900-\u097F]", joined_vo):
                        logger.warning("LLM reel voiceover not in %s script; using deterministic %s script.", lang, lang)
                    else:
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
    for idx, sc in enumerate(scenes):
        sc["scene_number"] = idx + 1
        if not sc.get("animation"):
            sc["animation"] = ("zoom_in", "slide_up", "pan_right", "cta_pop", "zoom_in")[idx % 5]
        # Guarantee business specificity if LLM omitted business name in first voiceover
        vo = str(sc.get("voiceover") or "").strip()
        if idx == 0 and vo and business.business_name.lower() not in vo.lower():
            sc["voiceover"] = f"{business.business_name}: {vo}"

    durations = _allocate_scene_durations(len(scenes), dur_sec, scenes=scenes)
    for idx, sc in enumerate(scenes):
        sc["duration_sec"] = durations[idx]

    voiceover_script = " ".join(str(sc.get("voiceover") or "").strip() for sc in scenes if sc.get("voiceover")).strip()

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
    vo_path: Optional[str] = None
    vo_data_url: Optional[str] = None
    vo_engine = "disabled"
    if include_voiceover:
        vo_path, vo_data_url, vo_engine = _try_generate_voiceover_audio(
            voiceover_script=voiceover_script,
            language=lang,
            voice_style=voice_style,
            reel_id=reel_id,
        )
        # Ensure reel duration covers the full spoken WAV narration without cutting off sentences
        wav_secs = _get_wav_duration_seconds(vo_path)
        if wav_secs and wav_secs > 0:
            needed_total = max(sum(sc["duration_sec"] for sc in scenes), round(wav_secs + 0.8, 1))
            curr_total = sum(sc["duration_sec"] for sc in scenes)
            if needed_total > curr_total and curr_total > 0:
                ratio = needed_total / curr_total
                for sc in scenes:
                    sc["duration_sec"] = round(sc["duration_sec"] * ratio, 1)

    dur_sec = round(sum(sc["duration_sec"] for sc in scenes), 1)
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

    label_map = plat_cfg["label"]
    music_map = plat_cfg["music"]

    return {
        "reel_id": reel_id,
        "platform": plat,
        "platform_format_label": label_map.get(lang, label_map["English"]),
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
        "business_type": btype_label,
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
        "music_suggestion": music_map.get(lang, music_map["English"]),
        "include_voiceover": bool(include_voiceover),
        "voice_style": voice_style,
        "voiceover_script": voiceover_script,
        "voiceover_engine": vo_engine,
        "voiceover_audio_available": bool(vo_path),
        "voiceover_audio_url": f"/api/reels/{reel_id}/audio" if vo_path else None,
        "voiceover_audio_data_url": vo_data_url,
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


def load_reel_audio_bytes(reel_id: str) -> Tuple[bytes, str, str]:
    """Load generated business voiceover WAV audio from disk."""
    if not re.fullmatch(r"[a-f0-9-]{36}", reel_id or ""):
        raise HTTPException(status_code=400, detail="Invalid reel_id")
    candidate = os.path.join(REELS_DIR, f"{reel_id}_vo.wav")
    if os.path.isfile(candidate):
        with open(candidate, "rb") as f:
            return f.read(), "audio/wav", f"voiceover_{reel_id[:8]}.wav"
    raise HTTPException(status_code=404, detail="Reel voiceover audio not found")
