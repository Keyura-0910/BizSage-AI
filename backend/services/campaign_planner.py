"""
AI Marketing Campaign Generator Service
Analyzes actual sales, product performance, and inventory to produce
advisory marketing campaigns with deterministic validation and multilingual support.
Never modifies product prices or stock levels automatically.
"""
import json
import logging
from typing import Optional, List, Dict, Any
from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import Business, Product
from services import analytics as svc_analytics
from services.ai_service import (
    _call_llm,
    _strip_json_fences,
    is_demo_mode,
    normalize_language,
    language_prompt_instruction,
)

logger = logging.getLogger(__name__)


def _validate_and_gather_context(
    db: Session,
    business: Business,
    product_ids: List[int],
    discount_pct: Optional[float],
    budget: Optional[float],
    channel_allocations: Optional[Dict[str, float]],
    duration_days: int,
    channels: List[str],
) -> Dict[str, Any]:
    """Deterministic validation of products, inventory, discounts, and budget."""
    if duration_days < 1 or duration_days > 180:
        raise HTTPException(status_code=400, detail="duration_days must be between 1 and 180.")

    if discount_pct is not None and (discount_pct < 0 or discount_pct > 90):
        raise HTTPException(status_code=400, detail="discount_pct must be between 0 and 90%.")

    budget_val = float(budget or 0.0)
    if budget_val < 0:
        raise HTTPException(status_code=400, detail="Campaign budget cannot be negative.")

    if channel_allocations:
        for ch, amt in channel_allocations.items():
            if float(amt) < 0:
                raise HTTPException(status_code=400, detail=f"Allocation for '{ch}' cannot be negative.")
        alloc_total = sum(float(v) for v in channel_allocations.values())
        if budget_val > 0 and alloc_total > budget_val + 1e-6:
            raise HTTPException(
                status_code=400,
                detail=f"Channel allocations ({alloc_total:.2f}) exceed permitted campaign budget ({budget_val:.2f}).",
            )

    all_products = db.query(Product).filter(Product.business_id == business.id).all()
    prod_by_id = {p.id: p for p in all_products}

    selected_products: List[Product] = []
    if product_ids:
        missing_ids = [pid for pid in product_ids if pid not in prod_by_id]
        if missing_ids:
            raise HTTPException(
                status_code=404,
                detail=f"Selected product ID(s) not found in this business: {missing_ids}",
            )
        selected_products = [prod_by_id[pid] for pid in product_ids]
    else:
        # Auto-select eligible in-stock products (preferring healthy stock or slow movers)
        stocked = [p for p in all_products if float(p.current_stock or 0) > 0]
        selected_products = stocked[:3] if stocked else all_products[:3]

    summary = svc_analytics.get_summary(db, business.id, 30)
    top_products = svc_analytics.get_top_products(db, business.id, 30, limit=10)
    least_selling = svc_analytics.get_least_selling_products(db, business.id, 30, limit=10)
    low_stock = svc_analytics.get_low_stock(db, business.id)

    sales_lookup = {p["product_name"].lower(): p for p in top_products}
    for p in least_selling:
        sales_lookup.setdefault(p["product_name"].lower(), p)

    warnings: List[str] = []
    missing_info: List[str] = []
    insufficient_stock: List[Dict[str, Any]] = []
    product_snapshots: List[Dict[str, Any]] = []

    if not all_products:
        missing_info.append("No products exist in the catalog yet.")
    if summary.get("num_transactions", 0) == 0:
        missing_info.append("No sales history in the last 30 days; impact figures are baseline estimates only.")
    if budget_val == 0:
        warnings.append("Campaign budget is 0; strategy focuses on organic/zero-cost channels.")
    if discount_pct is not None and discount_pct > 50:
        warnings.append(f"High discount ({discount_pct}%) may compress profit margins.")

    for p in selected_products:
        stock = float(p.current_stock or 0)
        reorder = float(p.reorder_level or 0)
        perf = sales_lookup.get(p.name.lower(), {})
        stock_status = "healthy"
        if stock <= 0:
            stock_status = "out_of_stock"
            insufficient_stock.append({"id": p.id, "name": p.name, "current_stock": stock, "reorder_level": reorder})
            warnings.append(f"'{p.name}' has 0 stock — restock before promoting.")
        elif reorder > 0 and stock <= reorder:
            stock_status = "low_stock"
            insufficient_stock.append({"id": p.id, "name": p.name, "current_stock": stock, "reorder_level": reorder})
            warnings.append(f"'{p.name}' is below reorder level ({stock} left vs min {reorder}).")
        if p.selling_price is None:
            missing_info.append(f"Selling price missing for '{p.name}'.")

        product_snapshots.append({
            "id": p.id,
            "name": p.name,
            "category": p.category or "General",
            "selling_price": p.selling_price,
            "current_stock": round(stock, 2),
            "reorder_level": round(reorder, 2),
            "unit": p.unit or "unit",
            "units_sold_30d": perf.get("total_quantity", 0.0),
            "revenue_30d": perf.get("total_revenue", 0.0),
            "stock_status": stock_status,
        })

    # Compute deterministic channel allocation if not explicitly provided
    chosen_channels = [c.strip() for c in (channels or ["Instagram", "WhatsApp"]) if c.strip()]
    if channel_allocations:
        alloc = {k: round(float(v), 2) for k, v in channel_allocations.items()}
    elif budget_val > 0 and chosen_channels:
        per_ch = round(budget_val / len(chosen_channels), 2)
        alloc = {ch: per_ch for ch in chosen_channels}
    else:
        alloc = {ch: 0.0 for ch in chosen_channels}

    return {
        "summary": summary,
        "top_products": top_products[:5],
        "least_selling": least_selling[:5],
        "low_stock": low_stock,
        "selected_products": product_snapshots,
        "budget": round(budget_val, 2),
        "channel_allocations": alloc,
        "channels": chosen_channels,
        "duration_days": duration_days,
        "discount_pct": discount_pct,
        "warnings": warnings,
        "missing_info": missing_info,
        "insufficient_stock": insufficient_stock,
        "validation_status": "warning" if (warnings or missing_info) else "valid",
    }


def _deterministic_campaign(
    business: Business,
    ctx: Dict[str, Any],
    objective: Optional[str],
    target_audience: Optional[str],
    language: str,
) -> Dict[str, Any]:
    lang = normalize_language(language)
    prods = ctx["selected_products"]
    prod_names = ", ".join(p["name"] for p in prods) if prods else business.business_name
    discount = ctx["discount_pct"] if ctx["discount_pct"] is not None else 10.0
    duration = ctx["duration_days"]
    budget = ctx["budget"]
    currency = business.currency or "INR"
    base_rev = float(ctx["summary"].get("total_revenue") or 0.0)
    est_lift_pct = min(25.0, round(5.0 + discount * 0.4 + (3.0 if budget > 0 else 0.0), 1))
    est_rev_gain = round(base_rev * (est_lift_pct / 100.0) * (duration / 30.0), 2) if base_rev > 0 else None

    audience = target_audience or (
        f"Local {business.business_type} shoppers & repeat customers"
        if lang == "English"
        else (f"स्थानीय {business.business_type} ग्राहक और नियमित खरीदार" if lang == "Hindi" else f"स्थानिक {business.business_type} ग्राहक आणि नियमित खरेदीदार")
    )

    if lang == "Hindi":
        title = f"{business.business_name}: {prod_names} विशेष प्रचार अभियान"
        obj_text = objective or f"{prod_names} की बिक्री बढ़ाना और स्टॉक मूवमेंट तेज करना"
        strategy = f"{prod_names} पर {discount:.0f}% सीमित-अवधि छूट और बंडल ऑफर के साथ {', '.join(ctx['channels'])} के माध्यम से प्रचार।"
        offer = f"{discount:.0f}% की विशेष छूट (न्यूनतम खरीद या बंडल पर)"
        impact = (
            f"अनुमानित बिक्री वृद्धि: +{est_lift_pct}% (अनुमानित अतिरिक्त राजस्व ~{currency} {est_rev_gain:,.2f}, केवल अनुमान)।"
            if est_rev_gain is not None
            else f"अनुमानित जुड़ाव और रूपांतरण वृद्धि: ~{est_lift_pct}% (ऐतिहासिक बिक्री डेटा कम होने के कारण सटीक राजस्व अनुमान उपलब्ध नहीं)।"
        )
        risks = [
            "अधिक छूट से लाभ मार्जिन कम हो सकता है।",
            *(ctx["warnings"] or ["अभियान के दौरान स्टॉक स्तर की दैनिक निगरानी आवश्यक है।"]),
        ]
        steps = [
            f"दिन 1: {prod_names} के वर्तमान स्टॉक की पुष्टि करें और कम स्टॉक उत्पादों को रीस्टॉक करें।",
            f"दिन 2-{max(3, duration // 2)}: {', '.join(ctx['channels'])} पर {offer} के साथ पोस्ट और संदेश भेजें।",
            f"दिन {duration}: बिक्री परिणाम और शेष इन्वेंटरी की समीक्षा करें।",
        ]
    elif lang == "Marathi":
        title = f"{business.business_name}: {prod_names} विशेष विक्री मोहीम"
        obj_text = objective or f"{prod_names} ची विक्री वाढवणे आणि साठा हालचाल वेगवान करणे"
        strategy = f"{prod_names} वर {discount:.0f}% मर्यादित कालावधीची सवलत आणि बंडल ऑफरसह {', '.join(ctx['channels'])} वर प्रचार."
        offer = f"{discount:.0f}% विशेष सवलत"
        impact = (
            f"अंदाजे विक्री वाढ: +{est_lift_pct}% (अंदाजे अतिरिक्त महसूल ~{currency} {est_rev_gain:,.2f}, फक्त अंदाज)."
            if est_rev_gain is not None
            else f"अंदाजे प्रतिसाद वाढ: ~{est_lift_pct}% (ऐतिहासिक विक्री डेटा अपुरा असल्याने निव्वळ अंदाज)."
        )
        risks = [
            "जास्त सवलतीमुळे नफ्याचे प्रमाण कमी होऊ शकते.",
            *(ctx["warnings"] or ["मोहिमेदरम्यान साठ्याची दैनंदिन तपासणी करावी."]),
        ]
        steps = [
            f"दिवस 1: {prod_names} चा प्रत्यक्ष साठा तपासा आणि कमी साठा असल्यास भरून काढा.",
            f"दिवस 2-{max(3, duration // 2)}: {', '.join(ctx['channels'])} वर {offer} सह जाहिरात प्रसिद्ध करा.",
            f"दिवस {duration}: विक्री परिणाम आणि शिल्लक साठ्याचे विश्लेषण करा.",
        ]
    else:
        title = f"{business.business_name} — {prod_names} Spotlight Campaign"
        obj_text = objective or f"Boost unit velocity and revenue for {prod_names} over {duration} days"
        strategy = (
            f"Promote {prod_names} across {', '.join(ctx['channels'])} using a time-bound {discount:.0f}% offer "
            f"and product bundles targeting {audience}."
        )
        offer = f"{discount:.0f}% limited-time promotional discount"
        impact = (
            f"Estimated uplift: +{est_lift_pct}% (~{currency} {est_rev_gain:,.2f} projected incremental revenue over {duration} days; advisory estimate)."
            if est_rev_gain is not None
            else f"Estimated engagement uplift: ~{est_lift_pct}% (insufficient 30-day sales history for a revenue baseline estimate)."
        )
        risks = [
            "Margin compression if discounts are applied to already fast-moving high-demand items.",
            *(ctx["warnings"] or ["Monitor stock levels daily during promotion to avoid stock-outs."]),
        ]
        steps = [
            f"Day 1: Verify physical stock for {prod_names} and restock any low-inventory SKUs.",
            f"Days 2–{max(3, duration // 2)}: Launch {offer} posts on {', '.join(ctx['channels'])}.",
            f"Day {duration}: Evaluate receipt-confirmed sales lift and remaining stock.",
        ]

    return {
        "campaign_title": title,
        "campaign_objective": obj_text,
        "selected_products": prods,
        "target_audience": audience,
        "promotional_strategy": strategy,
        "suggested_discount": offer,
        "recommended_channels": ctx["channels"],
        "campaign_duration": f"{duration} days",
        "budget": {
            "total": budget,
            "currency": currency,
            "allocations": ctx["channel_allocations"],
        },
        "estimated_impact": {
            "summary": impact,
            "estimated_lift_pct": est_lift_pct,
            "estimated_revenue_gain": est_rev_gain,
            "is_estimate": True,
        },
        "potential_risks": risks,
        "execution_plan": steps,
    }


def _validate_campaign_output(camp: Dict[str, Any], ctx: Dict[str, Any], business: Business, language: str) -> Dict[str, Any]:
    """Ensure required keys, advisory flags, and validated inventory/budget metadata are present."""
    camp["selected_products"] = ctx["selected_products"]
    camp["budget"] = {
        "total": ctx["budget"],
        "currency": business.currency or "INR",
        "allocations": ctx["channel_allocations"],
    }
    if not isinstance(camp.get("estimated_impact"), dict):
        camp["estimated_impact"] = {"summary": str(camp.get("estimated_impact") or "Advisory estimate only."), "is_estimate": True}
    else:
        camp["estimated_impact"]["is_estimate"] = True

    camp["validation"] = {
        "status": ctx["validation_status"],
        "advisory_only": True,
        "warnings": ctx["warnings"],
        "insufficient_stock_products": ctx["insufficient_stock"],
        "missing_info": ctx["missing_info"],
    }
    camp["actual_metrics_used"] = {
        "revenue_30d": ctx["summary"].get("total_revenue", 0.0),
        "num_transactions_30d": ctx["summary"].get("num_transactions", 0),
        "top_products": ctx["top_products"],
        "low_stock_count": len(ctx["low_stock"]),
    }
    camp["language"] = normalize_language(language)
    return camp


def generate_campaign(
    db: Session,
    business: Business,
    product_ids: List[int] = None,
    objective: Optional[str] = None,
    target_audience: Optional[str] = None,
    discount_pct: Optional[float] = None,
    budget: Optional[float] = 0.0,
    channel_allocations: Optional[Dict[str, float]] = None,
    duration_days: int = 14,
    channels: Optional[List[str]] = None,
    language: str = "English",
) -> Dict[str, Any]:
    lang = normalize_language(language)
    ctx = _validate_and_gather_context(
        db=db,
        business=business,
        product_ids=product_ids or [],
        discount_pct=discount_pct,
        budget=budget,
        channel_allocations=channel_allocations,
        duration_days=duration_days,
        channels=channels or ["Instagram", "WhatsApp", "Facebook"],
    )

    if is_demo_mode():
        camp = _deterministic_campaign(business, ctx, objective, target_audience, lang)
        camp["generation_mode"] = "deterministic"
        return _validate_campaign_output(camp, ctx, business, lang)

    prompt = f"""
You are a senior retail marketing strategist for "{business.business_name}" ({business.business_type}, currency: {business.currency}).
Design an advisory marketing campaign grounded STRICTLY in the verified business & inventory data below.
Do NOT invent sales figures, stock numbers, or product names not present in the data.
Clearly mark estimated impact as an estimate.
{language_prompt_instruction(lang)}

== VERIFIED BUSINESS & INVENTORY DATA ==
30-Day Revenue: {ctx['summary'].get('total_revenue')} ({ctx['summary'].get('num_transactions')} transactions)
Selected Products & Stock: {json.dumps(ctx['selected_products'])}
Top Products: {json.dumps(ctx['top_products'])}
Least-Selling Products: {json.dumps(ctx['least_selling'])}
Insufficient Stock Warnings: {json.dumps(ctx['warnings'])}
Requested Objective: {objective or 'Grow sales and clear slow/stocked inventory'}
Target Audience: {target_audience or 'Auto-recommend based on business type and products'}
Requested Discount %: {discount_pct if discount_pct is not None else 'Recommend prudent offer'}
Permitted Budget: {ctx['budget']} {business.currency}
Channels: {json.dumps(ctx['channels'])}
Duration: {ctx['duration_days']} days

Return ONLY a valid JSON object (keys in English, prose values in {lang}) with these exact keys:
{{
  "campaign_title": "...",
  "campaign_objective": "...",
  "target_audience": "...",
  "promotional_strategy": "...",
  "suggested_discount": "...",
  "recommended_channels": ["..."],
  "campaign_duration": "{ctx['duration_days']} days",
  "estimated_impact": {{"summary": "...", "is_estimate": true}},
  "potential_risks": ["..."],
  "execution_plan": ["Step 1...", "Step 2...", "Step 3..."]
}}
""".strip()

    raw = _call_llm(prompt)
    if raw:
        try:
            parsed = json.loads(_strip_json_fences(raw))
            if isinstance(parsed, dict) and parsed.get("campaign_title"):
                parsed["generation_mode"] = "llm"
                return _validate_campaign_output(parsed, ctx, business, lang)
        except json.JSONDecodeError:
            logger.warning("LLM returned malformed JSON for campaign; falling back to deterministic generator.")

    camp = _deterministic_campaign(business, ctx, objective, target_audience, lang)
    camp["generation_mode"] = "deterministic_fallback"
    return _validate_campaign_output(camp, ctx, business, lang)
