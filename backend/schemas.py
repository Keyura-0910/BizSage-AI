from pydantic import BaseModel, EmailStr, field_validator, Field
from typing import Optional, List, Any
from datetime import date, datetime


# ─────────────────── User ───────────────────

class UserCreate(BaseModel):
    name: str
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Password must be at least 6 characters")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─────────────────── Business ───────────────────

class BusinessCreate(BaseModel):
    business_name: str
    business_type: str
    currency: str = "INR"
    location: Optional[str] = None


class BusinessOut(BaseModel):
    id: int
    user_id: int
    business_name: str
    business_type: str
    currency: str
    location: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─────────────────── Product & Inventory ───────────────────

class ProductCreate(BaseModel):
    name: str
    category: Optional[str] = None
    unit: Optional[str] = None
    selling_price: Optional[float] = None
    cost_price: Optional[float] = None
    current_stock: float = 0.0
    reorder_level: float = 0.0
    verified_stock: Optional[float] = None
    size: Optional[str] = None
    color: Optional[str] = None


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    selling_price: Optional[float] = None
    cost_price: Optional[float] = None
    current_stock: Optional[float] = None
    reorder_level: Optional[float] = None
    verified_stock: Optional[float] = None
    size: Optional[str] = None
    color: Optional[str] = None


class ProductOut(BaseModel):
    id: int
    business_id: int
    name: str
    category: Optional[str] = None
    unit: Optional[str] = None
    selling_price: Optional[float] = None
    cost_price: Optional[float] = None
    current_stock: float
    reorder_level: float
    verified_stock: Optional[float] = None
    last_verified_at: Optional[datetime] = None
    inferred_stock_delta: float = 0.0
    size: Optional[str] = None
    color: Optional[str] = None

    class Config:
        from_attributes = True


class StockAdjustmentRequest(BaseModel):
    movement_type: str  # stock_in | stock_out | physical_audit | adjustment
    quantity: float
    notes: Optional[str] = None

    @field_validator("movement_type")
    @classmethod
    def validate_movement_type(cls, v: str) -> str:
        allowed = ("stock_in", "stock_out", "physical_audit", "adjustment")
        if v not in allowed:
            raise ValueError(f"movement_type must be one of {allowed}")
        return v


class InventoryMovementOut(BaseModel):
    id: int
    business_id: int
    product_id: int
    product_name: Optional[str] = None
    movement_type: str
    quantity_change: float
    previous_stock: float
    new_stock: float
    stock_source: str
    reference_type: Optional[str] = None
    reference_id: Optional[int] = None
    notes: Optional[str] = None
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─────────────────── Transaction ───────────────────

class TransactionCreate(BaseModel):
    date: date
    type: str                       # sale | purchase
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    total_amount: float
    description: Optional[str] = None
    product_name: Optional[str] = None
    category: Optional[str] = None
    product_id: Optional[int] = None
    source: str = "manual"

    @field_validator("type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in ("sale", "purchase"):
            raise ValueError("type must be 'sale' or 'purchase'")
        return v


class TransactionOut(BaseModel):
    id: int
    business_id: int
    product_id: Optional[int] = None
    receipt_id: Optional[int] = None
    date: date
    type: str
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    total_amount: float
    description: Optional[str] = None
    product_name: Optional[str] = None
    category: Optional[str] = None
    source: str
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─────────────────── Expense ───────────────────

class ExpenseCreate(BaseModel):
    date: date
    category: str
    description: Optional[str] = None
    amount: float


class ExpenseOut(BaseModel):
    id: int
    business_id: int
    date: date
    category: str
    description: Optional[str] = None
    amount: float
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ─────────────────── Receipts & OCR ───────────────────

class ReceiptItemExtracted(BaseModel):
    product_name: str
    quantity: float = 1.0
    unit_price: float = 0.0
    total_price: float = 0.0
    category: Optional[str] = None
    confidence: float = 0.0
    uncertain: bool = False
    product_id: Optional[int] = None


class ReceiptExtractedData(BaseModel):
    merchant_name: Optional[str] = None
    receipt_number: Optional[str] = None
    transaction_date: Optional[str] = None
    transaction_time: Optional[str] = None
    transaction_type: str = "sale"  # sale | purchase
    currency: str = "INR"
    subtotal: Optional[float] = 0.0
    tax: Optional[float] = 0.0
    discount: Optional[float] = 0.0
    total_amount: Optional[float] = 0.0
    payment_method: Optional[str] = None
    items: List[ReceiptItemExtracted] = Field(default_factory=list)
    raw_ocr_text: str = ""
    overall_confidence: float = 0.0
    uncertain_fields: List[str] = Field(default_factory=list)
    needs_review: bool = True
    ocr_engine: Optional[str] = None
    preprocessing_applied: List[str] = Field(default_factory=list)
    document_type: str = "printed"
    is_handwritten: bool = False


class DuplicateReceiptInfo(BaseModel):
    is_duplicate: bool = False
    reason: Optional[str] = None
    existing_receipt_id: Optional[int] = None
    existing_date: Optional[str] = None
    existing_total: Optional[float] = None
    existing_merchant: Optional[str] = None


class ReceiptProcessResponse(BaseModel):
    success: bool
    upload_id: Optional[str] = None
    filename: Optional[str] = None
    file_hash: Optional[str] = None
    structured_data: Optional[ReceiptExtractedData] = None
    duplicate_warning: Optional[DuplicateReceiptInfo] = None
    error: Optional[str] = None
    error_code: Optional[str] = None


class ReceiptItemInput(BaseModel):
    product_name: str
    quantity: float = 1.0
    unit_price: float = 0.0
    total_price: Optional[float] = None
    category: Optional[str] = None
    confidence: float = 100.0
    uncertain: bool = False
    product_id: Optional[int] = None

    @field_validator("quantity")
    @classmethod
    def validate_qty(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Item quantity must be greater than 0")
        return v

    @field_validator("unit_price")
    @classmethod
    def validate_unit_price(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Item unit_price cannot be negative")
        return v


class ReceiptConfirmRequest(BaseModel):
    business_id: Optional[int] = None
    upload_id: Optional[str] = None
    file_hash: Optional[str] = None
    merchant_name: Optional[str] = None
    receipt_number: Optional[str] = None
    transaction_date: Optional[str] = None
    transaction_time: Optional[str] = None
    transaction_type: str = "sale"
    currency: str = "INR"
    subtotal: float = 0.0
    tax: float = 0.0
    discount: float = 0.0
    total_amount: float
    payment_method: Optional[str] = None
    raw_ocr_text: Optional[str] = ""
    overall_confidence: float = 0.0
    ocr_engine: Optional[str] = None
    items: List[ReceiptItemInput] = Field(default_factory=list)
    allow_duplicate: bool = False
    auto_create_products: bool = True
    update_inventory: bool = True

    @field_validator("transaction_type")
    @classmethod
    def validate_tx_type(cls, v: str) -> str:
        if v not in ("sale", "purchase"):
            raise ValueError("transaction_type must be 'sale' or 'purchase'")
        return v

    @field_validator("total_amount")
    @classmethod
    def validate_total(cls, v: float) -> float:
        if v < 0:
            raise ValueError("total_amount cannot be negative")
        return v


class ReceiptItemOut(BaseModel):
    id: int
    receipt_id: int
    product_id: Optional[int] = None
    product_name: str
    category: Optional[str] = None
    quantity: float
    unit_price: float
    total_price: float
    confidence: float
    uncertain: bool

    class Config:
        from_attributes = True


class ReceiptOut(BaseModel):
    id: int
    business_id: int
    merchant_id: Optional[int] = None
    merchant_name: Optional[str] = None
    receipt_number: Optional[str] = None
    transaction_date: Optional[date] = None
    transaction_time: Optional[str] = None
    transaction_type: str
    currency: str
    subtotal: float
    tax: float
    discount: float
    total_amount: float
    payment_method: Optional[str] = None
    raw_ocr_text: Optional[str] = None
    overall_confidence: float
    ocr_engine: Optional[str] = None
    image_path: Optional[str] = None
    file_hash: Optional[str] = None
    status: str
    needs_review: bool
    confirmed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    items: List[ReceiptItemOut] = Field(default_factory=list)

    class Config:
        from_attributes = True


# ─────────────────── Analytics ───────────────────

class AnalyticsSummary(BaseModel):
    total_revenue: float
    total_expenses: float
    estimated_profit: float
    profit_is_estimate: bool
    num_transactions: int
    total_products_sold: float = 0.0
    avg_transaction_value: float
    sales_growth_pct: Optional[float] = None
    expense_growth_pct: Optional[float] = None
    period_label: str


class TopProduct(BaseModel):
    product_name: str
    total_quantity: float
    total_revenue: float


class LowStockProduct(BaseModel):
    id: int
    name: str
    current_stock: float
    reorder_level: float


# ─────────────────── Forecast ───────────────────

class ForecastResult(BaseModel):
    has_forecast: bool
    message: str
    historical: List[dict] = Field(default_factory=list)
    forecast: List[dict] = Field(default_factory=list)
    mae: Optional[float] = None
    rmse: Optional[float] = None


# ─────────────────── AI ───────────────────

class AIInsightRequest(BaseModel):
    business_id: int
    period_days: int = 30
    language: str = "English"


class AIInsightResponse(BaseModel):
    summary: str
    key_problems: List[str]
    recommendations: List[str]
    action_plan: List[dict]
    language: str = "English"


class ChatMessage(BaseModel):
    business_id: Optional[int] = None
    message: str
    language: str = "English"


class ChatResponse(BaseModel):
    reply: str
    data_used: Optional[dict] = None
    language: str = "English"


# ─────────────────── What-If ───────────────────

class WhatIfRequest(BaseModel):
    business_id: int
    scenario_type: str          # price_change | expense_change
    product_id: Optional[int] = None
    current_value: float
    new_value: float
    period_days: int = 30
    language: str = "English"


class WhatIfResponse(BaseModel):
    scenario_description: str
    estimated_current: float
    estimated_new: float
    estimated_change: float
    estimated_change_pct: float
    ai_explanation: str


# ─────────────────── OCR / NLP Legacy Compatibility ───────────────────

class ExtractedTransaction(BaseModel):
    transaction_type: Optional[str] = None
    product: Optional[str] = None
    category: Optional[str] = None
    quantity: Optional[float] = None
    unit_price: Optional[float] = None
    amount: Optional[float] = None
    date: Optional[str] = None
    description: Optional[str] = None
    confidence: str = "low"


class NLPExtractRequest(BaseModel):
    text: str
    business_id: int


# ─────────────────── CSV Import ───────────────────

class ColumnMapping(BaseModel):
    source_column: str
    target_field: str


class ImportRequest(BaseModel):
    business_id: int
    mappings: List[ColumnMapping]
    session_id: str


# ─────────────────── Campaigns ───────────────────

class CampaignGenerateRequest(BaseModel):
    business_id: Optional[int] = None
    product_ids: List[int] = Field(default_factory=list)
    objective: Optional[str] = None
    target_audience: Optional[str] = None
    discount_pct: Optional[float] = None
    budget: Optional[float] = 0.0
    channel_allocations: Optional[dict] = None
    duration_days: int = 14
    channels: List[str] = Field(default_factory=lambda: ["Instagram", "WhatsApp", "Facebook"])
    language: str = "English"


# ─────────────────── Social Media Content ───────────────────

class SocialGenerateRequest(BaseModel):
    business_id: Optional[int] = None
    product_id: Optional[int] = None
    platform: str = "Instagram"         # Instagram | Facebook | WhatsApp | LinkedIn
    target_audience: Optional[str] = None
    marketing_objective: Optional[str] = None
    tone: str = "Friendly"              # Friendly | Professional | Urgent | Festive | Informative
    content_type: str = "Promotional Post"
    language: str = "English"
    promotional_offer: Optional[str] = None


    campaign_context: Optional[dict] = None


class PosterGenerateRequest(BaseModel):
    business_id: Optional[int] = None
    product_id: Optional[int] = None
    platform: str = "Instagram"
    layout: Optional[str] = None        # instagram_post | instagram_story | facebook_post | whatsapp_promo | linkedin_post
    style: str = "modern_gradient"      # modern_gradient | minimalist_studio | luxury_editorial | vibrant_pop | festive_flyer
    headline: Optional[str] = None
    promotional_offer: Optional[str] = None
    target_audience: Optional[str] = None
    marketing_objective: Optional[str] = None
    call_to_action: Optional[str] = None
    contact_info: Optional[str] = None
    language: str = "English"
    campaign_context: Optional[dict] = None


class ReelGenerateRequest(BaseModel):
    business_id: Optional[int] = None
    product_id: Optional[int] = None
    platform: str = "Instagram"         # Instagram | Facebook | LinkedIn | YouTube | WhatsApp | X
    style: str = "modern_gradient"      # modern_gradient | minimalist_studio | luxury_editorial | vibrant_pop | festive_flyer
    tone: str = "Friendly"              # Friendly | Professional | Urgent | Festive | Informative
    duration_seconds: int = 20          # 15 | 20 | 30 | 45
    include_voiceover: bool = True
    voice_style: str = "Warm & Friendly"  # Warm & Friendly | Energetic Promo | Professional Brand
    headline: Optional[str] = None
    promotional_offer: Optional[str] = None
    target_audience: Optional[str] = None
    marketing_objective: Optional[str] = None
    call_to_action: Optional[str] = None
    contact_info: Optional[str] = None
    language: str = "English"
    campaign_context: Optional[dict] = None


# ─────────────────── Purchase Management ───────────────────

class PurchaseCreateRequest(BaseModel):
    business_id: Optional[int] = None
    product_id: Optional[int] = None
    product_name: str
    category: Optional[str] = None
    supplier_name: Optional[str] = None
    invoice_number: Optional[str] = None
    date: date
    quantity: float
    unit_cost: float
    total_amount: Optional[float] = None
    notes: Optional[str] = None
    confirmed: bool = True
    allow_duplicate: bool = False

    @field_validator("quantity")
    @classmethod
    def validate_purchase_qty(cls, v: float) -> float:
        if v <= 0:
            raise ValueError("Purchase quantity must be greater than 0")
        return v

    @field_validator("unit_cost")
    @classmethod
    def validate_purchase_cost(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Unit cost cannot be negative")
        return v
