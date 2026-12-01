"""
Receipt Parser & Structured Normalizer
Deterministic extraction and validation for raw receipt OCR text AND LLM JSON output.
Supports Indian currency (₹ / Rs. / INR), GST (CGST/SGST/IGST), multiple date formats,
tabular multi-item lines, and uncertainty flagging.
"""
import re
from datetime import datetime, date
from typing import Optional, List, Dict, Any, Tuple


CATEGORY_KEYWORDS = {
    "Grains": ["rice", "basmati", "flour", "atta", "wheat", "maida", "suji", "poha", "oats"],
    "Pulses": ["dal", "toor", "moong", "chana", "masoor", "rajma", "lentil"],
    "Dairy": ["milk", "butter", "cheese", "paneer", "curd", "yogurt", "ghee", "cream", "amul"],
    "Oils": ["oil", "sunflower", "mustard", "olive", "groundnut", "refined"],
    "Beverages": ["tea", "coffee", "juice", "soda", "cola", "water", "chai", "drink"],
    "Packaged Food": ["maggi", "noodle", "biscuit", "chips", "snack", "bread", "jam", "sauce", "pasta"],
    "Staples": ["sugar", "salt", "spice", "masala", "turmeric", "chilli", "jeera"],
    "Produce": ["onion", "tomato", "potato", "apple", "banana", "veg", "fruit"],
    "Men": ["shirt", "t-shirt", "tshirt", "jeans", "trouser", "pant"],
    "Women": ["kurti", "saree", "dress", "top", "lehenga", "dupatta"],
    "Kids": ["frock", "kids", "baby"],
    "Personal Care": ["soap", "shampoo", "toothpaste", "detergent", "wash", "cream"],
    "Electronics": ["charger", "cable", "battery", "bulb", "led"],
}

NON_ITEM_LINE_KEYWORDS = (
    "subtotal", "sub total", "sub-total", "grand total", "net total", "net amount",
    "total amount", "amount payable", "total payable", "balance", "change", "cash",
    "card", "upi", "gpay", "phonepe", "paytm", "neft", "payment", "paid", "tender",
    "cgst", "sgst", "igst", "utgst", "gst", "vat", "tax", "cess",
    "discount", "disc", "savings", "less", "round off", "rounding",
    "thank you", "thanks", "visit again", "welcome", "gstin", "fssai", "tin", "pan",
    "invoice", "receipt", "bill no", "bill#", "inv no", "order no", "date", "time",
    "tel", "phone", "mob", "address", "road", "street", "city", "pin", "www", "http",
    "item", "qty", "rate", "price", "amount", "description", "particulars", "hsn",
    "sr no", "s.no", "sl no", "qty.", "mrp", "you saved", "customer", "cashier",
)


def infer_category(product_name: str) -> Optional[str]:
    if not product_name:
        return None
    low = product_name.lower()
    for cat, kws in CATEGORY_KEYWORDS.items():
        if any(kw in low for kw in kws):
            return cat
    return None


def parse_money(val: Any) -> Optional[float]:
    """Parse Indian/international currency strings like '₹ 1,25,000.50/-', 'Rs. 450', '$12.30'."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        if val != val:  # NaN
            return None
        return round(float(val), 2)
    s = str(val).strip()
    if not s:
        return None
    # Remove currency symbols and trailing '/-'
    s = re.sub(r"(?:₹|rs\.?|inr|\$|€|£)", "", s, flags=re.IGNORECASE)
    s = s.replace("/-", "").replace(",", "").strip()
    # Extract first valid signed decimal number
    m = re.search(r"-?\d+(?:\.\d{1,4})?", s)
    if not m:
        return None
    try:
        return round(float(m.group(0)), 2)
    except ValueError:
        return None


def parse_receipt_date(val: Any) -> Optional[str]:
    """Parse common receipt date formats and normalize to 'YYYY-MM-DD'."""
    if not val:
        return None
    if isinstance(val, date) and not isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, datetime):
        return val.date().isoformat()
    s = str(val).strip()
    if not s:
        return None

    # Clean ordinal suffixes (1st, 2nd, 3rd, 4th)
    s_clean = re.sub(r"(\d+)(st|nd|rd|th)\b", r"\1", s, flags=re.IGNORECASE).strip()

    formats = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%d/%m/%Y",
        "%d-%m-%Y",
        "%d.%m.%Y",
        "%d/%m/%y",
        "%d-%m-%y",
        "%d.%m.%y",
        "%d %b %Y",
        "%d %B %Y",
        "%d-%b-%Y",
        "%d-%b-%y",
        "%b %d, %Y",
        "%B %d, %Y",
        "%b %d %Y",
        "%m/%d/%Y",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(s_clean, fmt).date()
            if 1990 <= dt.year <= 2100:
                return dt.isoformat()
        except ValueError:
            continue

    # Try extracting date substring
    m = re.search(r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})\b", s_clean)
    if m and m.group(1) != s_clean:
        return parse_receipt_date(m.group(1))
    return None


def parse_receipt_time(val: Any) -> Optional[str]:
    if not val:
        return None
    s = str(val).strip()
    m = re.search(r"\b(\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AP]M)?)\b", s, re.IGNORECASE)
    return m.group(1).upper() if m else None


def detect_currency(text: str, default: str = "INR") -> str:
    if not text:
        return default
    if "₹" in text or re.search(r"\b(rs\.?|inr)\b", text, re.IGNORECASE):
        return "INR"
    if "$" in text or re.search(r"\busd\b", text, re.IGNORECASE):
        return "USD"
    if "€" in text or re.search(r"\beur\b", text, re.IGNORECASE):
        return "EUR"
    if "£" in text or re.search(r"\bgbp\b", text, re.IGNORECASE):
        return "GBP"
    return default


def _clean_merchant_line(line: str) -> bool:
    low = line.lower().strip()
    if len(low) < 3:
        return False
    skip = (
        "tax invoice", "retail invoice", "cash memo", "receipt", "bill of supply",
        "welcome", "gstin", "invoice", "bill no", "date", "tel", "phone", "mob",
        "original", "duplicate", "customer copy", "---", "===", "***",
    )
    if any(low == s or low.startswith(s + ":") or low.startswith(s + " ") for s in skip):
        return False
    # Avoid lines that are purely numbers/punctuation or look like priced line items
    if not re.search(r"[a-zA-Z]{2,}", line):
        return False
    if re.search(r"\d+\.\d{2}\s*$", line.strip()):
        return False
    return True


def _extract_labeled_amount(lines: List[str], patterns: List[str]) -> Optional[float]:
    for line in reversed(lines):
        for pat in patterns:
            if re.search(pat, line, re.IGNORECASE):
                # Find last money-like number on this line
                # Remove percentage tokens like 9% or 18% first so we don't grab tax rate
                cleaned = re.sub(r"\d+(?:\.\d+)?\s*%", "", line)
                nums = re.findall(r"(?:₹|rs\.?|inr|\$)?\s*(-?\d[\d,]*(?:\.\d{1,2})?)", cleaned, re.IGNORECASE)
                if nums:
                    val = parse_money(nums[-1])
                    if val is not None:
                        return val
    return None


def _parse_item_line(line: str) -> Optional[Dict[str, Any]]:
    """
    Attempt to parse a receipt line item into {product_name, quantity, unit_price, total_price}.
    Supports formats like:
      - Basmati Rice         2    60.00   120.00
      - Basmati Rice 2kg x 60.00          120.00
      - 2 x Amul Butter @ 55.00           110.00
      - Milk                 2 x 55        110.00
      - Sugar 1 kg           42.00
    """
    stripped = line.strip()
    if len(stripped) < 4:
        return None
    low = stripped.lower()

    # Skip separator lines or header/footer keywords
    if re.fullmatch(r"[-=*_.#\s]+", stripped):
        return None
    if any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in NON_ITEM_LINE_KEYWORDS):
        return None
    if re.match(r"^(?:total|net|gross|taxable|payable|paid|received|saved)\b", low):
        return None
    # Skip GSTIN / Phone / Date-only lines
    if re.search(r"\b\d{2}[A-Z]{5}\d{4}[A-Z]\d[Z0-9][A-Z0-9]\b", stripped):
        return None
    if re.search(r"\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b", stripped):
        return None

    # Pattern A: "<qty> x <name> [@] <unit_price> <total>" or "<name> <qty> x <unit_price> [=] <total>"
    m_x = re.match(
        r"^(?P<name>.+?)\s+(?P<qty>\d+(?:\.\d+)?)\s*(?:pcs|pc|kg|g|ltr|l|pkt|pack|nos|u)?\s*[xX*×@]\s*(?:₹|rs\.?|inr|\$)?\s*(?P<unit>\d[\d,]*(?:\.\d{1,2})?)(?:\s*=?\s*(?:₹|rs\.?|inr|\$)?\s*(?P<total>\d[\d,]*(?:\.\d{1,2})?))?\s*$",
        stripped,
    )
    if m_x:
        name = m_x.group("name").strip(" .:-•*")
        qty = float(m_x.group("qty"))
        unit = parse_money(m_x.group("unit")) or 0.0
        total = parse_money(m_x.group("total"))
        if total is None:
            total = round(qty * unit, 2)
        if len(name) >= 2 and re.search(r"[a-zA-Z]{2,}", name) and total >= 0:
            return {
                "product_name": name,
                "quantity": qty,
                "unit_price": unit,
                "total_price": total,
                "category": infer_category(name),
                "confidence": 85.0,
                "uncertain": False,
            }

    # Pattern B: "<qty> x <name> <total>" at start of line
    m_lead_qty = re.match(
        r"^(?P<qty>\d+(?:\.\d+)?)\s*[xX*×]\s+(?P<name>[A-Za-z].+?)\s+(?:₹|rs\.?|inr|\$)?\s*(?P<total>\d[\d,]*(?:\.\d{1,2})?)\s*$",
        stripped,
    )
    if m_lead_qty:
        qty = float(m_lead_qty.group("qty"))
        name = m_lead_qty.group("name").strip(" .:-•*")
        total = parse_money(m_lead_qty.group("total")) or 0.0
        unit = round(total / qty, 2) if qty > 0 else total
        if len(name) >= 2:
            return {
                "product_name": name,
                "quantity": qty,
                "unit_price": unit,
                "total_price": total,
                "category": infer_category(name),
                "confidence": 80.0,
                "uncertain": False,
            }

    # Pattern C: Tabular trailing numbers: "<name>   <num1>   <num2>   <num3>"
    # Strip optional leading serial number like "1." or "1)"
    no_sr = re.sub(r"^\d{1,2}[.)]\s+", "", stripped)
    # Match name followed by 1 to 3 numeric columns at the end
    m_cols = re.match(
        r"^(?P<name>[A-Za-z][A-Za-z0-9\s&/()'.,%-]{1,60}?)\s+"
        r"(?P<nums>(?:(?:₹|rs\.?|inr|\$)?\s*\d[\d,]*(?:\.\d{1,2})?(?:\s+|$)){1,3})$",
        no_sr,
        re.IGNORECASE,
    )
    if m_cols:
        name = m_cols.group("name").strip(" .:-•*")
        raw_nums = re.findall(r"\d[\d,]*(?:\.\d{1,2})?", m_cols.group("nums"))
        nums = [parse_money(n) for n in raw_nums]
        nums = [n for n in nums if n is not None]
        if not name or not nums or not re.search(r"[a-zA-Z]{2,}", name):
            return None

        qty, unit, total = 1.0, 0.0, 0.0
        conf = 75.0
        uncertain = False

        if len(nums) == 3:
            # Usually: qty, unit_price, total_price (verify qty * unit ≈ total)
            q, u, t = nums
            if q > 0 and abs(q * u - t) <= max(1.0, 0.05 * t):
                qty, unit, total = q, u, t
                conf = 90.0
            elif u > 0 and abs(u * q - t) <= max(1.0, 0.05 * t):
                qty, unit, total = q, u, t
                conf = 85.0
            else:
                # Could be unit_price, qty, total or MRP, unit_price, total
                if u > 0 and abs(u - t) < 0.01:
                    qty, unit, total = 1.0, u, t
                else:
                    qty, unit, total = q if q > 0 else 1.0, u, t
                    uncertain = True
                    conf = 60.0
        elif len(nums) == 2:
            a, b = nums
            # Could be (qty, total) OR (unit_price, total)
            if a > 0 and a <= 50 and b >= a and (float(a).is_integer() or a < 10):
                qty = a
                total = b
                unit = round(total / qty, 2)
                conf = 75.0
            elif abs(a - b) < 0.01:
                qty, unit, total = 1.0, a, b
                conf = 82.0
            else:
                qty, unit, total = 1.0, a, b
                uncertain = True
                conf = 58.0
        elif len(nums) == 1:
            total = nums[0]
            unit = total
            qty = 1.0
            conf = 68.0
            uncertain = True

        # Reject implausible phone numbers / huge IDs
        if total > 10_000_000 or total <= 0:
            return None

        return {
            "product_name": name,
            "quantity": qty,
            "unit_price": unit,
            "total_price": total,
            "category": infer_category(name),
            "confidence": conf,
            "uncertain": uncertain,
        }

    return None


def parse_receipt_text(raw_text: str) -> Dict[str, Any]:
    """
    Parse raw OCR/PDF receipt text into the canonical structured receipt dictionary.
    Never invents missing values; marks missing/ambiguous fields in uncertain_fields.
    """
    text = (raw_text or "").strip()
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    currency = detect_currency(text, "INR")

    # 1. Merchant Name (first clean header line)
    merchant_name = None
    for ln in lines[:6]:
        if _clean_merchant_line(ln):
            merchant_name = re.sub(r"\s{2,}", " ", ln).strip(" *=-:")
            break

    # 2. Receipt / Invoice Number
    receipt_number = None
    m_rec = re.search(
        r"(?:receipt|invoice|inv|bill|order|memo)\s*(?:no\.?|number|#|:)?\s*[:#-]?\s*([A-Z0-9][A-Z0-9/_-]{2,24})",
        text,
        re.IGNORECASE,
    )
    if m_rec:
        cand = m_rec.group(1).strip()
        if cand.lower() not in ("date", "time", "total", "copy", "invoice", "tax"):
            receipt_number = cand

    # 3. Date & Time
    transaction_date = None
    m_date_labeled = re.search(
        r"(?:date|dated|dt)\s*[:\-]?\s*([A-Za-z0-9,./ -]{6,22})",
        text,
        re.IGNORECASE,
    )
    if m_date_labeled:
        transaction_date = parse_receipt_date(m_date_labeled.group(1))
    if not transaction_date:
        m_date_any = re.search(
            r"\b(\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}|\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4})\b",
            text,
        )
        if m_date_any:
            transaction_date = parse_receipt_date(m_date_any.group(1))

    transaction_time = parse_receipt_time(text)

    # 4. Payment Method
    payment_method = None
    pm_map = [
        (r"\b(upi|gpay|google\s*pay|phonepe|paytm|bhim)\b", "UPI"),
        (r"\b(credit\s*card|debit\s*card|visa|mastercard|rupay|card)\b", "Card"),
        (r"\b(net\s*banking|neft|imps|rtgs)\b", "Bank Transfer"),
        (r"\b(cash)\b", "Cash"),
    ]
    for pat, label in pm_map:
        if re.search(pat, text, re.IGNORECASE):
            payment_method = label
            break

    # 5. Tax (handle CGST + SGST without double-counting total GST)
    cgst = _extract_labeled_amount(lines, [r"\bcgst\b"])
    sgst = _extract_labeled_amount(lines, [r"\bsgst\b"])
    igst = _extract_labeled_amount(lines, [r"\bigst\b"])
    if cgst is not None or sgst is not None:
        tax = round((cgst or 0.0) + (sgst or 0.0) + (igst or 0.0), 2)
    elif igst is not None:
        tax = igst
    else:
        tax = _extract_labeled_amount(lines, [r"\b(?:total\s*)?(?:gst|vat|tax)\b"])

    # 6. Discount
    discount = _extract_labeled_amount(lines, [r"\b(?:discount|disc\.?|savings|less)\b"])

    # 7. Subtotal & Grand Total
    subtotal = _extract_labeled_amount(lines, [r"\bsub\s*-?\s*total\b", r"\btaxable\s*(?:value|amount)\b"])
    total_amount = _extract_labeled_amount(
        lines,
        [
            r"\bgrand\s*total\b",
            r"\bnet\s*(?:amount|payable|total)\b",
            r"\bamount\s*payable\b",
            r"\btotal\s*amount\b",
            r"^\s*total\b",
            r"\btotal\s*[:₹r$]",
        ],
    )

    # 8. Items
    items: List[Dict[str, Any]] = []
    for ln in lines:
        parsed_item = _parse_item_line(ln)
        if parsed_item:
            items.append(parsed_item)

    payload = {
        "merchant_name": merchant_name,
        "receipt_number": receipt_number,
        "transaction_date": transaction_date,
        "transaction_time": transaction_time,
        "transaction_type": "sale",
        "currency": currency,
        "subtotal": subtotal,
        "tax": tax,
        "discount": discount,
        "total_amount": total_amount,
        "payment_method": payment_method,
        "items": items,
        "raw_ocr_text": text,
    }
    return normalize_receipt_payload(payload, raw_ocr_text=text)


def normalize_receipt_payload(raw: Dict[str, Any], raw_ocr_text: str = "") -> Dict[str, Any]:
    """
    Validate, reconcile, and normalize any receipt dictionary (from Gemini Vision or regex parser)
    into the exact canonical receipt schema with uncertainty flags and overall_confidence.
    """
    uncertain_fields: List[str] = []

    merchant_name = (raw.get("merchant_name") or "").strip() or None
    if not merchant_name:
        uncertain_fields.append("merchant_name")

    receipt_number = (raw.get("receipt_number") or "").strip() or None
    transaction_date = parse_receipt_date(raw.get("transaction_date"))
    if not transaction_date:
        uncertain_fields.append("transaction_date")

    transaction_time = parse_receipt_time(raw.get("transaction_time"))
    currency = (raw.get("currency") or "").strip().upper() or detect_currency(raw_ocr_text, "INR")
    if len(currency) > 10:
        currency = "INR"

    tx_type = str(raw.get("transaction_type") or "sale").lower().strip()
    if tx_type not in ("sale", "purchase"):
        tx_type = "sale"

    payment_method = (raw.get("payment_method") or "").strip() or None

    # Normalize items
    raw_items = raw.get("items") or []
    items: List[Dict[str, Any]] = []
    for it in raw_items:
        if not isinstance(it, dict):
            continue
        pname = str(it.get("product_name") or it.get("name") or "").strip()
        if not pname:
            continue
        qty = parse_money(it.get("quantity"))
        if qty is None or qty <= 0:
            qty = 1.0
        unit_price = parse_money(it.get("unit_price"))
        total_price = parse_money(it.get("total_price"))

        item_uncertain = bool(it.get("uncertain", False))
        if unit_price is None and total_price is not None and qty > 0:
            unit_price = round(total_price / qty, 2)
        elif total_price is None and unit_price is not None:
            total_price = round(qty * unit_price, 2)
        elif unit_price is None and total_price is None:
            unit_price = 0.0
            total_price = 0.0
            item_uncertain = True

        # Check arithmetic mismatch on line item
        if qty > 0 and unit_price > 0 and abs((qty * unit_price) - total_price) > max(1.0, 0.05 * total_price):
            item_uncertain = True

        conf = it.get("confidence")
        try:
            conf_val = float(conf) if conf is not None else (65.0 if item_uncertain else 85.0)
        except (TypeError, ValueError):
            conf_val = 70.0
        if conf_val <= 1.0 and conf_val > 0:
            conf_val = round(conf_val * 100.0, 1)
        conf_val = max(0.0, min(100.0, round(conf_val, 1)))
        if conf_val < 70.0:
            item_uncertain = True

        items.append({
            "product_name": pname,
            "quantity": round(float(qty), 3),
            "unit_price": round(float(unit_price), 2),
            "total_price": round(float(total_price), 2),
            "category": (it.get("category") or "").strip() or infer_category(pname),
            "confidence": conf_val,
            "uncertain": item_uncertain,
            "product_id": it.get("product_id"),
        })

    if not items:
        uncertain_fields.append("items")

    items_sum = round(sum(i["total_price"] for i in items), 2)
    subtotal = parse_money(raw.get("subtotal"))
    tax = parse_money(raw.get("tax"))
    discount = parse_money(raw.get("discount"))
    total_amount = parse_money(raw.get("total_amount"))

    if tax is None:
        tax = 0.0
    if discount is None:
        discount = 0.0

    # Reconcile subtotal and total without inventing numbers when none exist
    if subtotal is None and items_sum > 0:
        subtotal = items_sum
    elif subtotal is None and total_amount is not None:
        subtotal = round(max(0.0, total_amount - tax + discount), 2)
    elif subtotal is None:
        subtotal = 0.0

    if total_amount is None:
        if items_sum > 0 or subtotal > 0:
            base = subtotal if subtotal > 0 else items_sum
            total_amount = round(max(0.0, base + tax - discount), 2)
            uncertain_fields.append("total_amount")
        else:
            total_amount = 0.0
            uncertain_fields.append("total_amount")

    # Check if subtotal + tax - discount matches total_amount
    expected_total = round(max(0.0, subtotal + tax - discount), 2)
    if total_amount > 0 and expected_total > 0 and abs(expected_total - total_amount) > max(2.0, 0.03 * total_amount):
        if "total_amount" not in uncertain_fields:
            uncertain_fields.append("total_amount")

    # Compute overall confidence
    provided_conf = raw.get("overall_confidence")
    if provided_conf is not None:
        try:
            overall_confidence = float(provided_conf)
            if 0 < overall_confidence <= 1.0:
                overall_confidence *= 100.0
        except (TypeError, ValueError):
            overall_confidence = 0.0
    else:
        score = 45.0
        if merchant_name:
            score += 10.0
        if transaction_date:
            score += 10.0
        if total_amount > 0:
            score += 15.0
        if items:
            avg_item_conf = sum(i["confidence"] for i in items) / len(items)
            score = 0.55 * score + 0.45 * avg_item_conf + 12.0
        if "total_amount" in uncertain_fields:
            score -= 15.0
        overall_confidence = max(10.0, min(98.0, score))

    overall_confidence = round(max(0.0, min(100.0, overall_confidence)), 1)
    needs_review = bool(
        uncertain_fields
        or overall_confidence < 80.0
        or any(i["uncertain"] for i in items)
    )

    return {
        "merchant_name": merchant_name,
        "receipt_number": receipt_number,
        "transaction_date": transaction_date,
        "transaction_time": transaction_time,
        "transaction_type": tx_type,
        "currency": currency,
        "subtotal": round(float(subtotal), 2),
        "tax": round(float(tax), 2),
        "discount": round(float(discount), 2),
        "total_amount": round(float(total_amount), 2),
        "payment_method": payment_method,
        "items": items,
        "raw_ocr_text": raw_ocr_text or raw.get("raw_ocr_text") or "",
        "overall_confidence": overall_confidence,
        "uncertain_fields": list(dict.fromkeys(uncertain_fields)),
        "needs_review": needs_review,
        "ocr_engine": raw.get("ocr_engine"),
        "preprocessing_applied": raw.get("preprocessing_applied") or [],
    }
