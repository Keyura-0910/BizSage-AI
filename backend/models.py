"""
SQLAlchemy ORM models for Users, Businesses, Merchants, Products, Receipts,
ReceiptItems, Transactions, Expenses, and InventoryMovements.
"""
from sqlalchemy import (
    Column, Integer, String, Float, Numeric, Date, DateTime,
    ForeignKey, Text, Boolean
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    businesses = relationship("Business", back_populates="owner", cascade="all, delete-orphan")


class Business(Base):
    __tablename__ = "businesses"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    business_name = Column(String(200), nullable=False)
    business_type = Column(String(50), nullable=False)  # grocery, clothing, restaurant, retail, other
    currency = Column(String(10), default="INR")
    location = Column(String(200), nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    owner = relationship("User", back_populates="businesses")
    merchants = relationship("Merchant", back_populates="business", cascade="all, delete-orphan")
    products = relationship("Product", back_populates="business", cascade="all, delete-orphan")
    receipts = relationship("Receipt", back_populates="business", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="business", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="business", cascade="all, delete-orphan")
    social_generations = relationship("SocialGeneration", back_populates="business", cascade="all, delete-orphan")
    inventory_movements = relationship(
        "InventoryMovement", back_populates="business", cascade="all, delete-orphan"
    )


class Merchant(Base):
    __tablename__ = "merchants"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    normalized_name = Column(String(200), nullable=False, index=True)
    gstin = Column(String(32), nullable=True)
    phone = Column(String(30), nullable=True)
    address = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    business = relationship("Business", back_populates="merchants")
    receipts = relationship("Receipt", back_populates="merchant")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(200), nullable=False)
    category = Column(String(100), nullable=True)
    unit = Column(String(50), nullable=True)          # kg, piece, litre, etc.
    selling_price = Column(Float, nullable=True)
    cost_price = Column(Float, nullable=True)
    current_stock = Column(Float, default=0.0)
    reorder_level = Column(Float, default=0.0)
    # Distinguishes physical audit counts from receipt-inferred stock changes
    verified_stock = Column(Float, nullable=True)
    last_verified_at = Column(DateTime, nullable=True)
    inferred_stock_delta = Column(Float, default=0.0)
    # Optional extended fields
    size = Column(String(50), nullable=True)           # clothing
    color = Column(String(50), nullable=True)          # clothing
    created_at = Column(DateTime, server_default=func.now())

    business = relationship("Business", back_populates="products")
    transactions = relationship("Transaction", back_populates="product")
    receipt_items = relationship("ReceiptItem", back_populates="product")
    inventory_movements = relationship(
        "InventoryMovement", back_populates="product", cascade="all, delete-orphan"
    )


class Receipt(Base):
    __tablename__ = "receipts"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    merchant_id = Column(Integer, ForeignKey("merchants.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    merchant_name = Column(String(200), nullable=True)
    receipt_number = Column(String(100), nullable=True, index=True)
    transaction_date = Column(Date, nullable=True, index=True)
    transaction_time = Column(String(20), nullable=True)
    transaction_type = Column(String(20), default="sale")  # sale | purchase
    currency = Column(String(10), default="INR")

    subtotal = Column(Numeric(12, 2), default=0)
    tax = Column(Numeric(12, 2), default=0)
    discount = Column(Numeric(12, 2), default=0)
    total_amount = Column(Numeric(12, 2), nullable=False)
    payment_method = Column(String(50), nullable=True)

    raw_ocr_text = Column(Text, nullable=True)
    overall_confidence = Column(Float, default=0.0)
    ocr_engine = Column(String(50), nullable=True)
    image_path = Column(String(500), nullable=True)
    file_hash = Column(String(64), nullable=True, index=True)
    dedup_signature = Column(String(128), nullable=True, index=True)

    status = Column(String(30), default="confirmed")   # confirmed | cancelled
    needs_review = Column(Boolean, default=False)
    confirmed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())

    business = relationship("Business", back_populates="receipts")
    merchant = relationship("Merchant", back_populates="receipts")
    items = relationship("ReceiptItem", back_populates="receipt", cascade="all, delete-orphan")
    transactions = relationship("Transaction", back_populates="receipt", cascade="all, delete-orphan")


class ReceiptItem(Base):
    __tablename__ = "receipt_items"

    id = Column(Integer, primary_key=True, index=True)
    receipt_id = Column(Integer, ForeignKey("receipts.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)

    product_name = Column(String(200), nullable=False)
    category = Column(String(100), nullable=True)
    quantity = Column(Float, default=1.0, nullable=False)
    unit_price = Column(Numeric(12, 2), default=0, nullable=False)
    total_price = Column(Numeric(12, 2), default=0, nullable=False)
    confidence = Column(Float, default=0.0)
    uncertain = Column(Boolean, default=False)

    receipt = relationship("Receipt", back_populates="items")
    product = relationship("Product", back_populates="receipt_items")


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)
    receipt_id = Column(Integer, ForeignKey("receipts.id", ondelete="CASCADE"), nullable=True, index=True)
    receipt_item_id = Column(Integer, ForeignKey("receipt_items.id", ondelete="SET NULL"), nullable=True)

    date = Column(Date, nullable=False, index=True)
    type = Column(String(20), nullable=False)          # sale | purchase
    quantity = Column(Float, nullable=True)
    unit_price = Column(Float, nullable=True)
    total_amount = Column(Float, nullable=False)
    description = Column(Text, nullable=True)
    product_name = Column(String(200), nullable=True)  # denormalised for imports
    category = Column(String(100), nullable=True)
    source = Column(String(50), default="manual")      # manual | csv | ocr | nlp | demo
    created_at = Column(DateTime, server_default=func.now())

    business = relationship("Business", back_populates="transactions")
    product = relationship("Product", back_populates="transactions")
    receipt = relationship("Receipt", back_populates="transactions")


class Expense(Base):
    __tablename__ = "expenses"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    date = Column(Date, nullable=False, index=True)
    category = Column(String(100), nullable=False)     # rent, utilities, salaries, marketing, etc.
    description = Column(Text, nullable=True)
    amount = Column(Float, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    business = relationship("Business", back_populates="expenses")


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)

    movement_type = Column(String(30), nullable=False)  # stock_in | stock_out | sale_receipt | sale_manual | purchase | physical_audit | reversal
    quantity_change = Column(Float, nullable=False)
    previous_stock = Column(Float, nullable=False)
    new_stock = Column(Float, nullable=False)
    stock_source = Column(String(30), default="manual_entry")  # receipt_inferred | manual_verified | manual_entry
    reference_type = Column(String(30), nullable=True)         # receipt | transaction | product
    reference_id = Column(Integer, nullable=True)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    business = relationship("Business", back_populates="inventory_movements")
    product = relationship("Product", back_populates="inventory_movements")


class SocialGeneration(Base):
    __tablename__ = "social_generations"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True)

    generation_type = Column(String(20), nullable=False, index=True)  # caption | poster | reel
    platform = Column(String(40), nullable=False, index=True)
    language = Column(String(30), default="English", nullable=False)
    tone = Column(String(40), nullable=True)
    title = Column(String(255), nullable=False)
    summary = Column(Text, nullable=True)
    payload_json = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now(), index=True)

    business = relationship("Business", back_populates="social_generations")


class DeletionLog(Base):
    __tablename__ = "deletion_logs"

    id = Column(Integer, primary_key=True, index=True)
    business_id = Column(Integer, ForeignKey("businesses.id", ondelete="CASCADE"), nullable=False, index=True)
    source_type = Column(String(40), nullable=False, index=True)  # printed_receipt | handwritten_receipt | transaction
    source_label = Column(String(80), nullable=False)
    reference_id = Column(Integer, nullable=True)
    title = Column(String(255), nullable=False)
    amount = Column(Float, default=0.0)
    removed_transactions_count = Column(Integer, default=0)
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, server_default=func.now(), index=True)
