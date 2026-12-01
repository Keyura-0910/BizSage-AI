"""
Receipt OCR & Document Processing Service
Pipeline:
  File Validation -> PDF/Image Decoding -> OpenCV Preprocessing
  -> Gemini Vision API (primary) -> Tesseract OCR / PyMuPDF Text (local fallback)
  -> Structured Receipt Parsing & Normalization.

Never exposes API keys, never silently returns empty results,
and handles missing engines / API failures gracefully.
"""
import os
import re
import json
import uuid
import shutil
import hashlib
import logging
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple

import cv2
import numpy as np
from PIL import Image, ImageOps

from services.receipt_parser import parse_receipt_text, normalize_receipt_payload

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = (".jpg", ".jpeg", ".png", ".pdf")
MAX_FILE_SIZE_MB = float(os.getenv("MAX_RECEIPT_FILE_SIZE_MB", "10"))
MAX_FILE_SIZE_BYTES = int(MAX_FILE_SIZE_MB * 1024 * 1024)
MAX_PDF_PAGES = 5

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
RECEIPTS_UPLOAD_DIR = os.path.join(UPLOAD_DIR, "receipts")
os.makedirs(RECEIPTS_UPLOAD_DIR, exist_ok=True)


# ─────────────────── Configuration & Engine Discovery ───────────────────

def _get_gemini_config() -> Tuple[str, str]:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key:
        provider = os.getenv("LLM_PROVIDER", "gemini").lower().strip()
        if provider == "gemini":
            api_key = (os.getenv("LLM_API_KEY") or "").strip()
    model = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()
    return api_key, model


def discover_tesseract() -> Dict[str, Any]:
    """
    Detect whether pytesseract and the Tesseract OCR binary are available.
    Checks TESSERACT_CMD env var, PATH, and standard Windows/Linux/macOS paths.
    """
    try:
        import pytesseract
    except ImportError:
        return {
            "available": False,
            "command": None,
            "version": None,
            "error": "pytesseract Python package is not installed (pip install pytesseract).",
        }

    candidates: List[str] = []
    env_cmd = (os.getenv("TESSERACT_CMD") or "").strip()
    if env_cmd:
        candidates.append(env_cmd)

    which_cmd = shutil.which("tesseract")
    if which_cmd:
        candidates.append(which_cmd)

    # Standard Windows paths
    local_app_data = os.getenv("LOCALAPPDATA", "")
    candidates.extend([
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
        os.path.join(local_app_data, "Programs", "Tesseract-OCR", "tesseract.exe") if local_app_data else "",
        os.path.join(local_app_data, "Tesseract-OCR", "tesseract.exe") if local_app_data else "",
    ])
    # Standard Linux/macOS paths
    candidates.extend([
        "/usr/bin/tesseract",
        "/usr/local/bin/tesseract",
        "/opt/homebrew/bin/tesseract",
    ])

    resolved: Optional[str] = None
    for cand in candidates:
        if not cand:
            continue
        if Path(cand).is_file():
            resolved = cand
            break

    if not resolved:
        return {
            "available": False,
            "command": env_cmd or None,
            "version": None,
            "error": (
                "Tesseract OCR binary was not found on PATH or standard install directories. "
                "Install Tesseract (Windows: `winget install UB-Mannheim.TesseractOCR`, "
                "Linux: `sudo apt install tesseract-ocr`) or set TESSERACT_CMD in .env."
            ),
        }

    try:
        pytesseract.pytesseract.tesseract_cmd = resolved
        ver = str(pytesseract.get_tesseract_version())
        return {
            "available": True,
            "command": resolved,
            "version": ver,
            "error": None,
        }
    except Exception as e:
        return {
            "available": False,
            "command": resolved,
            "version": None,
            "error": f"Tesseract found at '{resolved}' but failed to run: {e}",
        }


def get_ocr_status() -> Dict[str, Any]:
    """Return diagnostics for all configured OCR / document engines."""
    gemini_key, gemini_model = _get_gemini_config()
    tess = discover_tesseract()
    pymupdf_ok = False
    try:
        import pymupdf  # noqa: F401
        pymupdf_ok = True
    except ImportError:
        pass

    return {
        "gemini_vision": {
            "configured": bool(gemini_key),
            "model": gemini_model,
        },
        "tesseract": tess,
        "pdf_support": pymupdf_ok,
        "opencv_version": cv2.__version__,
        "ready": bool(gemini_key or tess["available"] or pymupdf_ok),
    }


# ─────────────────── File Validation ───────────────────

def validate_receipt_file(file_bytes: bytes, filename: str) -> Dict[str, Any]:
    """Validate extension, file size, non-emptiness, and magic bytes."""
    if not filename:
        return {"valid": False, "error": "Filename is missing.", "error_code": "INVALID_FILENAME"}

    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        return {
            "valid": False,
            "error": f"Unsupported file type '{suffix or 'unknown'}'. Allowed: JPG, JPEG, PNG, PDF.",
            "error_code": "UNSUPPORTED_FILE_TYPE",
        }

    if not file_bytes or len(file_bytes) == 0:
        return {
            "valid": False,
            "error": "Uploaded file is empty (0 bytes).",
            "error_code": "EMPTY_FILE",
        }

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        return {
            "valid": False,
            "error": f"File size ({len(file_bytes) / (1024 * 1024):.2f} MB) exceeds {MAX_FILE_SIZE_MB:.0f} MB limit.",
            "error_code": "FILE_TOO_LARGE",
        }

    # Magic bytes validation
    header = file_bytes[:16]
    if suffix in (".jpg", ".jpeg"):
        if not header.startswith(b"\xff\xd8\xff"):
            return {
                "valid": False,
                "error": "Invalid JPEG file header. File may be corrupted or misnamed.",
                "error_code": "CORRUPTED_FILE",
            }
    elif suffix == ".png":
        if not header.startswith(b"\x89PNG\r\n\x1a\n"):
            return {
                "valid": False,
                "error": "Invalid PNG file header. File may be corrupted or misnamed.",
                "error_code": "CORRUPTED_FILE",
            }
    elif suffix == ".pdf":
        stripped = file_bytes[:64].lstrip(b"\xef\xbb\xbf \r\n\t")
        if not stripped.startswith(b"%PDF-"):
            return {
                "valid": False,
                "error": "Invalid PDF file header. File may be corrupted or misnamed.",
                "error_code": "CORRUPTED_FILE",
            }

    return {
        "valid": True,
        "suffix": suffix,
        "file_hash": hashlib.sha256(file_bytes).hexdigest(),
        "error": None,
        "error_code": None,
    }


# ─────────────────── OpenCV Preprocessing ───────────────────

def _estimate_skew_angle(gray: np.ndarray) -> float:
    """Estimate small skew angle (-25..+25 deg) using foreground text bounding box."""
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    _, thresh = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # Dilate horizontally to connect characters into text lines
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (18, 3))
    dilated = cv2.dilate(thresh, kernel, iterations=1)
    coords = np.column_stack(np.where(dilated > 0))
    if len(coords) < 50:
        return 0.0
    rect = cv2.minAreaRect(coords)
    angle = rect[-1]
    if angle < -45:
        angle = -(90 + angle)
    elif angle > 45:
        angle = 90 - angle
    else:
        angle = -angle
    if abs(angle) < 0.6 or abs(angle) > 25.0:
        return 0.0
    return float(angle)


def _rotate_image(img: np.ndarray, angle: float) -> np.ndarray:
    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    mat = cv2.getRotationMatrix2D(center, angle, 1.0)
    return cv2.warpAffine(
        img, mat, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
    )


def preprocess_receipt_image(image_bytes: bytes, document_type: str = "printed") -> Dict[str, Any]:
    """
    Apply OpenCV preprocessing to improve OCR accuracy on rotated, blurred,
    low-contrast, or unevenly lit receipt images (and handwritten records).
    Returns preprocessed PNG bytes (enhanced), grayscale array, and binary array.
    """
    is_handwritten = (document_type or "printed").lower().strip() == "handwritten"
    steps: List[str] = []

    # 1. Fix EXIF orientation first via Pillow
    try:
        pil_img = Image.open(BytesIO(image_bytes))
        pil_img = ImageOps.exif_transpose(pil_img)
        if pil_img.mode not in ("RGB", "L"):
            pil_img = pil_img.convert("RGB")
        rgb = np.array(pil_img)
        if rgb.ndim == 2:
            bgr = cv2.cvtColor(rgb, cv2.COLOR_GRAY2BGR)
        else:
            bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        steps.append("exif_orientation")
    except Exception:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)

    if bgr is None or bgr.size == 0:
        raise ValueError("Unable to decode image bytes. The image may be corrupted.")

    h, w = bgr.shape[:2]
    if h < 20 or w < 20:
        raise ValueError("Image dimensions are too small to contain readable receipt text.")

    # Reject completely blank / flat images
    gray_raw = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    if int(np.ptp(gray_raw)) < 10 or float(np.std(gray_raw)) < 0.5:
        raise ValueError("Image appears blank or has no contrast to extract text from.")

    # 2. Resolution normalization
    if w < 1200:
        scale = min(3.0, 1200.0 / w)
        bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        steps.append("upscale")
    elif max(h, w) > 2600:
        scale = 2600.0 / max(h, w)
        bgr = cv2.resize(bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        steps.append("downscale")

    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    steps.append("grayscale")

    # 3. Skew correction
    skew_angle = _estimate_skew_angle(gray)
    if abs(skew_angle) >= 0.6:
        bgr = _rotate_image(bgr, skew_angle)
        gray = _rotate_image(gray, skew_angle)
        steps.append(f"deskew({skew_angle:.1f}deg)")

    # 4. Denoise
    if is_handwritten:
        denoised = cv2.bilateralFilter(gray, d=7, sigmaColor=50, sigmaSpace=50)
        steps.append("handwriting_bilateral_denoise")
    else:
        denoised = cv2.fastNlMeansDenoising(gray, None, h=8, templateWindowSize=7, searchWindowSize=21)
        steps.append("denoise")

    # 5. Illumination normalization (reduces shadows/uneven lighting)
    bg_kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
    background = cv2.morphologyEx(denoised, cv2.MORPH_CLOSE, bg_kernel)
    normalized = cv2.divide(denoised, background, scale=255)
    steps.append("shadow_normalization")

    # 6. Contrast enhancement (CLAHE)
    clahe = cv2.createCLAHE(clipLimit=3.0 if is_handwritten else 2.2, tileGridSize=(8, 8))
    enhanced_gray = clahe.apply(normalized)
    steps.append("clahe_contrast")

    # 7. Mild sharpening for slightly blurred receipts / faint ink
    blur = cv2.GaussianBlur(enhanced_gray, (0, 0), sigmaX=1.2)
    sharpened_gray = cv2.addWeighted(enhanced_gray, 1.45 if is_handwritten else 1.35, blur, -0.45 if is_handwritten else -0.35, 0)
    steps.append("sharpen")

    # 8. Adaptive thresholding for binary Tesseract pass
    binary = cv2.adaptiveThreshold(
        sharpened_gray,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        41 if is_handwritten else 31,
        13 if is_handwritten else 11,
    )
    if is_handwritten:
        # Slightly thicken dark ink strokes to avoid broken pen characters
        ink_kernel = np.ones((2, 2), np.uint8)
        binary = cv2.erode(binary, ink_kernel, iterations=1)
        steps.append("handwriting_stroke_consolidation")
    steps.append("adaptive_threshold")

    # Encode enhanced image as PNG bytes for Gemini Vision / Tesseract
    ok, png_buf = cv2.imencode(".png", sharpened_gray)
    if not ok:
        raise ValueError("Failed to encode preprocessed image.")

    return {
        "enhanced_png_bytes": png_buf.tobytes(),
        "original_bgr": bgr,
        "enhanced_gray": sharpened_gray,
        "binary": binary,
        "steps": steps,
    }


# ─────────────────── PDF Processing (PyMuPDF) ───────────────────

def extract_pdf_pages(pdf_bytes: bytes) -> Dict[str, Any]:
    """Extract embedded text and render pages as PNG bytes from a PDF document."""
    try:
        import pymupdf
    except ImportError:
        return {
            "success": False,
            "error": "PyMuPDF (pymupdf) is not installed for PDF receipt processing.",
            "error_code": "MISSING_PDF_ENGINE",
        }

    try:
        doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    except Exception as e:
        return {
            "success": False,
            "error": f"Could not open PDF file: {e}",
            "error_code": "CORRUPTED_FILE",
        }

    try:
        if doc.is_encrypted:
            return {
                "success": False,
                "error": "PDF is password-protected. Please upload an unlocked PDF or image.",
                "error_code": "ENCRYPTED_PDF",
            }
        if len(doc) == 0:
            return {
                "success": False,
                "error": "PDF contains no pages.",
                "error_code": "EMPTY_FILE",
            }

        page_count = min(len(doc), MAX_PDF_PAGES)
        embedded_texts: List[str] = []
        rendered_images: List[bytes] = []

        for idx in range(page_count):
            page = doc[idx]
            txt = (page.get_text("text") or "").strip()
            if txt:
                embedded_texts.append(txt)
            # Render at ~220 DPI for crisp OCR / Vision reading
            pix = page.get_pixmap(matrix=pymupdf.Matrix(2.5, 2.5), alpha=False)
            rendered_images.append(pix.tobytes("png"))

        return {
            "success": True,
            "page_count": len(doc),
            "processed_pages": page_count,
            "embedded_text": "\n\n".join(embedded_texts).strip(),
            "page_images": rendered_images,
        }
    finally:
        doc.close()


# ─────────────────── Gemini Vision API ───────────────────

RECEIPT_JSON_PROMPT = """
You are an expert receipt and invoice OCR extraction engine.
Carefully inspect the provided receipt image(s) (and optional embedded text hint) and extract ALL visible information.

Rules:
- Support Indian currency (INR, ₹, Rs.) as well as USD/EUR/GBP.
- Handle GST (CGST, SGST, IGST) and combine itemized taxes into `tax` unless clearly redundant.
- Distinguish `quantity`, `unit_price`, and `total_price` carefully for every line item.
- Do NOT invent values that are not present on the receipt; use null for unknown text/date fields and 0 for missing numeric amounts.
- Convert `transaction_date` to "YYYY-MM-DD" format when possible, or null if unclear.
- Provide `confidence` (0 to 100) for each item and `overall_confidence` (0 to 100) for the whole receipt.
- Include the full transcribed receipt text in `raw_ocr_text`.

Return ONLY a valid JSON object matching this exact structure:
{
  "merchant_name": string or null,
  "receipt_number": string or null,
  "transaction_date": "YYYY-MM-DD" or null,
  "transaction_time": string or null,
  "transaction_type": "sale" or "purchase",
  "currency": "INR",
  "subtotal": number,
  "tax": number,
  "discount": number,
  "total_amount": number,
  "payment_method": string or null,
  "items": [
    {
      "product_name": string,
      "quantity": number,
      "unit_price": number,
      "total_price": number,
      "category": string or null,
      "confidence": number
    }
  ],
  "raw_ocr_text": string,
  "overall_confidence": number
}
""".strip()


def _strip_json_fences(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```$", "", s)
    return s.strip()


HANDWRITTEN_EXTRA_INSTRUCTIONS = """
IMPORTANT: This image is a HANDWRITTEN business ledger, bill, or notebook record.
- Read handwritten dates, item descriptions, quantities, unit prices, totals, and sale/purchase indicators carefully.
- If any handwritten word or digit is smudged or ambiguous, do NOT guess or invent values—set unclear strings to null, keep uncertain amounts at 0, and give low confidence (< 70) on uncertain items.
""".strip()


def extract_receipt_with_gemini(
    image_bytes_list: List[bytes],
    text_hint: str = "",
    document_type: str = "printed",
) -> Dict[str, Any]:
    """
    Call Google Gemini Vision API via google-genai SDK for structured receipt extraction.
    Handles auth errors, rate limits, timeouts, and invalid JSON responses.
    """
    api_key, model = _get_gemini_config()
    if not api_key:
        return {
            "success": False,
            "error": "Gemini API key is not configured.",
            "error_code": "NO_API_KEY",
        }

    try:
        from google import genai
        from google.genai import types
    except ImportError:
        return {
            "success": False,
            "error": "google-genai SDK is not installed.",
            "error_code": "MISSING_SDK",
        }

    try:
        logging.getLogger("google.genai").setLevel(logging.ERROR)
        client = genai.Client(api_key=api_key)

        contents: List[Any] = [RECEIPT_JSON_PROMPT]
        if (document_type or "printed").lower().strip() == "handwritten":
            contents.append(HANDWRITTEN_EXTRA_INSTRUCTIONS)
        if text_hint:
            contents.append(f"Embedded PDF text hint (verify against image):\n{text_hint[:4000]}")
        for img_bytes in image_bytes_list[:MAX_PDF_PAGES]:
            contents.append(types.Part.from_bytes(data=img_bytes, mime_type="image/png"))

        config_kwargs: Dict[str, Any] = {
            "response_mime_type": "application/json",
            "temperature": 0.1,
            "automatic_function_calling": types.AutomaticFunctionCallingConfig(disable=True),
        }
        config = types.GenerateContentConfig(**config_kwargs)

        from services.ai_service import call_gemini_with_retry
        response, used_model = call_gemini_with_retry(
            client=client,
            primary_model=model,
            contents=contents,
            config=config,
        )
        raw_text = (response.text or "").strip()
        if not raw_text:
            return {
                "success": False,
                "error": "Gemini Vision returned an empty response.",
                "error_code": "EMPTY_RESPONSE",
            }

        cleaned = _strip_json_fences(raw_text)
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            return {
                "success": False,
                "error": "Gemini Vision response was not a JSON object.",
                "error_code": "INVALID_JSON",
            }

        normalized = normalize_receipt_payload(parsed, raw_ocr_text=parsed.get("raw_ocr_text") or text_hint)
        normalized["ocr_engine"] = f"gemini:{used_model}"
        return {"success": True, "data": normalized, "error": None, "error_code": None}

    except json.JSONDecodeError as e:
        logger.warning("Gemini returned malformed JSON: %s", e)
        return {
            "success": False,
            "error": f"Gemini returned invalid JSON: {e}",
            "error_code": "INVALID_JSON",
        }
    except Exception as e:
        msg = str(e)
        low = msg.lower()
        logger.warning("Gemini Vision call failed: %s", msg)
        if "api_key" in low or "permission" in low or "401" in low or "403" in low or "unauthorized" in low:
            code = "AUTH_ERROR"
            err = "Gemini API authentication failed. Verify GEMINI_API_KEY / LLM_API_KEY."
        elif "429" in low or "quota" in low or "rate" in low or "resource_exhausted" in low:
            code = "RATE_LIMIT"
            err = "Gemini API rate limit or quota exceeded. Please try again shortly."
        elif "timeout" in low or "timed out" in low or "deadline" in low:
            code = "API_TIMEOUT"
            err = "Gemini API request timed out."
        else:
            code = "API_ERROR"
            err = f"Gemini Vision API error: {msg}"
        return {"success": False, "error": err, "error_code": code}


# ─────────────────── Local Tesseract OCR ───────────────────

def _run_tesseract_pass(pytesseract_mod, img_np: np.ndarray, config: str) -> Tuple[str, float]:
    """Run Tesseract and compute mean word confidence alongside extracted text."""
    pil_img = Image.fromarray(img_np)
    data = pytesseract_mod.image_to_data(
        pil_img, config=config, output_type=pytesseract_mod.Output.DICT
    )
    words = []
    confs = []
    for txt, conf in zip(data.get("text", []), data.get("conf", [])):
        t = (txt or "").strip()
        try:
            c = float(conf)
        except (TypeError, ValueError):
            c = -1.0
        if t:
            words.append(t)
        if c >= 0:
            confs.append(c)

    raw_text = pytesseract_mod.image_to_string(pil_img, config=config).strip()
    mean_conf = (sum(confs) / len(confs)) if confs else 0.0
    return raw_text, mean_conf


def extract_text_with_tesseract(preprocessed_pages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Run multi-pass Tesseract OCR on preprocessed receipt page(s)."""
    tess_info = discover_tesseract()
    if not tess_info["available"]:
        return {
            "success": False,
            "text": "",
            "confidence": 0.0,
            "error": tess_info["error"],
            "error_code": "TESSERACT_UNAVAILABLE",
        }

    import pytesseract
    pytesseract.pytesseract.tesseract_cmd = tess_info["command"]

    all_texts: List[str] = []
    all_confs: List[float] = []

    for page in preprocessed_pages:
        gray_img = page["enhanced_gray"]
        bin_img = page["binary"]

        # Optional 90/180/270 orientation correction via Tesseract OSD
        try:
            osd = pytesseract.image_to_osd(Image.fromarray(gray_img), output_type=pytesseract.Output.DICT)
            rot = int(osd.get("rotate", 0))
            if rot in (90, 180, 270):
                k = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}[rot]
                gray_img = cv2.rotate(gray_img, k)
                bin_img = cv2.rotate(bin_img, k)
                page["steps"].append(f"osd_rotate({rot})")
        except Exception:
            pass

        candidates: List[Tuple[str, float]] = []
        for img_variant in (gray_img, bin_img):
            for psm in (6, 4):
                try:
                    txt, conf = _run_tesseract_pass(pytesseract, img_variant, f"--oem 3 --psm {psm}")
                    if txt:
                        candidates.append((txt, conf))
                except Exception as e:
                    logger.debug("Tesseract pass psm=%s failed: %s", psm, e)

        if candidates:
            # Prefer combination of confidence and text length
            best_text, best_conf = max(
                candidates, key=lambda pair: pair[1] + min(len(pair[0]), 400) * 0.05
            )
            all_texts.append(best_text)
            all_confs.append(best_conf)

    combined = "\n".join(all_texts).strip()
    if not combined:
        return {
            "success": False,
            "text": "",
            "confidence": 0.0,
            "error": "Tesseract OCR found no readable text in the receipt. Try a clearer, well-lit photo.",
            "error_code": "NO_TEXT_DETECTED",
        }

    avg_conf = round(sum(all_confs) / len(all_confs), 1) if all_confs else 60.0
    return {
        "success": True,
        "text": combined,
        "confidence": avg_conf,
        "error": None,
        "error_code": None,
    }


# ─────────────────── Unified Receipt Pipeline ───────────────────

def process_receipt_document(
    file_bytes: bytes,
    filename: str,
    document_type: str = "printed",
) -> Dict[str, Any]:
    """
    Full receipt processing pipeline:
      1. Validate file type, magic bytes, and size.
      2. Decode image or PDF pages.
      3. Preprocess image(s) with OpenCV (printed or handwritten mode).
      4. Attempt Gemini Vision structured extraction (if configured).
      5. Fall back to Tesseract OCR + deterministic receipt parser,
         or PyMuPDF embedded text + deterministic receipt parser.
      6. Return canonical receipt schema + diagnostics (never silent empty).
    """
    doc_type = "handwritten" if (document_type or "printed").lower().strip() == "handwritten" else "printed"
    is_handwritten = doc_type == "handwritten"
    val = validate_receipt_file(file_bytes, filename)
    if not val["valid"]:
        return {
            "success": False,
            "filename": filename,
            "file_hash": None,
            "structured_data": None,
            "error": val["error"],
            "error_code": val["error_code"],
        }

    suffix = val["suffix"]
    file_hash = val["file_hash"]
    embedded_pdf_text = ""
    raw_images: List[bytes] = []

    if suffix == ".pdf":
        pdf_res = extract_pdf_pages(file_bytes)
        if not pdf_res["success"]:
            return {
                "success": False,
                "filename": filename,
                "file_hash": file_hash,
                "structured_data": None,
                "error": pdf_res["error"],
                "error_code": pdf_res.get("error_code"),
            }
        embedded_pdf_text = pdf_res.get("embedded_text", "")
        raw_images = pdf_res.get("page_images", [])
    else:
        raw_images = [file_bytes]

    # Preprocess image(s) with OpenCV
    preprocessed_pages: List[Dict[str, Any]] = []
    preprocessing_steps: List[str] = []
    try:
        for img_bytes in raw_images:
            prep = preprocess_receipt_image(img_bytes, document_type=doc_type)
            preprocessed_pages.append(prep)
            for s in prep["steps"]:
                if s not in preprocessing_steps:
                    preprocessing_steps.append(s)
    except ValueError as e:
        return {
            "success": False,
            "filename": filename,
            "file_hash": file_hash,
            "structured_data": None,
            "error": str(e),
            "error_code": "UNREADABLE_IMAGE",
        }
    except Exception as e:
        logger.exception("Image preprocessing failed")
        return {
            "success": False,
            "filename": filename,
            "file_hash": file_hash,
            "structured_data": None,
            "error": f"Image preprocessing failed: {e}",
            "error_code": "PREPROCESSING_ERROR",
        }

    enhanced_images_for_vision = [p["enhanced_png_bytes"] for p in preprocessed_pages]
    gemini_error: Optional[str] = None
    gemini_error_code: Optional[str] = None

    # 1. Try Gemini Vision primary engine
    gemini_key, _ = _get_gemini_config()
    if gemini_key:
        gem_res = extract_receipt_with_gemini(
            enhanced_images_for_vision, text_hint=embedded_pdf_text, document_type=doc_type
        )
        if gem_res["success"]:
            data = gem_res["data"]
            data["preprocessing_applied"] = preprocessing_steps
            data["document_type"] = doc_type
            data["is_handwritten"] = is_handwritten
            if is_handwritten:
                data["needs_review"] = True
            return {
                "success": True,
                "filename": filename,
                "file_hash": file_hash,
                "structured_data": data,
                "error": None,
                "error_code": None,
            }
        gemini_error = gem_res.get("error")
        gemini_error_code = gem_res.get("error_code")

    # 2. Try Tesseract local OCR fallback
    tess_res = extract_text_with_tesseract(preprocessed_pages)
    if tess_res["success"]:
        parsed = parse_receipt_text(tess_res["text"])
        parsed["ocr_engine"] = "tesseract"
        parsed["preprocessing_applied"] = preprocessing_steps
        parsed["document_type"] = doc_type
        parsed["is_handwritten"] = is_handwritten
        if is_handwritten:
            parsed["needs_review"] = True
        # Blend Tesseract word confidence with structural confidence
        parsed["overall_confidence"] = round(
            0.5 * parsed["overall_confidence"] + 0.5 * tess_res["confidence"], 1
        )
        return {
            "success": True,
            "filename": filename,
            "file_hash": file_hash,
            "structured_data": parsed,
            "error": None,
            "error_code": None,
        }

    # 3. For PDFs with embedded text layer, use PyMuPDF extracted text + rule-based parser
    if embedded_pdf_text and len(embedded_pdf_text) >= 15:
        parsed = parse_receipt_text(embedded_pdf_text)
        parsed["ocr_engine"] = "pymupdf_text"
        parsed["preprocessing_applied"] = preprocessing_steps + ["pdf_text_layer"]
        parsed["document_type"] = doc_type
        parsed["is_handwritten"] = is_handwritten
        if is_handwritten:
            parsed["needs_review"] = True
        return {
            "success": True,
            "filename": filename,
            "file_hash": file_hash,
            "structured_data": parsed,
            "error": None,
            "error_code": None,
        }

    # 4. All OCR engines failed or unavailable — return clear, actionable error (never silent empty!)
    reasons = []
    if gemini_error:
        reasons.append(f"Gemini Vision: {gemini_error}")
    elif not gemini_key:
        reasons.append("Gemini Vision: Not configured (set GEMINI_API_KEY or LLM_API_KEY in .env).")
    if tess_res.get("error"):
        reasons.append(f"Tesseract OCR: {tess_res['error']}")

    return {
        "success": False,
        "filename": filename,
        "file_hash": file_hash,
        "structured_data": None,
        "error": " | ".join(reasons),
        "error_code": gemini_error_code or tess_res.get("error_code") or "OCR_UNAVAILABLE",
    }


def save_pending_upload(file_bytes: bytes, filename: str) -> str:
    """Persist temporary uploaded receipt bytes on disk for review -> confirm flow."""
    upload_id = str(uuid.uuid4())
    suffix = Path(filename).suffix.lower() or ".png"
    pending_dir = os.path.join(RECEIPTS_UPLOAD_DIR, "pending")
    os.makedirs(pending_dir, exist_ok=True)
    target = os.path.join(pending_dir, f"{upload_id}{suffix}")
    with open(target, "wb") as f:
        f.write(file_bytes)
    return upload_id


def finalize_pending_upload(upload_id: Optional[str], receipt_id: int) -> Optional[str]:
    """Move a pending uploaded receipt file into confirmed storage."""
    if not upload_id or not re.fullmatch(r"[a-f0-9-]{36}", upload_id):
        return None
    pending_dir = os.path.join(RECEIPTS_UPLOAD_DIR, "pending")
    confirmed_dir = os.path.join(RECEIPTS_UPLOAD_DIR, "confirmed")
    os.makedirs(confirmed_dir, exist_ok=True)
    for ext in ALLOWED_EXTENSIONS:
        src = os.path.join(pending_dir, f"{upload_id}{ext}")
        if os.path.isfile(src):
            dst = os.path.join(confirmed_dir, f"receipt_{receipt_id}{ext}")
            shutil.move(src, dst)
            return f"uploads/receipts/confirmed/receipt_{receipt_id}{ext}"
    return None


# ─────────────────── Legacy Compatibility Wrapper ───────────────────

def extract_text_from_image(image_path: str) -> dict:
    """Legacy helper preserved for backward compatibility."""
    if not Path(image_path).exists():
        return {"success": False, "text": "", "error": "Image file not found."}
    with open(image_path, "rb") as f:
        data = f.read()
    return extract_text_from_bytes(data, image_path)


def extract_text_from_bytes(image_bytes: bytes, filename: str) -> dict:
    """Legacy helper that runs the full pipeline and returns raw text + structured_data."""
    res = process_receipt_document(image_bytes, filename)
    if not res["success"]:
        return {"success": False, "text": "", "error": res["error"], "structured_data": None}
    sd = res["structured_data"] or {}
    return {
        "success": True,
        "text": sd.get("raw_ocr_text", ""),
        "structured_data": sd,
        "error": None,
    }
