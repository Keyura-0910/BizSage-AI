"""
Comprehensive Backend Test Suite for GenAI Receipt-Based Business Intelligence System.
Covers OCR initialization, OpenCV preprocessing, synthetic image/PDF receipts,
Gemini/Tesseract error & fallback handling, structured extraction, duplicate detection,
database persistence across restarts, inventory reconciliation, analytics, AI chat,
and health/error checks.
"""
import io
import os
import sys
import json
from datetime import date, timedelta
from unittest.mock import patch, MagicMock

import cv2
import numpy as np
import pymupdf
import pytest
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend is importable
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Force isolated test database before importing app modules
TEST_DB_PATH = os.path.join(BACKEND_DIR, "tests", "test_suite.db")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH}"
os.environ["SECRET_KEY"] = "test_only_secret_key_not_for_prod"
os.environ.pop("GEMINI_API_KEY", None)
os.environ.pop("LLM_API_KEY", None)

from database import Base, get_db, create_tables, engine as app_engine  # noqa: E402
from main import app  # noqa: E402
from services import ocr_service, receipt_parser  # noqa: E402


# ─────────────────── Helpers & Fixtures ───────────────────

def _make_synthetic_receipt_png(
    lines: list[str],
    rotate_deg: float = 0.0,
    blur: bool = False,
    low_contrast: bool = False,
    blank: bool = False,
) -> bytes:
    """Render a realistic synthetic receipt PNG using Pillow + OpenCV distortions."""
    width, height = 700, 900
    bg_color = (210, 210, 210) if low_contrast else (255, 255, 255)
    fg_color = (145, 145, 145) if low_contrast else (15, 15, 15)
    img = Image.new("RGB", (width, height), color=bg_color)
    if not blank:
        draw = ImageDraw.Draw(img)
        y = 40
        for ln in lines:
            draw.text((40, y), ln, fill=fg_color)
            y += 32

    arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
    if rotate_deg != 0.0:
        center = (width // 2, height // 2)
        mat = cv2.getRotationMatrix2D(center, rotate_deg, 1.0)
        arr = cv2.warpAffine(arr, mat, (width, height), borderValue=bg_color)
    if blur:
        arr = cv2.GaussianBlur(arr, (7, 7), 1.8)

    ok, buf = cv2.imencode(".png", arr)
    assert ok
    return buf.tobytes()


def _make_synthetic_receipt_pdf(lines: list[str]) -> bytes:
    """Create a multi-line synthetic receipt PDF using PyMuPDF."""
    doc = pymupdf.open()
    page = doc.new_page(width=420, height=650)
    y = 45
    for ln in lines:
        page.insert_text((32, y), ln, fontsize=11)
        y += 20
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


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
def auth_context(client):
    reg = client.post("/api/auth/register", json={
        "name": "Test Owner",
        "email": "testowner@example.com",
        "password": "securepassword123",
    })
    assert reg.status_code == 200, reg.text
    token = reg.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    biz = client.post(
        "/api/businesses",
        json={
            "business_name": "Sunrise Kirana Mart",
            "business_type": "grocery",
            "currency": "INR",
            "location": "Pune",
        },
        headers=headers,
    )
    assert biz.status_code == 200, biz.text
    return {"headers": headers, "business": biz.json(), "token": token}


# ─────────────────── 1. Health & OCR Initialization Tests ───────────────────

def test_health_check_ok(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert "ocr" in body
    assert body["ocr"]["pdf_support"] is True


def test_health_check_db_unavailable(client):
    with patch("main.check_db_connection", return_value=False):
        res = client.get("/api/health")
        assert res.status_code == 503
        assert res.json()["database"] == "unavailable"


def test_ocr_status_and_tesseract_missing_graceful(client, auth_context, monkeypatch):
    monkeypatch.setenv("TESSERACT_CMD", "/nonexistent/path/to/tesseract")
    with patch("services.ocr_service.shutil.which", return_value=None), \
         patch("services.ocr_service.Path.is_file", return_value=False):
        status_info = ocr_service.discover_tesseract()
        assert status_info["available"] is False
        assert "TESSERACT_CMD" in status_info["error"]

    res = client.get("/api/receipts/ocr-status", headers=auth_context["headers"])
    assert res.status_code == 200
    assert "gemini_vision" in res.json()


# ─────────────────── 2. File Validation & Rejections ───────────────────

def test_invalid_file_rejections(client, auth_context):
    headers = auth_context["headers"]
    biz_id = auth_context["business"]["id"]

    # Wrong extension
    r1 = client.post(
        "/api/receipts/process",
        headers=headers,
        data={"business_id": str(biz_id)},
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert r1.status_code == 400

    # Empty file
    r2 = client.post(
        "/api/receipts/process",
        headers=headers,
        data={"business_id": str(biz_id)},
        files={"file": ("empty.jpg", b"", "image/jpeg")},
    )
    assert r2.status_code == 400

    # Disguised JPEG magic bytes
    r3 = client.post(
        "/api/receipts/process",
        headers=headers,
        data={"business_id": str(biz_id)},
        files={"file": ("fake.jpg", b"not really a jpeg", "image/jpeg")},
    )
    assert r3.status_code == 400

    # Oversized (> 10 MB)
    huge = b"\x89PNG\r\n\x1a\n" + (b"\x00" * (11 * 1024 * 1024))
    r4 = client.post(
        "/api/receipts/process",
        headers=headers,
        data={"business_id": str(biz_id)},
        files={"file": ("huge.png", huge, "image/png")},
    )
    assert r4.status_code == 400


def test_blank_image_rejected_cleanly(client, auth_context):
    blank_png = _make_synthetic_receipt_png([], blank=True)
    res = client.post(
        "/api/receipts/process",
        headers=auth_context["headers"],
        data={"business_id": str(auth_context["business"]["id"])},
        files={"file": ("blank.png", blank_png, "image/png")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is False
    assert "blank" in body["error"].lower()


# ─────────────────── 3. Preprocessing & Edge-Case Receipt Parsing ───────────────────

def test_opencv_preprocessing_edge_cases():
    lines = ["SUNRISE SUPERMARKET", "Bill No: INV-402", "Date: 15/11/2026", "Basmati Rice 2 60.50 121.00", "Total Rs. 121.00"]
    for kwargs in (
        {"rotate_deg": 7.5},
        {"blur": True},
        {"low_contrast": True},
    ):
        png = _make_synthetic_receipt_png(lines, **kwargs)
        prep = ocr_service.preprocess_receipt_image(png)
        assert len(prep["enhanced_png_bytes"]) > 0
        assert "clahe_contrast" in prep["steps"]
        assert "adaptive_threshold" in prep["steps"]


def test_receipt_parser_indian_currency_gst_dates_and_missing_fields():
    raw_text = """
    BOMBAY GROCERS MART
    Invoice No: BGM-2026-089
    Date: 24 Nov 2026   Time: 06:45 PM
    Payment: UPI (GPay)
    --------------------------------
    Basmati Rice         2    62.50    125.00
    Amul Butter          3 x  55.00    165.00
    Whole Wheat Flour    1    48.75     48.75
    --------------------------------
    Sub Total                          Rs. 338.75
    CGST 2.5%                              8.47
    SGST 2.5%                              8.47
    Discount                              10.00
    Grand Total                     ₹ 345.69/-
    """
    parsed = receipt_parser.parse_receipt_text(raw_text)
    assert parsed["merchant_name"] == "BOMBAY GROCERS MART"
    assert parsed["receipt_number"] == "BGM-2026-089"
    assert parsed["transaction_date"] == "2026-11-24"
    assert parsed["transaction_time"] == "06:45 PM"
    assert parsed["currency"] == "INR"
    assert parsed["payment_method"] == "UPI"
    assert parsed["subtotal"] == 338.75
    assert parsed["tax"] == pytest.approx(16.94, abs=0.01)
    assert parsed["discount"] == 10.0
    assert parsed["total_amount"] == 345.69
    assert len(parsed["items"]) == 3
    assert parsed["items"][0]["product_name"] == "Basmati Rice"
    assert parsed["items"][0]["quantity"] == 2.0
    assert parsed["items"][0]["unit_price"] == 62.5
    assert parsed["items"][0]["total_price"] == 125.0

    # Missing fields test (should not invent merchant/date/total)
    sparse = receipt_parser.parse_receipt_text("Random Item 12.50")
    assert sparse["merchant_name"] is None
    assert sparse["transaction_date"] is None
    assert "merchant_name" in sparse["uncertain_fields"]
    assert "transaction_date" in sparse["uncertain_fields"]
    assert sparse["needs_review"] is True

    # Multiple date formats
    assert receipt_parser.parse_receipt_date("29/11/2026") == "2026-11-29"
    assert receipt_parser.parse_receipt_date("29-11-2026") == "2026-11-29"
    assert receipt_parser.parse_receipt_date("2026-11-29") == "2026-11-29"
    assert receipt_parser.parse_receipt_date("29 Nov 2026") == "2026-11-29"


# ─────────────────── 4. PDF Upload + Gemini Error & Mocked Vision ───────────────────

def test_pdf_receipt_upload_and_process(client, auth_context):
    headers = auth_context["headers"]
    biz_id = auth_context["business"]["id"]

    pdf_bytes = _make_synthetic_receipt_pdf([
        "GREEN VALLEY ORGANICS",
        "Receipt No: GVO-9001",
        f"Date: {date.today().isoformat()}",
        "Organic Honey       2   250.00   500.00",
        "Green Tea Pack      1   180.00   180.00",
        "Subtotal: Rs. 680.00",
        "GST: Rs. 34.00",
        "Grand Total: Rs. 714.00",
        "Paid via Card",
    ])

    # Stage upload
    up = client.post(
        "/api/receipts/upload",
        headers=headers,
        data={"business_id": str(biz_id)},
        files={"file": ("receipt_gvo.pdf", pdf_bytes, "application/pdf")},
    )
    assert up.status_code == 200, up.text
    upload_id = up.json()["upload_id"]

    # Process staged upload via PyMuPDF text fallback
    proc = client.post(
        "/api/receipts/process",
        headers=headers,
        data={"business_id": str(biz_id), "upload_id": upload_id},
    )
    assert proc.status_code == 200, proc.text
    body = proc.json()
    assert body["success"] is True
    sd = body["structured_data"]
    assert sd["merchant_name"] == "GREEN VALLEY ORGANICS"
    assert sd["receipt_number"] == "GVO-9001"
    assert sd["total_amount"] == 714.0
    assert len(sd["items"]) == 2


def test_gemini_vision_structured_and_api_errors(monkeypatch):
    png = _make_synthetic_receipt_png(["TEST STORE", "Total 100"])
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key-for-unit-test")

    mock_resp = MagicMock()
    mock_resp.text = json.dumps({
        "merchant_name": "Metro Cash & Carry",
        "receipt_number": "MCC-55",
        "transaction_date": date.today().isoformat(),
        "transaction_time": "11:20",
        "currency": "INR",
        "subtotal": 200.0,
        "tax": 10.0,
        "discount": 0.0,
        "total_amount": 210.0,
        "payment_method": "UPI",
        "items": [
            {"product_name": "Olive Oil", "quantity": 2, "unit_price": 100.0, "total_price": 200.0, "category": "Oils", "confidence": 94}
        ],
        "raw_ocr_text": "Metro Cash & Carry Olive Oil 2 x 100 = 200 Total 210",
        "overall_confidence": 94,
    })

    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = mock_resp

    with patch("google.genai.Client", return_value=mock_client):
        res = ocr_service.process_receipt_document(png, "metro.png")
        assert res["success"] is True
        assert res["structured_data"]["merchant_name"] == "Metro Cash & Carry"
        assert res["structured_data"]["total_amount"] == 210.0

    # Simulate rate limit (429) -> clear error code when no fallback available
    mock_client.models.generate_content.side_effect = RuntimeError("429 RESOURCE_EXHAUSTED")
    with patch("google.genai.Client", return_value=mock_client), \
         patch("services.ocr_service.discover_tesseract", return_value={"available": False, "error": "missing"}):
        res_err = ocr_service.process_receipt_document(png, "metro.png")
        assert res_err["success"] is False
        assert res_err["error_code"] == "RATE_LIMIT"


# ─────────────────── 5. Confirm, Duplicate Detection, Persistence, Update, Delete & Inventory ───────────────────

def test_confirm_duplicate_inventory_analytics_and_ai_flow(client, auth_context):
    headers = auth_context["headers"]
    biz_id = auth_context["business"]["id"]

    # Create a stocked product first
    prod_res = client.post(
        f"/api/businesses/{biz_id}/products",
        headers=headers,
        json={
            "name": "Organic Honey",
            "category": "Staples",
            "unit": "jar",
            "selling_price": 250.0,
            "cost_price": 170.0,
            "current_stock": 10.0,
            "reorder_level": 8.0,
        },
    )
    assert prod_res.status_code == 200
    honey_id = prod_res.json()["id"]

    today_str = date.today().isoformat()
    confirm_payload = {
        "business_id": biz_id,
        "file_hash": "hash_gvo_9001_unique",
        "merchant_name": "Green Valley Organics",
        "receipt_number": "GVO-9001",
        "transaction_date": today_str,
        "transaction_time": "10:15",
        "transaction_type": "sale",
        "currency": "INR",
        "subtotal": 680.0,
        "tax": 34.0,
        "discount": 0.0,
        "total_amount": 714.0,
        "payment_method": "Card",
        "raw_ocr_text": "Organic Honey 2x250, Green Tea Pack 1x180",
        "overall_confidence": 92.0,
        "ocr_engine": "pymupdf_text",
        "items": [
            {"product_name": "Organic Honey", "category": "Staples", "quantity": 4, "unit_price": 125.0, "total_price": 500.0, "confidence": 95},
            {"product_name": "Green Tea Pack", "category": "Beverages", "quantity": 1, "unit_price": 180.0, "total_price": 180.0, "confidence": 90},
        ],
    }

    c1 = client.post("/api/receipts/confirm", headers=headers, json=confirm_payload)
    assert c1.status_code == 200, c1.text
    rec_id = c1.json()["id"]
    assert len(c1.json()["items"]) == 2

    # Duplicate detection -> 409 Conflict
    c_dup = client.post("/api/receipts/confirm", headers=headers, json=confirm_payload)
    assert c_dup.status_code == 409

    # Check inventory decremented from 10 -> 6 (below reorder level 8 -> low stock!)
    inv_res = client.get("/api/inventory", headers=headers, params={"business_id": biz_id})
    assert inv_res.status_code == 200
    honey = next(p for p in inv_res.json()["items"] if p["id"] == honey_id)
    assert honey["current_stock"] == 6.0
    assert honey["inferred_stock_delta"] == -4.0

    # Low stock & nearing stockout check
    low_res = client.get("/api/inventory/low-stock", headers=headers, params={"business_id": biz_id})
    assert low_res.status_code == 200
    assert any(p["name"] == "Organic Honey" for p in low_res.json()["low_stock"])

    # Physical audit verification resets inferred delta and records manual_verified
    adj = client.post(
        f"/api/inventory/{honey_id}/adjust",
        headers=headers,
        params={"business_id": biz_id},
        json={"movement_type": "physical_audit", "quantity": 15.0, "notes": "Shelf count verified"},
    )
    assert adj.status_code == 200
    assert adj.json()["verified_stock"] == 15.0
    assert adj.json()["inferred_stock_delta"] == 0.0

    # Movement history check
    mv_res = client.get(f"/api/inventory/{honey_id}/movements", headers=headers, params={"business_id": biz_id})
    assert mv_res.status_code == 200
    assert len(mv_res.json()) >= 2

    # Persistence check across a fresh TestClient (simulated server restart)
    with TestClient(app) as restarted_client:
        fetched = restarted_client.get(f"/api/receipts/{rec_id}", headers=headers, params={"business_id": biz_id})
        assert fetched.status_code == 200
        assert fetched.json()["merchant_name"] == "Green Valley Organics"

    # Analytics verification
    ov = client.get("/api/analytics/overview", headers=headers, params={"business_id": biz_id})
    assert ov.status_code == 200
    assert ov.json()["summary"]["total_revenue"] >= 680.0
    assert ov.json()["summary"]["total_products_sold"] >= 5.0
    assert len(ov.json()["top_products"]) >= 1

    # AI Chat grounded response verification
    chat_res = client.post(
        "/api/chat",
        headers=headers,
        json={"business_id": biz_id, "message": "Which products generated the highest revenue?"},
    )
    assert chat_res.status_code == 200
    assert "Organic Honey" in chat_res.json()["reply"]

    # Update receipt (change quantity from 4 to 2 -> stock restored by +2)
    update_payload = dict(confirm_payload)
    update_payload["items"] = [
        {"product_name": "Organic Honey", "category": "Staples", "quantity": 2, "unit_price": 125.0, "total_price": 250.0, "confidence": 95},
    ]
    update_payload["subtotal"] = 250.0
    update_payload["total_amount"] = 284.0
    upd = client.put(f"/api/receipts/{rec_id}", headers=headers, params={"business_id": biz_id}, json=update_payload)
    assert upd.status_code == 200
    assert upd.json()["total_amount"] == 284.0

    # Delete receipt -> reverses stock & removes receipt
    dele = client.delete(f"/api/receipts/{rec_id}", headers=headers, params={"business_id": biz_id})
    assert dele.status_code == 200
    gone = client.get(f"/api/receipts/{rec_id}", headers=headers, params={"business_id": biz_id})
    assert gone.status_code == 404
