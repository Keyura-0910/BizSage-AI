"""
Database configuration, session management, SQLite pragmas, and safe schema migrations.
"""
import os
import logging
from sqlalchemy import create_engine, event, text, inspect
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.engine import Engine

logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "business_assistant.db")


def normalize_database_url(url: str) -> str:
    """Ensure PostgreSQL URLs use SQLAlchemy's psycopg v3 driver cleanly."""
    clean = (url or "").strip()
    if clean.startswith("postgres://"):
        return "postgresql+psycopg://" + clean[len("postgres://"):]
    if clean.startswith("postgresql://"):
        return "postgresql+psycopg://" + clean[len("postgresql://"):]
    return clean


DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH}")
)
IS_SQLITE = DATABASE_URL.startswith("sqlite")

connect_args = {"check_same_thread": False} if IS_SQLITE else {}
engine_kwargs = {"connect_args": connect_args, "pool_pre_ping": True}
if not IS_SQLITE:
    # Recycle idle pooled connections cleanly for serverless PostgreSQL (e.g., Neon)
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(DATABASE_URL, **engine_kwargs)


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    if IS_SQLITE:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _ensure_column(conn, table_name: str, column_name: str, column_sql: str):
    """Safely add a missing column to an existing SQLite/SQL table."""
    inspector = inspect(conn)
    if not inspector.has_table(table_name):
        return
    existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
    if column_name not in existing_cols:
        logger.info("Migrating table '%s': adding column '%s'", table_name, column_name)
        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}"))


def ensure_schema_migrations():
    """Apply additive non-destructive migrations for existing databases."""
    datetime_type = "DATETIME" if engine.dialect.name == "sqlite" else "TIMESTAMP"
    with engine.begin() as conn:
        # Products inventory audit tracking columns
        _ensure_column(conn, "products", "verified_stock", "FLOAT")
        _ensure_column(conn, "products", "last_verified_at", datetime_type)
        _ensure_column(conn, "products", "inferred_stock_delta", "FLOAT DEFAULT 0.0")
        # Transactions receipt linkage columns
        _ensure_column(conn, "transactions", "receipt_id", "INTEGER")
        _ensure_column(conn, "transactions", "receipt_item_id", "INTEGER")


def create_tables():
    from models import (  # noqa: F401
        User,
        Business,
        Merchant,
        Product,
        Receipt,
        ReceiptItem,
        Transaction,
        Expense,
        InventoryMovement,
        SocialGeneration,
        DeletionLog,
    )
    Base.metadata.create_all(bind=engine)
    ensure_schema_migrations()


def check_db_connection() -> bool:
    """Verify database connectivity for health checks."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error("Database health check failed: %s", e)
        return False
