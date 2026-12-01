"""
Additional Features Test Suite (Features 1-9).
Preserves existing test_receipts_and_bi.py untouched and tests:
  1. Campaign generation
  2. Campaign budget & allocation validation
  3. Inventory-aware campaign recommendations
  4. Instagram caption generation
  5. Facebook content generation
  6. WhatsApp message generation
  7. LinkedIn content generation
  8. Campaign-to-content integration
  9. English generation
 10. Hindi generation
 11. Marathi generation
 12. Handwritten record extraction
 13. Purchase recording
 14. Purchase-related inventory updates & duplicate prevention
 15. Consolidated report integration
"""
import os
import sys
import json
from datetime import date
from unittest.mock import patch, MagicMock

import numpy as np
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

TEST_DB_PATH = os.path.join(BACKEND_DIR, "tests", "test_additional.db")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["SECRET_KEY"] = "test_only_secret_key_not_for_prod"
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("LLM_API_KEY", None)

from database import Base, create_tables, engine as app_engine  # noqa: E402
from main import app  # noqa: E402
from services import ocr_service  # noqa: E402


def _make_handwritten_png() -> bytes:
    img = Image.new("RGB", (640, 480), color=(248, 245, 235))
    draw = ImageDraw.Draw(img)
    draw.text((40, 40), "Handwritten Note - 28/11/2026", fill=(40, 45, 70))
    draw.text((40, 90), "Rice 2 kg  120.00", fill=(40, 45, 70))
    draw.text((40, 140), "Total 120.00", fill=(40, 45, 70))
    import io
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture(scope="module")
def client():
    app_engine.dispose()
    Base.metadata.drop_all(bind=app_engine)
    create_tables()
    with TestClient(app) as c:
        yield c
    app_engine.dispose()
    for ext in ("", "-wal", "-shm"):
        p = TEST_DB_PATH + ext
        if os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass


@pytest.fixture(scope="module")
def ctx(client):
    reg = client.post("/api/auth/register", json={
        "name": "Feature Tester",
        "email": "features@example.com",
        "password": "password1234",
    })
    assert reg.status_code == 200, reg.text
    headers = {"Authorization": f"Bearer {reg.json()['token']}"}

    biz = client.post(
        "/api/businesses",
        json={"business_name": "Sahyadri Mart", "business_type": "grocery", "currency": "INR"},
        headers=headers,
    ).json()
    biz_id = biz["id"]

    p1 = client.post(
        f"/api/businesses/{biz_id}/products",
        headers=headers,
        json={"name": "Indrayani Rice", "category": "Grains", "unit": "kg", "selling_price": 85.0, "cost_price": 60.0, "current_stock": 50.0, "reorder_level": 10.0},
    ).json()
    p2 = client.post(
        f"/api/businesses/{biz_id}/products",
        headers=headers,
        json={"name": "Cold Pressed Oil", "category": "Oils", "unit": "litre", "selling_price": 220.0, "cost_price": 170.0, "current_stock": 0.0, "reorder_level": 5.0},
    ).json()

    # Add a sale and an operating expense
    client.post(
        f"/api/businesses/{biz_id}/transactions",
        headers=headers,
        json={"date": date.today().isoformat(), "type": "sale", "product_id": p1["id"], "product_name": p1["name"], "category": "Grains", "quantity": 4, "unit_price": 85.0, "total_amount": 340.0},
    )
    client.post(
        f"/api/businesses/{biz_id}/expenses",
        headers=headers,
        json={"date": date.today().isoformat(), "category": "Rent", "description": "Shop Rent", "amount": 5000.0},
    )

    return {"headers": headers, "biz_id": biz_id, "stocked_prod": p1, "oos_prod": p2}


# ─────────────────── 1-3. Campaigns & Validation ───────────────────

def test_campaign_generation_and_inventory_awareness(client, ctx):
    res = client.post(
        f"/api/businesses/{ctx['biz_id']}/campaigns/generate",
        headers=ctx["headers"],
        json={
            "product_ids": [ctx["stocked_prod"]["id"], ctx["oos_prod"]["id"]],
            "discount_pct": 12,
            "budget": 1500,
            "duration_days": 14,
            "channels": ["Instagram", "WhatsApp"],
            "language": "English",
        },
    )
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["campaign_title"]
    assert data["validation"]["advisory_only"] is True
    assert data["estimated_impact"]["is_estimate"] is True
    # Zero-stock product must trigger insufficient stock warning
    insufficient_names = [p["name"] for p in data["validation"]["insufficient_stock_products"]]
    assert "Cold Pressed Oil" in insufficient_names
    assert data["validation"]["status"] == "warning"


def test_campaign_budget_and_product_validation(client, ctx):
    # Allocations exceed budget -> 400
    r_over = client.post(
        f"/api/businesses/{ctx['biz_id']}/campaigns/generate",
        headers=ctx["headers"],
        json={
            "product_ids": [ctx["stocked_prod"]["id"]],
            "budget": 500,
            "channel_allocations": {"Instagram": 400, "WhatsApp": 300},
        },
    )
    assert r_over.status_code == 400

    # Non-existent product -> 404
    r_missing = client.post(
        f"/api/businesses/{ctx['biz_id']}/campaigns/generate",
        headers=ctx["headers"],
        json={"product_ids": [999999]},
    )
    assert r_missing.status_code == 404


# ─────────────────── 4-8. Social Media Platforms & Campaign Link ───────────────────

@pytest.mark.parametrize("platform", ["Instagram", "Facebook", "WhatsApp", "LinkedIn"])
def test_social_platforms_and_campaign_integration(client, ctx, platform):
    camp = client.post(
        f"/api/businesses/{ctx['biz_id']}/campaigns/generate",
        headers=ctx["headers"],
        json={"product_ids": [ctx["stocked_prod"]["id"]], "discount_pct": 15, "budget": 1000},
    ).json()

    res = client.post(
        f"/api/businesses/{ctx['biz_id']}/social/generate",
        headers=ctx["headers"],
        json={
            "product_id": ctx["stocked_prod"]["id"],
            "platform": platform,
            "tone": "Friendly",
            "language": "English",
            "campaign_context": camp,
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["platform"] == platform
    assert body["campaign_linked"] is True
    assert "Indrayani Rice" in body["short_caption"]
    assert body["call_to_action"]
    assert body["validation"]["mentions_product"] is True


# ─────────────────── 9-11. Multilingual AI Generation (English, Hindi, Marathi) ───────────────────

def test_multilingual_ai_chat_insights_campaign_and_social(client, ctx):
    biz_id = ctx["biz_id"]
    hdrs = ctx["headers"]

    # English
    c_en = client.post("/api/chat", headers=hdrs, json={"business_id": biz_id, "message": "Which products generated the highest revenue?", "language": "English"}).json()
    assert c_en["language"] == "English"
    assert "Indrayani Rice" in c_en["reply"]

    # Hindi
    c_hi = client.post("/api/chat", headers=hdrs, json={"business_id": biz_id, "message": "Which products generated the highest revenue?", "language": "Hindi"}).json()
    assert c_hi["language"] == "Hindi"
    assert "Indrayani Rice" in c_hi["reply"]
    assert any("\u0900" <= ch <= "\u097F" for ch in c_hi["reply"])  # Devanagari script

    # Marathi
    c_mr = client.post("/api/chat", headers=hdrs, json={"business_id": biz_id, "message": "Which products generated the highest revenue?", "language": "Marathi"}).json()
    assert c_mr["language"] == "Marathi"
    assert "Indrayani Rice" in c_mr["reply"]
    assert any("\u0900" <= ch <= "\u097F" for ch in c_mr["reply"])

    # Multilingual Campaign + Social in Hindi & Marathi
    for lang in ("Hindi", "Marathi"):
        camp = client.post(
            f"/api/businesses/{biz_id}/campaigns/generate",
            headers=hdrs,
            json={"product_ids": [ctx["stocked_prod"]["id"]], "language": lang},
        ).json()
        assert camp["language"] == lang
        assert any("\u0900" <= ch <= "\u097F" for ch in camp["campaign_title"])

        soc = client.post(
            f"/api/businesses/{biz_id}/social/generate",
            headers=hdrs,
            json={"product_id": ctx["stocked_prod"]["id"], "platform": "WhatsApp", "language": lang},
        ).json()
        assert soc["language"] == lang
        assert any("\u0900" <= ch <= "\u097F" for ch in soc["short_caption"])


# ─────────────────── 12. Handwritten Record Extraction ───────────────────

def test_handwritten_record_extraction(client, ctx, monkeypatch):
    png = _make_handwritten_png()
    # Verify handwriting preprocessing path runs cleanly
    prep = ocr_service.preprocess_receipt_image(png, document_type="handwritten")
    assert "handwriting_bilateral_denoise" in prep["steps"]
    assert "handwriting_stroke_consolidation" in prep["steps"]

    # Verify /api/receipts/process with document_type=handwritten flags needs_review=True
    monkeypatch.setenv("GEMINI_API_KEY", "fake-handwriting-key")
    mock_resp = MagicMock()
    mock_resp.text = json.dumps({
        "merchant_name": None,
        "receipt_number": None,
        "transaction_date": "2026-11-28",
        "transaction_time": None,
        "transaction_type": "sale",
        "currency": "INR",
        "subtotal": 120.0,
        "tax": 0.0,
        "discount": 0.0,
        "total_amount": 120.0,
        "payment_method": None,
        "items": [
            {"product_name": "Indrayani Rice", "quantity": 2, "unit_price": 60.0, "total_price": 120.0, "category": "Grains", "confidence": 65}
        ],
        "raw_ocr_text": "28/11/2026 Rice 2kg 120",
        "overall_confidence": 65,
    })
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp

    with patch("google.genai.Client", return_value=mock_client):
        res = client.post(
            "/api/receipts/process",
            headers=ctx["headers"],
            data={"business_id": str(ctx["biz_id"]), "document_type": "handwritten"},
            files={"file": ("handwritten_bill.png", png, "image/png")},
        )
    assert res.status_code == 200, res.text
    sd = res.json()["structured_data"]
    assert sd["document_type"] == "handwritten"
    assert sd["is_handwritten"] is True
    assert sd["needs_review"] is True
    assert sd["merchant_name"] is None  # did not invent missing merchant


# ─────────────────── 13-14. Purchase Management & Inventory Consistency ───────────────────

def test_purchase_recording_inventory_update_and_expense_separation(client, ctx):
    biz_id = ctx["biz_id"]
    hdrs = ctx["headers"]
    prod_id = ctx["oos_prod"]["id"]

    # Unconfirmed purchase must be rejected
    unconf = client.post(
        "/api/purchases",
        headers=hdrs,
        json={
            "business_id": biz_id,
            "product_id": prod_id,
            "product_name": "Cold Pressed Oil",
            "date": date.today().isoformat(),
            "quantity": 10,
            "unit_cost": 170.0,
            "confirmed": False,
        },
    )
    assert unconf.status_code == 400

    # Confirmed purchase increments inventory from 0 -> 10
    payload = {
        "business_id": biz_id,
        "product_id": prod_id,
        "product_name": "Cold Pressed Oil",
        "supplier_name": "Kokan Mills",
        "invoice_number": "SUP-2026-77",
        "date": date.today().isoformat(),
        "quantity": 10,
        "unit_cost": 170.0,
        "confirmed": True,
    }
    p_res = client.post("/api/purchases", headers=hdrs, json=payload)
    assert p_res.status_code == 200, p_res.text
    assert p_res.json()["product_stock"] == 10.0

    # Duplicate invoice prevention -> 409
    dup_res = client.post("/api/purchases", headers=hdrs, json=payload)
    assert dup_res.status_code == 409

    # Operating expenses remain 5000 (separate from 1700 purchase COGS)
    ov = client.get("/api/analytics/overview", headers=hdrs, params={"business_id": biz_id}).json()
    assert ov["summary"]["total_expenses"] == 5000.0
    assert ov["summary"]["estimated_cogs"] == 1700.0


# ─────────────────── 15. Consolidated Report Integration ───────────────────

def test_consolidated_report_integration(client, ctx):
    res = client.get(
        f"/api/businesses/{ctx['biz_id']}/reports/full",
        headers=ctx["headers"],
        params={"language": "Marathi"},
    )
    assert res.status_code == 200, res.text
    rep = res.json()
    assert rep["language"] == "Marathi"
    assert "summary" in rep
    assert "purchase_summary" in rep
    assert rep["purchase_summary"]["total_purchase_expenditure"] == 1700.0
    assert "inventory_overview" in rep
    assert "least_selling_products" in rep
    assert "campaign_recommendation" in rep
    assert "social_content_suggestion" in rep
    assert rep["social_content_suggestion"]["language"] == "Marathi"


# ─────────────────── 16. Promotional Poster Generation & Download ───────────────────

@pytest.mark.parametrize(
    "layout,expected_w,expected_h",
    [
        ("instagram_post", 1080, 1080),
        ("instagram_story", 1080, 1920),
        ("facebook_post", 1200, 630),
        ("whatsapp_promo", 1080, 1350),
    ],
)
def test_poster_generation_layouts_and_download(client, ctx, layout, expected_w, expected_h):
    biz_id = ctx["biz_id"]
    hdrs = ctx["headers"]

    res = client.post(
        f"/api/businesses/{biz_id}/posters/generate",
        headers=hdrs,
        json={
            "product_id": ctx["stocked_prod"]["id"],
            "layout": layout,
            "style": "luxury_editorial",
            "promotional_offer": "20% OFF",
            "contact_info": "@sahyadrimart · +91-98000-00000",
        },
    )
    assert res.status_code == 200, res.text
    p = res.json()
    assert p["width"] == expected_w
    assert p["height"] == expected_h
    assert p["business_name"] == "Sahyadri Mart"
    assert p["product_name"] == "Indrayani Rice"
    assert p["offer"] == "20% OFF"
    assert p["image_data_url"].startswith("data:image/png;base64,")

    # Verify PNG download endpoint returns real PNG bytes
    dl_png = client.get(p["download_png_url"])
    assert dl_png.status_code == 200
    assert dl_png.headers["content-type"] == "image/png"
    assert dl_png.content.startswith(b"\x89PNG\r\n\x1a\n")

    # Verify JPG download endpoint returns real JPEG bytes
    dl_jpg = client.get(p["download_jpg_url"])
    assert dl_jpg.status_code == 200
    assert dl_jpg.headers["content-type"] == "image/jpeg"
    assert dl_jpg.content.startswith(b"\xff\xd8\xff")


def test_campaign_to_poster_integration(client, ctx):
    biz_id = ctx["biz_id"]
    hdrs = ctx["headers"]

    camp = client.post(
        f"/api/businesses/{biz_id}/campaigns/generate",
        headers=hdrs,
        json={"product_ids": [ctx["stocked_prod"]["id"]], "discount_pct": 18, "budget": 1200},
    ).json()

    poster = client.post(
        f"/api/businesses/{biz_id}/posters/generate",
        headers=hdrs,
        json={
            "platform": "Instagram",
            "style": "vibrant_pop",
            "campaign_context": camp,
        },
    )
    assert poster.status_code == 200, poster.text
    data = poster.json()
    assert data["campaign_linked"] is True
    assert data["headline"] == camp["campaign_title"]
    assert data["offer"] == camp["suggested_discount"]
    assert data["product_name"] == "Indrayani Rice"


# ─────────────────── 17. Reel & Video Generation ───────────────────

@pytest.mark.parametrize(
    "platform,expected_aspect,expected_w,expected_h",
    [
        ("Instagram", "9:16", 720, 1280),
        ("Facebook", "9:16", 720, 1280),
        ("YouTube Shorts", "9:16", 720, 1280),
        ("LinkedIn", "16:9", 1280, 720),
    ],
)
def test_reel_generation_platforms_and_business_grounding(client, ctx, platform, expected_aspect, expected_w, expected_h):
    biz_id = ctx["biz_id"]
    hdrs = ctx["headers"]

    res = client.post(
        f"/api/businesses/{biz_id}/reels/generate",
        headers=hdrs,
        json={
            "product_id": ctx["stocked_prod"]["id"],
            "platform": platform,
            "style": "modern_gradient",
            "duration_seconds": 15,
            "promotional_offer": "15% OFF",
        },
    )
    assert res.status_code == 200, res.text
    r = res.json()
    assert r["platform"] == platform
    assert r["aspect_ratio"] == expected_aspect
    assert r["width"] == expected_w
    assert r["height"] == expected_h
    assert r["business_name"] == "Sahyadri Mart"
    assert r["product"]["name"] == "Indrayani Rice"
    assert len(r["scenes"]) == 4
    assert r["scenes"][0]["preview_data_url"].startswith("data:image/png;base64,")
    assert "Indrayani Rice" in r["caption"]
    assert r["hashtags"]

    if r["video_available"]:
        dl = client.get(r["download_video_url"])
        assert dl.status_code == 200
        assert len(dl.content) > 512


def test_multilingual_and_campaign_reel_generation(client, ctx):
    biz_id = ctx["biz_id"]
    hdrs = ctx["headers"]

    camp = client.post(
        f"/api/businesses/{biz_id}/campaigns/generate",
        headers=hdrs,
        json={"product_ids": [ctx["stocked_prod"]["id"]], "discount_pct": 12, "budget": 1000, "language": "Hindi"},
    ).json()

    reel_res = client.post(
        f"/api/businesses/{biz_id}/reels/generate",
        headers=hdrs,
        json={
            "platform": "Instagram",
            "language": "Hindi",
            "duration_seconds": 10,
            "campaign_context": camp,
        },
    )
    assert reel_res.status_code == 200, reel_res.text
    data = reel_res.json()
    assert data["language"] == "Hindi"
    assert data["campaign_linked"] is True
    assert data["duration_seconds"] == 10
    assert any("\u0900" <= ch <= "\u097F" for ch in data["caption"])
    assert "Sahyadri Mart" in data["voiceover_script"]
    assert any("\u0900" <= ch <= "\u097F" for ch in data["voiceover_script"])


# ─────────────────── 18. Social Media Generation History ───────────────────

def test_social_generation_history_crud(client, ctx):
    biz_id = ctx["biz_id"]
    hdrs = ctx["headers"]

    hist_res = client.get(f"/api/businesses/{biz_id}/social/history", headers=hdrs)
    assert hist_res.status_code == 200, hist_res.text
    items = hist_res.json()
    assert len(items) >= 3
    types_present = {i["generation_type"] for i in items}
    assert {"caption", "poster", "reel"}.issubset(types_present)

    # Filter by reel
    reel_hist = client.get(f"/api/businesses/{biz_id}/social/history", headers=hdrs, params={"generation_type": "reel"})
    assert reel_hist.status_code == 200
    assert all(i["generation_type"] == "reel" for i in reel_hist.json())

    # Delete first entry
    target_id = items[0]["id"]
    del_res = client.delete(f"/api/businesses/{biz_id}/social/history/{target_id}", headers=hdrs)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True

