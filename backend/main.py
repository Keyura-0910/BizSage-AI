"""
AI Small-Business Operations Assistant — FastAPI entry point.
Run with: uvicorn main:app --reload (or python start.py)
"""
import os

# Prevent OpenBLAS memory allocation errors on Windows
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_MAIN_FREE", "1")

from dotenv import load_dotenv

# Load .env from project root (one level up from backend/) or backend/.env
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(_BASE_DIR, "..", ".env"))
load_dotenv(os.path.join(_BASE_DIR, ".env"))

from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from database import create_tables, check_db_connection
from services.ocr_service import get_ocr_status

# ── import all routers ──
from routes.auth import router as auth_router
from routes.businesses import router as biz_router
from routes.products import router as prod_router
from routes.transactions import router as tx_router
from routes.expenses import router as exp_router
from routes.analytics import router as analytics_router, canonical_router as canonical_analytics_router
from routes.ai_routes import router as ai_router, canonical_chat_router
from routes.forecast import router as forecast_router
from routes.data_input import router as data_input_router
from routes.reports import router as reports_router
from routes.receipts import router as receipts_router
from routes.inventory import router as inventory_router
from routes.campaigns import router as campaigns_router, canonical_router as canonical_campaigns_router
from routes.social import router as social_router, canonical_router as canonical_social_router
from routes.posters import router as posters_router, canonical_router as canonical_posters_router
from routes.reels import router as reels_router, canonical_router as canonical_reels_router
from routes.purchases import router as purchases_router
from routes.diagnostics import router as diagnostics_router

# ── create tables & apply safe migrations on startup ──
create_tables()

# ── ensure uploads dirs exist ──
os.makedirs(os.path.join(_BASE_DIR, "uploads", "receipts", "pending"), exist_ok=True)
os.makedirs(os.path.join(_BASE_DIR, "uploads", "receipts", "confirmed"), exist_ok=True)

app = FastAPI(
    title="AI Small-Business Operations Assistant",
    description="GenAI Receipt-Based Business Intelligence & Inventory Platform.",
    version="2.0.0",
)

# ── CORS — configurable via ALLOWED_ORIGINS env var ──
_default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
_env_origins = os.getenv("ALLOWED_ORIGINS", "").strip()
_allowed_origins = (
    [o.strip() for o in _env_origins.split(",") if o.strip()]
    if _env_origins
    else _default_origins
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── register routers ──
API_PREFIX = "/api"

app.include_router(auth_router, prefix=API_PREFIX)
app.include_router(biz_router, prefix=API_PREFIX)
app.include_router(prod_router, prefix=API_PREFIX)
app.include_router(tx_router, prefix=API_PREFIX)
app.include_router(exp_router, prefix=API_PREFIX)
app.include_router(analytics_router, prefix=API_PREFIX)
app.include_router(canonical_analytics_router, prefix=API_PREFIX)
app.include_router(ai_router, prefix=API_PREFIX)
app.include_router(canonical_chat_router, prefix=API_PREFIX)
app.include_router(forecast_router, prefix=API_PREFIX)
app.include_router(data_input_router, prefix=API_PREFIX)
app.include_router(reports_router, prefix=API_PREFIX)
app.include_router(receipts_router, prefix=API_PREFIX)
app.include_router(inventory_router, prefix=API_PREFIX)
app.include_router(campaigns_router, prefix=API_PREFIX)
app.include_router(canonical_campaigns_router, prefix=API_PREFIX)
app.include_router(social_router, prefix=API_PREFIX)
app.include_router(canonical_social_router, prefix=API_PREFIX)
app.include_router(posters_router, prefix=API_PREFIX)



app.include_router(canonical_posters_router, prefix=API_PREFIX)
app.include_router(reels_router, prefix=API_PREFIX)
app.include_router(canonical_reels_router, prefix=API_PREFIX)
app.include_router(purchases_router, prefix=API_PREFIX)
app.include_router(diagnostics_router, prefix=API_PREFIX)


@app.get("/api/health")
def health(response: Response):
    db_ok = check_db_connection()
    ocr_info = get_ocr_status()
    if not db_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "unavailable",
        "ocr": ocr_info,
    }


# Serve built React frontend in single-container production deployments
_FRONTEND_DIST = os.path.join(_BASE_DIR, "..", "frontend", "dist")
if os.path.isdir(_FRONTEND_DIST) and os.getenv("SERVE_FRONTEND", "true").lower() == "true":
    _ASSETS_DIR = os.path.join(_FRONTEND_DIST, "assets")
    if os.path.isdir(_ASSETS_DIR):
        app.mount("/assets", StaticFiles(directory=_ASSETS_DIR), name="frontend-assets")

    @app.get("/")
    def serve_index():
        return FileResponse(os.path.join(_FRONTEND_DIST, "index.html"))

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            return Response(status_code=404)
        candidate = os.path.join(_FRONTEND_DIST, full_path)
        if os.path.isfile(candidate):
            return FileResponse(candidate)
        return FileResponse(os.path.join(_FRONTEND_DIST, "index.html"))
else:
    @app.get("/")
    def root():
        return {
            "message": "AI Small-Business Operations Assistant API",
            "docs": "/docs",
            "health": "/api/health",
            "status": "running",
        }
