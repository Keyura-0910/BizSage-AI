"""
Temporary Diagnostic Routes for Render Outbound IP, Geolocation, and Gemini API Checks.
Logs HTTP status codes, model IDs, and outcomes without exposing secrets or receipt contents.
"""
import importlib.metadata
import logging
import os
import socket
from io import BytesIO
from typing import Any, Dict, List

import httpx
from fastapi import APIRouter
from PIL import Image, ImageDraw

from services.ocr_service import _get_gemini_config

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/diagnostics", tags=["diagnostics"])


def _safe_ip_lookup(url: str) -> Dict[str, Any]:
    try:
        resp = httpx.get(url, timeout=6.0, follow_redirects=True, headers={"User-Agent": "BizSage-Diag/1.0"})
        data: Any
        try:
            data = resp.json()
        except Exception:
            data = resp.text[:300]
        return {"url": url, "status_code": resp.status_code, "data": data}
    except Exception as exc:
        return {"url": url, "status_code": None, "error": f"{type(exc).__name__}: {exc}"}


def _build_tiny_test_png() -> bytes:
    """Create a tiny synthetic 96x48 PNG in memory for diagnostic vision verification."""
    img = Image.new("RGB", (96, 48), color="white")
    draw = ImageDraw.Draw(img)
    draw.text((8, 16), "TEST 42", fill="black")
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _extract_error_fields(exc: Exception) -> Dict[str, Any]:
    status_code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    status_text = getattr(exc, "status", None)
    msg = str(exc)
    return {
        "http_status": status_code,
        "error_status": status_text,
        "error_message": msg[:500],
    }


@router.get("/network")
def diagnose_outbound_network() -> Dict[str, Any]:
    """Identify Render server outbound public IP, geolocation, and Google API DNS families."""
    lookups = {
        "ipify_v4": _safe_ip_lookup("https://api.ipify.org?format=json"),
        "ipify_dual": _safe_ip_lookup("https://api64.ipify.org?format=json"),
        "ipinfo": _safe_ip_lookup("https://ipinfo.io/json"),
        "ipapi": _safe_ip_lookup("https://ipapi.co/json/"),
    }

    dns_records: List[Dict[str, str]] = []
    try:
        infos = socket.getaddrinfo("generativelanguage.googleapis.com", 443, type=socket.SOCK_STREAM)
        seen = set()
        for family, _, _, _, sockaddr in infos:
            addr = sockaddr[0]
            fam_name = "IPv6" if family == socket.AF_INET6 else "IPv4"
            key = (fam_name, addr)
            if key not in seen:
                seen.add(key)
                dns_records.append({"family": fam_name, "address": addr})
    except Exception as exc:
        dns_records.append({"error": f"{type(exc).__name__}: {exc}"})

    ipinfo_data = lookups["ipinfo"].get("data") if isinstance(lookups["ipinfo"].get("data"), dict) else {}
    ipapi_data = lookups["ipapi"].get("data") if isinstance(lookups["ipapi"].get("data"), dict) else {}
    logger.info(
        "Diagnostic network check | ipify_v4=%s | ipify_dual=%s | ipinfo_country=%s | ipinfo_region=%s | ipapi_country=%s",
        lookups["ipify_v4"].get("data"),
        lookups["ipify_dual"].get("data"),
        ipinfo_data.get("country"),
        ipinfo_data.get("region"),
        ipapi_data.get("country_code"),
    )

    return {
        "environment": os.getenv("ENVIRONMENT", "development"),
        "render_region": os.getenv("RENDER_REGION"),
        "outbound_ip_lookups": lookups,
        "google_api_dns": dns_records,
    }


@router.get("/gemini-test")
def diagnose_gemini_requests() -> Dict[str, Any]:
    """Run isolated text-only and synthetic-image Gemini diagnostic calls without exposing secrets."""
    api_key, model = _get_gemini_config()
    try:
        sdk_version = importlib.metadata.version("google-genai")
    except Exception:
        sdk_version = "unknown"

    if not api_key:
        logger.warning("Diagnostic Gemini check skipped: GEMINI_API_KEY not configured.")
        return {
            "configured": False,
            "sdk_version": sdk_version,
            "model": model,
            "error": "GEMINI_API_KEY is not set in environment.",
        }

    from google import genai
    from google.genai import types

    logging.getLogger("google.genai").setLevel(logging.ERROR)
    client = genai.Client(api_key=api_key)
    http_opts = getattr(getattr(client, "_api_client", None), "_http_options", None)
    base_url = getattr(http_opts, "base_url", "https://generativelanguage.googleapis.com/")
    api_version = getattr(http_opts, "api_version", "v1beta")

    # 1. Text-only SDK test
    text_result: Dict[str, Any]
    try:
        resp_text = client.models.generate_content(
            model=model,
            contents="Reply with exact word OK.",
            config=types.GenerateContentConfig(
                temperature=0.0,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        text_result = {
            "ok": True,
            "http_status": 200,
            "model": model,
            "response_preview": (resp_text.text or "").strip()[:100],
        }
        logger.info("Diagnostic Gemini text-only test | model=%s | http_status=200 | ok=True", model)
    except Exception as exc:
        err_info = _extract_error_fields(exc)
        text_result = {"ok": False, "model": model, **err_info}
        logger.warning(
            "Diagnostic Gemini text-only test failed | model=%s | http_status=%s | error=%s",
            model,
            err_info.get("http_status"),
            err_info.get("error_message"),
        )

    # 2. Image-based SDK test (synthetic image only, never user receipts)
    vision_result: Dict[str, Any]
    try:
        tiny_png = _build_tiny_test_png()
        resp_vis = client.models.generate_content(
            model=model,
            contents=[
                "Read the exact text in this test image.",
                types.Part.from_bytes(data=tiny_png, mime_type="image/png"),
            ],
            config=types.GenerateContentConfig(
                temperature=0.0,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
            ),
        )
        vision_result = {
            "ok": True,
            "http_status": 200,
            "model": model,
            "response_preview": (resp_vis.text or "").strip()[:100],
        }
        logger.info("Diagnostic Gemini image test | model=%s | http_status=200 | ok=True", model)
    except Exception as exc:
        err_info = _extract_error_fields(exc)
        vision_result = {"ok": False, "model": model, **err_info}
        logger.warning(
            "Diagnostic Gemini image test failed | model=%s | http_status=%s | error=%s",
            model,
            err_info.get("http_status"),
            err_info.get("error_message"),
        )

    # 3. Direct REST header/status check using x-goog-api-key (keeps key out of URLs)
    rest_result: Dict[str, Any]
    rest_url = f"{str(base_url).rstrip('/')}/{api_version}/models/{model}:generateContent"
    try:
        r_rest = httpx.post(
            rest_url,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
            json={"contents": [{"parts": [{"text": "Reply OK"}]}]},
            timeout=15.0,
        )
        rest_body: Any
        try:
            rest_body = r_rest.json()
        except Exception:
            rest_body = r_rest.text[:300]
        if r_rest.status_code == 200:
            rest_summary = "OK"
        else:
            rest_summary = rest_body
        rest_result = {
            "ok": r_rest.status_code == 200,
            "http_status": r_rest.status_code,
            "endpoint": f"{str(base_url).rstrip('/')}/{api_version}/models/{model}:generateContent",
            "response": rest_summary,
        }
        logger.info(
            "Diagnostic Gemini REST check | model=%s | http_status=%s | ok=%s",
            model,
            r_rest.status_code,
            r_rest.status_code == 200,
        )
    except Exception as exc:
        rest_result = {"ok": False, "http_status": None, "error": f"{type(exc).__name__}: {exc}"}

    return {
        "configured": True,
        "sdk_version": sdk_version,
        "model": model,
        "base_url": base_url,
        "api_version": api_version,
        "text_only_test": text_result,
        "image_vision_test": vision_result,
        "direct_rest_test": rest_result,
    }
