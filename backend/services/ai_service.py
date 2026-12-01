"""
AI / LLM Service
- Reads LLM_PROVIDER, LLM_API_KEY / GEMINI_API_KEY, and GEMINI_MODEL from environment.
- Supported providers:
    gemini  → google-genai SDK (google.genai)
    openai  → openai SDK v3.x  (openai.OpenAI)
- Supports multilingual generation (English, Hindi, Marathi, extensible).
- Falls back cleanly to deterministic analytical responses if API key is missing or API fails.
- The LLM NEVER executes SQL or invents metrics — it only explains verified facts.
"""
import os
import re
import time
import json
import logging
import warnings
from typing import Optional, Dict, Any, Tuple

logger = logging.getLogger(__name__)

SUPPORTED_LANGUAGES: Dict[str, Dict[str, str]] = {
    "english": {"code": "en", "name": "English", "native": "English"},
    "en": {"code": "en", "name": "English", "native": "English"},
    "hindi": {"code": "hi", "name": "Hindi", "native": "हिन्दी"},
    "hi": {"code": "hi", "name": "Hindi", "native": "हिन्दी"},
    "marathi": {"code": "mr", "name": "Marathi", "native": "मराठी"},
    "mr": {"code": "mr", "name": "Marathi", "native": "मराठी"},
}


def normalize_language(language: Optional[str]) -> str:
    """Resolve user/API language input to a canonical language name (extensible)."""
    if not language or not str(language).strip():
        return "English"
    raw = str(language).strip()
    meta = SUPPORTED_LANGUAGES.get(raw.lower())
    if meta:
        return meta["name"]
    # Extensible: allow custom languages like "Gujarati" or "Tamil" cleanly
    return raw.title()


def language_prompt_instruction(language: Optional[str]) -> str:
    lang = normalize_language(language)
    if lang == "English":
        return "Respond in clear, professional English."
    return (
        f"Respond completely in {lang} (using natural {lang} script/terminology). "
        f"CRITICAL: Keep all product names, numbers, currency values, dates, and quantities exact and untranslated/unaltered."
    )


def _get_llm_config() -> Tuple[str, str, str]:
    provider = (os.getenv("LLM_PROVIDER") or "gemini").lower().strip()
    api_key = (os.getenv("LLM_API_KEY") or "").strip()
    if not api_key and provider == "gemini":
        api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key and provider == "openai":
        api_key = (os.getenv("OPENAI_API_KEY") or "").strip()
    model = (os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite").strip()
    return provider, api_key, model


def is_demo_mode() -> bool:
    _, api_key, _ = _get_llm_config()
    return not bool(api_key)


# Compatibility constant for existing imports
DEMO_MODE = is_demo_mode()


# ─────────────────── Low-level LLM Calls ───────────────────

DEFAULT_GEMINI_FALLBACKS = ("gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-4-hydrogen")


def _is_transient_gemini_error(exc: Exception) -> bool:
    msg = f"{type(exc).__name__} {exc}".lower()
    transient_markers = (
        "503", "429", "502", "504",
        "unavailable", "resource_exhausted", "overloaded",
        "high demand", "rate limit", "temporarily", "timeout",
    )
    return any(m in msg for m in transient_markers)


def _get_gemini_model_chain(primary_model: str) -> list:
    env_fallbacks = [
        m.strip() for m in (os.getenv("GEMINI_FALLBACK_MODELS") or "").split(",") if m.strip()
    ]
    candidates = [primary_model] + (env_fallbacks or list(DEFAULT_GEMINI_FALLBACKS))
    seen = set()
    chain = []
    for m in candidates:
        if m and m not in seen:
            seen.add(m)
            chain.append(m)
    return chain


def call_gemini_with_retry(client: Any, primary_model: str, contents: Any, config: Any) -> Tuple[Any, str]:
    """Call Gemini generate_content with short backoff retries and fallback models on 503/429 spikes."""
    models = _get_gemini_model_chain(primary_model)
    last_exc: Optional[Exception] = None
    for idx, model_name in enumerate(models):
        for attempt in range(2):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
                return resp, model_name
            except Exception as exc:
                last_exc = exc
                if not _is_transient_gemini_error(exc):
                    raise
                logger.warning(
                    "Gemini transient error on %s (attempt %d): %s",
                    model_name,
                    attempt + 1,
                    exc,
                )
                if attempt == 0:
                    time.sleep(0.8)
        if idx < len(models) - 1:
            time.sleep(0.4)
    raise last_exc  # type: ignore[misc]


def _call_gemini(prompt: str, api_key: str, model: str) -> str:
    logging.getLogger("google.genai").setLevel(logging.ERROR)
    warnings.filterwarnings("ignore", message=".*AFC.*")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=api_key)
    response, _ = call_gemini_with_retry(
        client=client,
        primary_model=model,
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.3,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        ),
    )
    return (response.text or "").strip()


def _call_openai(prompt: str, api_key: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[{"role": "user", "content": prompt}],
        temperature=0.3,
    )
    return (response.choices[0].message.content or "").strip()


def _call_llm(prompt: str) -> Optional[str]:
    provider, api_key, model = _get_llm_config()
    if not api_key:
        return None
    try:
        if provider == "gemini":
            return _call_gemini(prompt, api_key, model)
        elif provider == "openai":
            return _call_openai(prompt, api_key)
        else:
            logger.warning("Unknown LLM_PROVIDER '%s' — using deterministic fallback.", provider)
            return None
    except Exception as e:
        logger.error("LLM call failed (%s): %s", provider, e)
        return None


def _strip_json_fences(raw: str) -> str:
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.IGNORECASE)
        s = re.sub(r"\s*```$", "", s)
    return s.strip()


# ─────────────────── Deterministic Multilingual Fallbacks ───────────────────

def _demo_insights(context: dict, language: str = "English") -> dict:
    lang = normalize_language(language)
    summary = context.get("summary", {})
    revenue = summary.get("total_revenue", 0)
    expenses = summary.get("total_expenses", 0)
    profit = summary.get("estimated_profit", 0)
    num_tx = summary.get("num_transactions", 0)
    growth = summary.get("sales_growth_pct")
    exp_growth = summary.get("expense_growth_pct")
    top = context.get("top_products", [])
    low_stock = context.get("low_stock_products", [])
    nearing = context.get("nearing_stockout", [])
    slow = context.get("slow_moving_products", [])

    if num_tx == 0 and revenue == 0:
        if lang == "Hindi":
            return {
                "summary": "इस अवधि के लिए कोई पुष्ट बिक्री लेनदेन नहीं मिला। विश्लेषण देखने के लिए रसीद अपलोड करें या बिक्री डेटा जोड़ें।",
                "key_problems": ["चयनित अवधि के लिए पर्याप्त बिक्री डेटा उपलब्ध नहीं है।"],
                "recommendations": ["डेटा इनपुट / रसीद OCR द्वारा रसीदें अपलोड करें या डेमो डेटा लोड करें।"],
                "action_plan": [{
                    "priority": "MEDIUM",
                    "issue": "इस अवधि में कोई लेनदेन दर्ज नहीं है।",
                    "action": "अपनी हालिया रसीदें स्कैन करें और पुष्टि करें।",
                    "reason": "सत्यापित बिक्री डेटा से विश्लेषण और स्टॉक अलर्ट सटीक बनते हैं।",
                }],
            }
        if lang == "Marathi":
            return {
                "summary": "या कालावधीसाठी कोणतेही प्रमाणित विक्री व्यवहार आढळले नाहीत. विश्लेषण पाहण्यासाठी पावती अपलोड करा किंवा विक्री डेटा जोडा.",
                "key_problems": ["निवडलेल्या कालावधीसाठी पुरेसा विक्री डेटा उपलब्ध नाही."],
                "recommendations": ["पावती OCR द्वारे पावत्या अपलोड करा किंवा डेमो डेटा लोड करा."],
                "action_plan": [{
                    "priority": "MEDIUM",
                    "issue": "या कालावधीत कोणतेही व्यवहार नोंदवलेले नाहीत.",
                    "action": "तुमच्या अलीकडील पावत्या स्कॅन करून पुष्टी करा.",
                    "reason": "अचूक व्यवसाय विश्लेषणासाठी सत्यापित डेटा आवश्यक आहे.",
                }],
            }
        return {
            "summary": "No confirmed sales transactions were found for this period yet. Upload a receipt or import sales records to unlock operational insights.",
            "key_problems": ["Insufficient sales data for the selected period."],
            "recommendations": ["Upload receipts via Data Input & OCR or load sample business data."],
            "action_plan": [
                {
                    "priority": "MEDIUM",
                    "issue": "No transaction history recorded in this period.",
                    "action": "Scan and confirm your recent receipts or import historical CSV sales.",
                    "reason": "Verified transaction data powers analytics, stock tracking, and forecasting.",
                }
            ],
        }

    top_name = top[0]["product_name"] if top else "N/A"
    low_names = ", ".join([p["name"] for p in low_stock[:5]]) if low_stock else None
    slow_names = ", ".join(slow[:3]) if slow else None

    if lang == "Hindi":
        summary_text = (
            f"कुल राजस्व: {revenue:,.2f} ({num_tx} लेनदेन) | कुल खर्च: {expenses:,.2f} | "
            f"अनुमानित लाभ: {profit:,.2f}। शीर्ष उत्पाद: {top_name}।"
        )
        problems = []
        if exp_growth is not None and growth is not None and exp_growth > growth:
            problems.append(f"खर्च ({exp_growth}%) बिक्री ({growth}%) से तेज़ी से बढ़े हैं।")
        if low_stock:
            problems.append(f"{len(low_stock)} उत्पाद कम स्टॉक में हैं: {low_names}।")
        if profit < 0:
            problems.append("वर्तमान अवधि में व्यवसाय शुद्ध घाटे में है।")
        if not problems:
            problems.append("वर्तमान अवधि में कोई गंभीर समस्या नहीं पाई गई।")

        recommendations = [f"शीर्ष उत्पाद {top_name} का पर्याप्त स्टॉक और प्रचार बनाए रखें।"]
        if low_names:
            recommendations.append(f"कम स्टॉक वाले उत्पादों को तुरंत रीस्टॉक करें: {low_names}।")
        if slow_names:
            recommendations.append(f"धीमी बिक्री वाले उत्पादों पर ऑफर चलाएं: {slow_names}।")

        action_plan = []
        for p in low_stock[:3]:
            action_plan.append({
                "priority": "HIGH",
                "issue": f"{p['name']} का स्टॉक {p['current_stock']} {p.get('unit', 'units')} बचा है (न्यूनतम स्तर: {p['reorder_level']})।",
                "action": f"{p['name']} का तुरंत रीऑर्डर करें।",
                "reason": "स्टॉक खत्म होने से सीधी बिक्री का नुकसान होता है।",
            })
        if slow_names:
            action_plan.append({
                "priority": "MEDIUM",
                "issue": f"इस अवधि में बिना बिक्री वाले उत्पाद: {slow_names}।",
                "action": "बंडल ऑफर या छूट अभियान चलाएं।",
                "reason": "रुका हुआ स्टॉक कार्यशील पूंजी को अवरुद्ध करता है।",
            })
        if not action_plan:
            action_plan.append({
                "priority": "LOW",
                "issue": "व्यवसाय संचालन स्थिर है।",
                "action": "साप्ताहिक रसीदें और भौतिक स्टॉक की जांच जारी रखें।",
                "reason": "नियमित डेटा से पूर्वानुमान सटीक रहता है।",
            })
        return {
            "summary": summary_text,
            "key_problems": problems,
            "recommendations": recommendations,
            "action_plan": action_plan,
        }

    if lang == "Marathi":
        summary_text = (
            f"एकूण महसूल: {revenue:,.2f} ({num_tx} व्यवहार) | एकूण खर्च: {expenses:,.2f} | "
            f"अंदाजे नफा: {profit:,.2f}. सर्वाधिक विक्री होणारे उत्पादन: {top_name}."
        )
        problems = []
        if exp_growth is not None and growth is not None and exp_growth > growth:
            problems.append(f"खर्च ({exp_growth}%) विक्रीपेक्षा ({growth}%) वेगाने वाढले आहेत.")
        if low_stock:
            problems.append(f"{len(low_stock)} उत्पादनांचा साठा कमी आहे: {low_names}.")
        if profit < 0:
            problems.append("सध्याच्या कालावधीत व्यवसाय निव्वळ तोट्यात आहे.")
        if not problems:
            problems.append("सध्याच्या कालावधीत कोणतीही गंभीर समस्या आढळली नाही.")

        recommendations = [f"शीर्ष उत्पादन {top_name} साठी पुरेसा साठा आणि जाहिरात ठेवा."]
        if low_names:
            recommendations.append(f"कमी साठा असलेली उत्पादने त्वरित भरून काढा: {low_names}.")
        if slow_names:
            recommendations.append(f"मंद विक्री होणाऱ्या उत्पादनांवर सवलत मोहीम राबवा: {slow_names}.")

        action_plan = []
        for p in low_stock[:3]:
            action_plan.append({
                "priority": "HIGH",
                "issue": f"{p['name']} चा साठा {p['current_stock']} {p.get('unit', 'units')} शिल्लक आहे (किमान पातळी: {p['reorder_level']}).",
                "action": f"{p['name']} त्वरित पुन्हा ऑर्डर करा.",
                "reason": "साठा संपल्यास थेट विक्रीचे नुकसान होते.",
            })
        if slow_names:
            action_plan.append({
                "priority": "MEDIUM",
                "issue": f"या कालावधीत विक्री न झालेली उत्पादने: {slow_names}.",
                "action": "बंडल ऑफर किंवा विशेष सवलत जाहीर करा.",
                "reason": "पडून राहिलेला साठा भांडवल अडकवून ठेवतो.",
            })
        if not action_plan:
            action_plan.append({
                "priority": "LOW",
                "issue": "व्यवसाय कामकाज स्थिर आहे.",
                "action": "दर आठवड्याला पावत्या व प्रत्यक्ष साठ्याची तपासणी सुरू ठेवा.",
                "reason": "सातत्यपूर्ण नोंदीमुळे अंदाज अचूक राहतात.",
            })
        return {
            "summary": summary_text,
            "key_problems": problems,
            "recommendations": recommendations,
            "action_plan": action_plan,
        }

    # English fallback
    growth_text = (
        f"up {growth}%" if growth is not None and growth > 0
        else (f"down {abs(growth)}%" if growth is not None and growth < 0 else "unchanged")
    )
    exp_text = f"up {exp_growth}%" if exp_growth is not None and exp_growth > 0 else "stable"

    summary_text = (
        f"Revenue: {revenue:,.2f} across {num_tx} transactions | "
        f"Expenses: {expenses:,.2f} | Est. Profit: {profit:,.2f}. "
        f"Sales are {growth_text} vs the previous period and expenses are {exp_text}. "
        f"Top-performing product: {top_name}."
    )

    problems = []
    if exp_growth is not None and growth is not None and exp_growth > growth:
        problems.append(f"Expenses grew ({exp_text}) faster than sales ({growth_text}), squeezing margins.")
    if low_stock:
        problems.append(f"Low stock alert for {len(low_stock)} item(s): {low_names}.")
    if nearing:
        critical = [p["name"] for p in nearing if p.get("days_until_stockout") is not None and p["days_until_stockout"] <= 7]
        if critical:
            problems.append(f"Rapid stock depletion risk (<=7 days remaining): {', '.join(critical[:4])}.")
    if profit < 0:
        problems.append("Business is currently operating at a net loss for this period.")
    if not problems:
        problems.append("No critical anomalies detected in the current period.")

    recommendations = [
        f"Prioritize inventory availability and promotions for top seller: {top_name}.",
    ]
    if low_names:
        recommendations.append(f"Restock low-inventory items immediately: {low_names}.")
    if slow_names:
        recommendations.append(f"Bundle or discount slow-moving products: {slow_names}.")
    if expenses > 0:
        recommendations.append("Audit top expense categories to protect operating margins.")

    action_plan = []
    for p in low_stock[:3]:
        action_plan.append({
            "priority": "HIGH",
            "issue": f"{p['name']} is at {p['current_stock']} {p.get('unit', 'units')} (reorder level: {p['reorder_level']}).",
            "action": f"Reorder {p['name']} before stock runs out.",
            "reason": "Stock-outs directly cause lost sales.",
        })
    if exp_growth is not None and growth is not None and exp_growth > growth:
        action_plan.append({
            "priority": "HIGH",
            "issue": "Expense growth is outpacing revenue growth.",
            "action": "Review expense categories and trim discretionary spend.",
            "reason": "Sustained expense growth erodes net profitability.",
        })
    if slow_names:
        action_plan.append({
            "priority": "MEDIUM",
            "issue": f"Products with zero sales this period: {slow_names}.",
            "action": "Run a targeted promotion or bundle offer to clear slow stock.",
            "reason": "Stagnant inventory ties up working capital.",
        })
    if not action_plan:
        action_plan.append({
            "priority": "LOW",
            "issue": "Operations are tracking steadily.",
            "action": "Continue logging daily receipts and reconciling physical stock weekly.",
            "reason": "Consistent data keeps forecasts and reorder alerts accurate.",
        })

    return {
        "summary": summary_text,
        "key_problems": problems,
        "recommendations": recommendations,
        "action_plan": action_plan,
    }


def _deterministic_chat_reply(
    question: str,
    context: dict,
    business_name: str,
    language: str = "English",
) -> str:
    """Answer business questions accurately from verified DB metrics in the requested language."""
    lang = normalize_language(language)
    s = context.get("summary", {})
    last_7 = context.get("last_7_days_summary", {})
    top = context.get("top_products", [])
    least = context.get("least_selling_products", [])
    low_stock = context.get("low_stock_products", [])
    nearing = context.get("nearing_stockout", [])
    slow = context.get("slow_moving_products", [])
    cats = context.get("sales_by_category", [])

    if s.get("num_transactions", 0) == 0 and s.get("total_revenue", 0) == 0 and not low_stock:
        if lang == "Hindi":
            return f"{business_name} के लिए उत्तर देने हेतु अभी पर्याप्त लेनदेन डेटा उपलब्ध नहीं है। कृपया पहले कम से कम एक रसीद अपलोड और पुष्ट करें।"
        if lang == "Marathi":
            return f"{business_name} साठी उत्तर देण्यासाठी सध्या पुरेसा व्यवहार डेटा उपलब्ध नाही. कृपया आधी किमान एक पावती अपलोड करून पुष्टी करा."
        return (
            f"There is currently insufficient transaction data for {business_name} to answer that accurately. "
            "Please upload and confirm at least one receipt or import sales data first."
        )

    q = (question or "").lower()

    if any(k in q for k in ("last week", "7 day", "past week", "weekly", "पिछले सप्ताह", "मागील आठवड")):
        if lang == "Hindi":
            return (
                f"पिछले 7 दिनों ({last_7.get('period_start')} से {last_7.get('period_end')}) में "
                f"{business_name} का कुल राजस्व {last_7.get('total_revenue', 0):,.2f} रहा "
                f"({last_7.get('num_transactions', 0)} लेनदेन, {last_7.get('total_products_sold', 0)} इकाइयाँ बेची गईं) "
                f"और खर्च {last_7.get('total_expenses', 0):,.2f} रहा।"
            )
        if lang == "Marathi":
            return (
                f"मागील 7 दिवसांत ({last_7.get('period_start')} ते {last_7.get('period_end')}) "
                f"{business_name} चा एकूण महसूल {last_7.get('total_revenue', 0):,.2f} झाला "
                f"({last_7.get('num_transactions', 0)} व्यवहार, {last_7.get('total_products_sold', 0)} नग विकले) "
                f"आणि खर्च {last_7.get('total_expenses', 0):,.2f} होता."
            )
        return (
            f"Over the last 7 days ({last_7.get('period_start')} to {last_7.get('period_end')}), "
            f"{business_name} generated {last_7.get('total_revenue', 0):,.2f} in revenue across "
            f"{last_7.get('num_transactions', 0)} transactions ({last_7.get('total_products_sold', 0)} units sold), "
            f"with expenses of {last_7.get('total_expenses', 0):,.2f}."
        )

    if any(k in q for k in ("highest revenue", "top product", "best selling", "most selling", "most sold", "top selling", "अधिक", "सर्वाधिक")):
        if not top:
            if lang == "Hindi":
                return "इस अवधि में अभी तक उत्पाद-वार बिक्री दर्ज नहीं हुई है।"
            if lang == "Marathi":
                return "या कालावधीत अद्याप उत्पादननिहाय विक्री नोंदवली गेलेली नाही."
            return "No product-level sales have been recorded in this period yet."
        by_rev = sorted(top, key=lambda x: x["total_revenue"], reverse=True)[:3]
        by_qty = sorted(top, key=lambda x: x["total_quantity"], reverse=True)[:3]
        rev_str = "; ".join(f"{p['product_name']} ({p['total_revenue']:,.2f}, {p['total_quantity']} units)" for p in by_rev)
        qty_str = "; ".join(f"{p['product_name']} ({p['total_quantity']} units)" for p in by_qty)
        if lang == "Hindi":
            return f"सर्वाधिक राजस्व वाले उत्पाद: {rev_str}। सर्वाधिक बिक्री मात्रा: {qty_str}।"
        if lang == "Marathi":
            return f"सर्वाधिक महसूल मिळवणारी उत्पादने: {rev_str}. सर्वाधिक विक्री प्रमाण: {qty_str}."
        return f"Highest-revenue products: {rev_str}. Most units sold: {qty_str}."

    if any(k in q for k in ("slow", "least", "lowest", "worst", "not selling", "धीमी", "मंद")):
        if slow:
            if lang == "Hindi":
                return f"पिछले 30 दिनों में शून्य बिक्री वाले उत्पाद: {', '.join(slow[:8])}। बंडल छूट या प्रचार पर विचार करें।"
            if lang == "Marathi":
                return f"मागील 30 दिवसांत शून्य विक्री झालेली उत्पादने: {', '.join(slow[:8])}. बंडल सवलत किंवा जाहिरातीचा विचार करा."
            return (
                f"Products with zero sales in the last 30 days: {', '.join(slow[:8])}. "
                "Consider running bundle discounts or verifying shelf visibility."
            )
        if least:
            low_str = "; ".join(f"{p['product_name']} ({p['total_quantity']} units, {p['total_revenue']:,.2f})" for p in least[:4])
            if lang == "Hindi":
                return f"पिछले 30 दिनों में सबसे कम बिकने वाले उत्पाद: {low_str}।"
            if lang == "Marathi":
                return f"मागील 30 दिवसांत सर्वात कमी विक्री झालेली उत्पादने: {low_str}."
            return f"Slowest-selling products in the last 30 days: {low_str}."
        return "Insufficient product catalog or sales history to identify slow-moving items."

    if any(k in q for k in ("stock", "out of stock", "stockout", "stock-out", "reorder", "inventory", "run out", "स्टॉक", "साठा")):
        if not low_stock and not nearing:
            if lang == "Hindi":
                return "वर्तमान में कोई भी उत्पाद कम स्टॉक या स्टॉक खत्म होने के जोखिम में नहीं है।"
            if lang == "Marathi":
                return "सध्या कोणतेही उत्पादन कमी साठा किंवा साठा संपण्याच्या धोक्यात नाही."
            return "No products are currently flagged as low stock or nearing stock-out."
        parts = []
        if low_stock:
            parts.append(", ".join(f"{p['name']} ({p['current_stock']} left, min {p['reorder_level']})" for p in low_stock[:5]))
        if nearing:
            near_str = ", ".join(
                f"{p['name']} (~{p['days_until_stockout']} days)" if p.get("days_until_stockout") is not None
                else f"{p['name']} ({p['current_stock']} left)"
                for p in nearing[:5]
            )
            parts.append(near_str)
        if lang == "Hindi":
            return f"कम स्टॉक और संभावित स्टॉक-आउट अलर्ट: {' | '.join(parts)}"
        if lang == "Marathi":
            return f"कमी साठा आणि संभाव्य साठा संपण्याचे इशारे: {' | '.join(parts)}"
        return "Low stock / nearing stock-out: " + " | ".join(parts)

    if any(k in q for k in ("category", "categories", "श्रेणी", "वर्ग")):
        if not cats:
            return "No category-level sales data is available for this period."
        best = cats[0]
        others = ", ".join(f"{c['category']} ({c['total']:,.2f})" for c in cats[:4])
        if lang == "Hindi":
            return f"सर्वश्रेष्ठ प्रदर्शन करने वाली श्रेणी {best['category']} है (राजस्व: {best['total']:,.2f})। विवरण: {others}।"
        if lang == "Marathi":
            return f"सर्वोत्तम कामगिरी करणारा वर्ग {best['category']} आहे (महसूल: {best['total']:,.2f}). तपशील: {others}."
        return f"Best-performing category is {best['category']} with {best['total']:,.2f} in revenue. Breakdown: {others}."

    if any(k in q for k in ("action", "recommend", "suggest", "improve", "do next", "consider", "सुझाव", "उपाय")):
        ins = _demo_insights(context, language=lang)
        actions = "; ".join(f"[{a['priority']}] {a['action']}" for a in ins.get("action_plan", [])[:3])
        if lang == "Hindi":
            return f"आपके डेटा के आधार पर अनुशंसित कदम: {actions}"
        if lang == "Marathi":
            return f"तुमच्या डेटावर आधारित शिफारस केलेली पावले: {actions}"
        return f"Recommended actions based on your current data: {actions}"

    top_str = f"{top[0]['product_name']} ({top[0]['total_revenue']:,.2f})" if top else "N/A"
    if lang == "Hindi":
        return (
            f"{business_name} सारांश ({s.get('period_label', 'Last 30 days')}): "
            f"राजस्व {s.get('total_revenue', 0):,.2f} ({s.get('num_transactions', 0)} लेनदेन, "
            f"{s.get('total_products_sold', 0)} इकाइयाँ), खर्च {s.get('total_expenses', 0):,.2f}, "
            f"अनुमानित लाभ {s.get('estimated_profit', 0):,.2f}। शीर्ष उत्पाद: {top_str}। कम स्टॉक आइटम: {len(low_stock)}।"
        )
    if lang == "Marathi":
        return (
            f"{business_name} सारांश ({s.get('period_label', 'Last 30 days')}): "
            f"महसूल {s.get('total_revenue', 0):,.2f} ({s.get('num_transactions', 0)} व्यवहार, "
            f"{s.get('total_products_sold', 0)} नग), खर्च {s.get('total_expenses', 0):,.2f}, "
            f"अंदाजे नफा {s.get('estimated_profit', 0):,.2f}. शीर्ष उत्पादन: {top_str}. कमी साठा: {len(low_stock)}."
        )
    return (
        f"Snapshot for {business_name} ({s.get('period_label', 'Last 30 days')}): "
        f"Revenue {s.get('total_revenue', 0):,.2f} ({s.get('num_transactions', 0)} transactions, "
        f"{s.get('total_products_sold', 0)} units sold), Expenses {s.get('total_expenses', 0):,.2f}, "
        f"Est. Profit {s.get('estimated_profit', 0):,.2f}. Top product: {top_str}. "
        f"Low-stock items: {len(low_stock)}."
    )


# ─────────────────── Public Functions ───────────────────

def generate_insights(
    context: dict,
    business_name: str,
    business_type: str,
    language: str = "English",
) -> dict:
    """Explain pre-computed deterministic analytics using the LLM (or structured fallback)."""
    lang = normalize_language(language)
    if is_demo_mode():
        out = _demo_insights(context, language=lang)
        out["language"] = lang
        return out

    summary = context.get("summary", {})
    prompt = f"""
You are a business analytics assistant for a small {business_type} business called "{business_name}".
You have been given VERIFIED metrics calculated directly from the database.
DO NOT invent any numbers. Use ONLY the facts provided below.
{language_prompt_instruction(lang)}

== VERIFIED METRICS ==
Period: {summary.get('period_label')}
Total Revenue: {summary.get('total_revenue')}
Total Expenses: {summary.get('total_expenses')}
Estimated Profit: {summary.get('estimated_profit')} (is_estimate: {summary.get('profit_is_estimate')})
Number of Sales Transactions: {summary.get('num_transactions')}
Total Products Sold: {summary.get('total_products_sold')}
Average Transaction Value: {summary.get('avg_transaction_value')}
Sales Growth vs Previous Period: {summary.get('sales_growth_pct')}%
Expense Growth vs Previous Period: {summary.get('expense_growth_pct')}%
Top Products: {json.dumps(context.get('top_products', []))}
Least Selling Products: {json.dumps(context.get('least_selling_products', []))}
Low Stock Products: {json.dumps(context.get('low_stock_products', []))}
Products Nearing Stock-out: {json.dumps(context.get('nearing_stockout', []))}
Slow Moving Products: {json.dumps(context.get('slow_moving_products', []))}
Sales by Category: {json.dumps(context.get('sales_by_category', []))}
Expense by Category: {json.dumps(context.get('expense_by_category', []))}

== TASK ==
Respond with a valid JSON object using exactly these keys (JSON keys must remain in English, values in {lang}):
{{
  "summary": "2-3 sentence business summary using only the facts above",
  "key_problems": ["problem 1", "problem 2"],
  "recommendations": ["recommendation 1", "recommendation 2"],
  "action_plan": [
    {{"priority": "HIGH|MEDIUM|LOW", "issue": "...", "action": "...", "reason": "..."}}
  ]
}}
Rules:
- Generate 3-5 action plan items grounded strictly in the provided data
- If data is empty/insufficient, state that clearly
- Respond with ONLY the JSON object — no markdown fences
"""
    raw = _call_llm(prompt)
    if raw is None:
        out = _demo_insights(context, language=lang)
        out["language"] = lang
        return out
    try:
        parsed = json.loads(_strip_json_fences(raw))
        if not isinstance(parsed, dict) or "summary" not in parsed:
            out = _demo_insights(context, language=lang)
            out["language"] = lang
            return out
        parsed["language"] = lang
        return parsed
    except json.JSONDecodeError:
        logger.error("LLM returned invalid JSON for insights; falling back to deterministic summary.")
        out = _demo_insights(context, language=lang)
        out["language"] = lang
        return out


def chat_with_data(
    question: str,
    context: dict,
    business_name: str,
    business_type: str,
    language: str = "English",
) -> dict:
    """Answer a business intelligence question using verified database metrics."""
    lang = normalize_language(language)
    if is_demo_mode():
        return {
            "reply": _deterministic_chat_reply(question, context, business_name, language=lang),
            "data_used": context.get("summary"),
            "language": lang,
            "mode": "deterministic",
        }

    prompt = f"""
You are a business intelligence assistant for "{business_name}" ({business_type}).
Answer the user's question using ONLY the verified database metrics below.
If the data does not contain enough information to answer, explicitly say there is insufficient data.
NEVER invent sales figures, product names, or stock quantities.
{language_prompt_instruction(lang)}

== VERIFIED BUSINESS DATA ==
{json.dumps(context, indent=2)}

== USER QUESTION ==
{question}

Provide a clear, concise answer (2-5 sentences) citing exact numbers from the verified data.
"""
    reply = _call_llm(prompt)
    if reply is None:
        return {
            "reply": _deterministic_chat_reply(question, context, business_name, language=lang),
            "data_used": context.get("summary"),
            "language": lang,
            "mode": "deterministic_fallback",
        }
    return {"reply": reply, "data_used": context.get("summary"), "language": lang, "mode": "llm"}


def extract_transaction_from_text(raw_text: str, language: str = "English") -> dict:
    """Convert NLP/OCR text (including English, Hindi, Marathi voice-to-text) into a structured transaction dict."""
    from services.receipt_parser import parse_receipt_text, parse_money, parse_receipt_date, infer_category

    lang = normalize_language(language)

    def _rule_extract(txt: str) -> dict:
        parsed = parse_receipt_text(txt)
        low = txt.lower()
        tx_type = (
            "purchase"
            if any(w in low for w in ("bought", "purchased", "restock", "purchase", "खरीद", "खरेदी", "विकत", "लिया", "घेतले"))
            else "sale"
        )
        items = parsed.get("items") or []
        first_item = items[0] if items else {}
        qty = first_item.get("quantity")
        unit_p = first_item.get("unit_price")
        amount = parsed.get("total_amount") or first_item.get("total_price")

        if not amount:
            m_amt = re.search(r"(?:₹|rs\.?|inr|\$|for)\s*(\d[\d,]*(?:\.\d{1,2})?)", txt, re.IGNORECASE)
            if m_amt:
                amount = parse_money(m_amt.group(1))
        if not qty:
            m_qty = re.search(r"\b(\d+(?:\.\d+)?)\s*(?:kg|g|pcs|pieces|units|litres|l|packets|bags|bottles)\b", txt, re.IGNORECASE)
            if m_qty:
                qty = float(m_qty.group(1))
        if amount and qty and not unit_p and qty > 0:
            unit_p = round(amount / qty, 2)

        prod = first_item.get("product_name")
        if not prod:
            m_prod = re.search(r"(?:sold|bought|purchased)\s+(?:\d+(?:\.\d+)?\s*(?:kg|g|pcs|bags|packets|bottles|units)?\s*(?:of\s+)?)?([A-Za-z][A-Za-z0-9\s]{1,40}?)(?:\s+(?:for|at|@|rs|₹|inr|\$|\d)|\s*$)", txt, re.IGNORECASE)
            if m_prod:
                prod = m_prod.group(1).strip()

        conf = "high" if (prod and amount) else ("medium" if amount else "low")
        return {
            "transaction_type": tx_type,
            "product": prod,
            "category": first_item.get("category") or infer_category(prod or ""),
            "quantity": qty,
            "unit_price": unit_p,
            "amount": amount,
            "date": parsed.get("transaction_date") or parse_receipt_date(txt),
            "description": txt[:200],
            "confidence": conf,
        }

    if is_demo_mode():
        return _rule_extract(raw_text)

    prompt = f"""
Extract structured business transaction data from the text below (which may be typed or voice-transcribed in English, Hindi, or Marathi; selected language: {lang}).
Return ONLY a valid JSON object with these fields (use null for any field not found):
{{
  "transaction_type": "sale" or "purchase" or null,
  "product": "product name" or null,
  "category": "category" or null,
  "quantity": number or null,
  "unit_price": number or null,
  "amount": total amount as number or null,
  "date": "YYYY-MM-DD" or null,
  "description": "brief description",
  "confidence": "high" or "medium" or "low"
}}

Text: {raw_text}

Respond with ONLY the JSON object — no markdown fences.
"""
    raw = _call_llm(prompt)
    if raw is None:
        return _rule_extract(raw_text)
    try:
        return json.loads(_strip_json_fences(raw))
    except json.JSONDecodeError:
        return _rule_extract(raw_text)


def explain_whatif(scenario: dict, language: str = "English") -> str:
    lang = normalize_language(language)
    if is_demo_mode():
        if lang == "Hindi":
            return (
                f"अनुमान: {scenario.get('scenario_description', '')} "
                f"अनुमानित परिवर्तन: {scenario.get('estimated_change_pct', 0):.1f}% "
                f"({scenario.get('estimated_current', 0):,.2f} -> {scenario.get('estimated_new', 0):,.2f})।"
            )
        if lang == "Marathi":
            return (
                f"अंदाज: {scenario.get('scenario_description', '')} "
                f"अंदाजे बदल: {scenario.get('estimated_change_pct', 0):.1f}% "
                f"({scenario.get('estimated_current', 0):,.2f} -> {scenario.get('estimated_new', 0):,.2f})."
            )
        return (
            f"Estimate: {scenario.get('scenario_description', '')} "
            f"Projected impact: {scenario.get('estimated_change_pct', 0):.1f}% "
            f"({scenario.get('estimated_current', 0):,.2f} -> {scenario.get('estimated_new', 0):,.2f})."
        )

    prompt = f"""
Explain the following business what-if scenario in 2-3 plain sentences.
Be realistic. Clearly label the result as an estimate assuming demand elasticity does not shift abruptly.
Do NOT invent data beyond what is provided.
{language_prompt_instruction(lang)}

Scenario details: {json.dumps(scenario)}

Respond with plain text only — no bullet points, no headers.
"""
    result = _call_llm(prompt)
    if result is None:
        return (
            f"Estimate: {scenario.get('scenario_description', '')} "
            f"Projected impact: {scenario.get('estimated_change_pct', 0):.1f}%."
        )
    return result


def suggest_column_mappings(columns: list, standard_fields: list) -> dict:
    field_hints = {
        "date": ["date", "day", "time", "when", "transaction date", "trans date"],
        "product": ["product", "item", "name", "goods", "product name", "item name"],
        "category": ["category", "type", "group", "dept", "department"],
        "quantity": ["quantity", "qty", "units", "amount sold", "units sold", "no of units"],
        "unit_price": ["price", "rate", "unit price", "selling price", "cost", "price per unit"],
        "total_amount": ["total", "revenue", "amount", "value", "total amount", "sales", "total revenue"],
        "transaction_type": ["type", "transaction type", "trans type", "sale type"],
        "expense_category": ["expense", "expense category", "expense type", "cost category"],
        "description": ["description", "notes", "remarks", "comment"],
    }
    mapping = {}
    for col in columns:
        col_lower = col.lower().strip()
        for field, hints in field_hints.items():
            if any(h in col_lower for h in hints):
                mapping[col] = field
                break

    if not is_demo_mode():
        unmapped = [c for c in columns if c not in mapping]
        if unmapped:
            prompt = f"""
Given these unmapped CSV column names: {unmapped}
Map each to the most appropriate standard field from: {standard_fields}
If a column doesn't match any field, map it to null.
Respond ONLY with a JSON object: {{"column_name": "field_name_or_null"}}
No markdown fences.
"""
            raw = _call_llm(prompt)
            if raw:
                try:
                    llm_mapping = json.loads(_strip_json_fences(raw))
                    mapping.update({k: v for k, v in llm_mapping.items() if v})
                except Exception:
                    pass

    return mapping
