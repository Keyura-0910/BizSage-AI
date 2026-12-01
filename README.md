# BizSage AI – Smart Business Intelligence

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.141.1-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-18.3.1-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-5.3.1-646CFF?logo=vite&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.0-D71F00)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.9.0-F7931E?logo=scikitlearn&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5.0-5C3EE8?logo=opencv&logoColor=white)

**BizSage AI – Smart Business Intelligence** is an AI-powered small-business operations and decision-support platform. It combines receipt & handwritten bill OCR, spreadsheet ingestion, deterministic financial analytics, inventory & purchase tracking, 7-day machine-learning sales forecasting, multilingual Generative AI insights/chat, marketing campaign planning, and social media content + promotional poster generation inside one full-stack web application.

### Live Cloud Deployment (₹0 Free Tier)

- **Live Web App (Cloudflare Pages Free):** https://bizsage-ai.pages.dev
- **Live Backend API (Render Free Docker):** https://bizsage-ai-backend.onrender.com
- **Interactive Swagger API Docs:** https://bizsage-ai-backend.onrender.com/docs
- **Database (Neon Free PostgreSQL):** Managed PostgreSQL 18 (`aws-ap-southeast-1`, Singapore)

> **Cold-Start Note:** Because the backend runs on Render's Free compute tier (spins down after 15 minutes of inactivity), the very first request after an idle period may take ~45–60 seconds while the container wakes up.

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [Project Objectives](#3-project-objectives)
4. [Key Features and Modules](#4-key-features-and-modules)
5. [Technology Stack](#5-technology-stack)
6. [System Architecture](#6-system-architecture)
7. [Application Workflow](#7-application-workflow)
8. [Project Folder Structure](#8-project-folder-structure)
9. [Installation Prerequisites](#9-installation-prerequisites)
10. [Complete Local Installation Instructions](#10-complete-local-installation-instructions)
11. [Backend Setup and Execution](#11-backend-setup-and-execution)
12. [Frontend Setup and Execution](#12-frontend-setup-and-execution)
13. [Database Configuration](#13-database-configuration)
14. [Environment Variables and `.env.example`](#14-environment-variables-and-envexample)
15. [API Endpoints Overview](#15-api-endpoints-overview)
16. [OCR and Data Processing Workflow](#16-ocr-and-data-processing-workflow)
17. [Business Analytics and Inventory Management](#17-business-analytics-and-inventory-management)
18. [Sales Forecasting Methodology and Evaluation Metrics](#18-sales-forecasting-methodology-and-evaluation-metrics)
19. [Generative AI Integration](#19-generative-ai-integration)
20. [Application Usage Instructions](#20-application-usage-instructions)
21. [Screenshots](#21-screenshots)
22. [Testing Instructions and Verified Test Results](#22-testing-instructions-and-verified-test-results)
23. [Limitations](#23-limitations)
24. [Future Enhancements](#24-future-enhancements)
25. [Academic Project Information](#25-academic-project-information)
26. [License Information](#26-license-information)

---

## 1. Project Overview

Small retail shops, kirana/grocery stores, boutiques, and local service businesses frequently track sales across paper receipts, handwritten notebooks, and scattered spreadsheets. **BizSage AI** unifies these operational records into a persistent relational database and transforms them into verified KPIs, stock-out alerts, short-term demand forecasts, and actionable marketing assets—while enforcing human-in-the-loop confirmation before writing extracted records and strictly grounding all AI responses in computed database facts.

---

## 2. Problem Statement

Small-business owners typically lack enterprise ERP or BI software and face four recurring challenges:
- **Manual bookkeeping overhead**: Paper invoices, thermal receipts, and handwritten bills are time-consuming to digitize.
- **Disconnected inventory & finances**: Recording sales without syncing stock levels leads to unexpected stock-outs, while mixing supplier purchases with operating expenses distorts profit margins.
- **Unreliable AI hallucinations**: Generic chatbots fabricate numbers if they are not anchored to verified database queries.
- **Language & marketing barriers**: Owners need operational insights and promotional content in regional languages (Hindi, Marathi, English) with ready-to-share visuals.

---

## 3. Project Objectives

1. Automate receipt and handwritten bill digitization (JPG, JPEG, PNG, PDF) with OpenCV preprocessing, Gemini Vision / local Tesseract & PyMuPDF extraction, and editable confirmation.
2. Provide deterministic, database-driven business analytics, product rankings, and stock-out velocity warnings.
3. Maintain strict separation between sales revenue, supplier purchases (COGS), operating expenses, and physical vs. receipt-inferred inventory movements.
4. Deliver 7-day sales forecasting using Scikit-learn Linear Regression with holdout MAE/RMSE metrics.
5. Ground all Generative AI features (Insights, Ask Assistant, What-If explanations, Marketing Campaigns, Social Media Captions, and Consolidated Reports) in actual stored business data across **English**, **Hindi**, and **Marathi**.
6. Generate downloadable promotional posters tailored to social media platform dimensions.

---

## 4. Key Features and Modules

| Module | Capabilities |
|---|---|
| **Receipt & Handwritten OCR** | Drag-and-drop multi-file upload (`.jpg`, `.jpeg`, `.png`, `.pdf`), OpenCV preprocessing (deskew, CLAHE, denoising, shadow normalization, handwriting stroke mode), Gemini Vision + Tesseract/PyMuPDF fallback, editable line-item review, duplicate detection |
| **CSV / Excel & NLP Input** | `.csv`, `.xlsx`, `.xls` preview with heuristic/AI column mapping; natural-language single-entry extraction (`"Sold 5 kg Rice for Rs 300"`) |
| **BI Dashboard** | Total revenue, transactions, units sold, estimated net profit, daily/weekly/monthly trend charts, category breakdown, most-selling & least-selling products, date-range filters |
| **Inventory & Purchases** | Product catalog CRUD, stock-in/out & physical audit verification (`verified_stock` vs `inferred_stock_delta`), movement ledger, dedicated supplier purchase recording with invoice deduplication |
| **7-Day Sales Forecast** | Scikit-learn `LinearRegression` on date features with 7-point holdout `MAE` and `RMSE` (requires >= 14 days of sales history) |
| **What-If Simulator** | Simulates price or expense changes against the 30-day revenue/expense baseline with AI-assisted commentary |
| **Multilingual AI Insights & Chat** | Operational summaries, prioritized action plans, and Q&A (`POST /api/chat`) in **English**, **Hindi (हिन्दी)**, and **Marathi (मराठी)** |
| **AI Campaign Planner** | Advisory campaigns backed by sales velocity and inventory checks (flags out-of-stock/low-stock SKUs, validates discount & budget allocations) |
| **Social Content & Poster Studio** | Platform-specific copy for **Instagram**, **Facebook**, **WhatsApp**, and **LinkedIn** (linked to campaigns or standalone) + downloadable PNG/JPG promotional posters |
| **Consolidated Reports** | Printable executive report combining KPIs, purchases, inventory, alerts, forecast, AI insights, campaign recommendation, and social caption |

---

## 5. Technology Stack

- **Frontend**: React 18.3, Vite 5.3, Tailwind CSS 3.4, React Router 6, Recharts 2.12, Axios 1.7, Lucide React, React Hot Toast
- **Backend**: Python 3.11+ (tested on Python 3.14), FastAPI 0.141, Uvicorn 0.52, Pydantic v2, SQLAlchemy 2.0
- **Database**: SQLite (local development with WAL mode & foreign keys) and **PostgreSQL 18** via `psycopg` v3 (`DATABASE_URL`, hosted on Neon Free in production)
- **OCR & Computer Vision**: OpenCV (`opencv-python-headless` 5.0), PyMuPDF (`pymupdf` 1.28), Pillow 12.3, `pytesseract` 0.3.13, RapidFuzz 3.14
- **ML & Data**: pandas 3.0, NumPy 2.5, scikit-learn 1.9, openpyxl 3.1, xlrd 2.0
- **Generative AI**: Google GenAI SDK (`google-genai` 2.19 — Gemini Vision, Gemini text, Imagen 3), OpenAI SDK 3.2 (optional provider)
- **Testing**: `pytest` 9.1 + `httpx` (backend), `vitest` 1.6 + `@testing-library/react` (frontend)

---

## 6. System Architecture

```mermaid
flowchart TD
    UI["React 18 + Vite Frontend (Tailwind / Recharts)"] -->|"REST JSON & Multipart (/api/*)"| API["FastAPI Backend (main.py)"]

    subgraph Services["Backend Services"]
        OCR["OCR & Image Pipeline (OpenCV + PyMuPDF + Gemini Vision / Tesseract)"]
        PARSER["Deterministic Receipt Parser & Normalizer"]
        ANALYTICS["Analytics Engine (KPIs, Trends, Stock Velocity)"]
        FORECAST["ML Forecast Engine (scikit-learn LinearRegression)"]
        AI["Multilingual AI Service (Insights, Chat, What-If)"]
        CAMP["Campaign Planner & Budget/Stock Validator"]
        SOCIAL["Social Content & Pillow/Imagen Poster Generator"]
    end

    API --> OCR --> PARSER
    API --> ANALYTICS
    API --> FORECAST
    API --> AI
    API --> CAMP
    API --> SOCIAL

    PARSER -->|"Atomic Confirm"| DB[("SQLite Database (SQLAlchemy ORM)")]
    ANALYTICS --> DB
    FORECAST --> DB
    CAMP --> DB
    AI -->|"Verified Context Only"| ANALYTICS
```

---

## 7. Application Workflow

1. **Authenticate & Workspace Setup**: Register/sign in via `/api/auth/*`, create a business workspace (or load 90-day grocery/clothing demo datasets).
2. **Ingest Data**:
   - Upload printed receipts (`.jpg`, `.jpeg`, `.png`, `.pdf`) or handwritten bill photos in **Receipt OCR**, review/edit extracted line items, resolve any duplicate warning, and confirm to persist `Receipt`, `ReceiptItem`, `Transaction`, and `InventoryMovement` records.
   - Alternatively import `.csv`/`.xlsx`/`.xls` files, record confirmed supplier stock purchases in **Purchases**, log operating expenses in **Expenses**, or enter quick text transactions.
3. **Analyze & Forecast**: Explore live KPIs, category shares, least/most-selling items, stock-out alerts, and 7-day sales forecasts on **Dashboard** and **Sales Forecast**.
4. **Act & Promote**: Generate multilingual **AI Insights**, ask grounded questions in **Ask Assistant**, build inventory-validated **Campaign Plans**, and export **Social Media Captions + Downloadable PNG/JPG Posters** or print a **Consolidated Report**.

---

## 8. Project Folder Structure

```text
BizSage-AI/
├── backend/
│   ├── main.py                  # FastAPI entry point, CORS, health check, optional SPA static serving
│   ├── start.py                 # Windows/OpenBLAS-safe Uvicorn startup runner
│   ├── database.py              # SQLAlchemy engine, SQLite WAL/FK pragmas, additive migrations
│   ├── models.py                # User, Business, Merchant, Product, Receipt, ReceiptItem, Transaction, Expense, InventoryMovement
│   ├── schemas.py               # Pydantic request/response schemas
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── routes/
│   │   ├── auth.py              # Register, login, /me
│   │   ├── businesses.py        # Business CRUD & demo loader
│   │   ├── receipts.py          # /api/receipts/* (upload, process, confirm, CRUD, ocr-status)
│   │   ├── data_input.py        # CSV/Excel, legacy OCR image, NLP entry
│   │   ├── products.py          # Product CRUD & stock adjustments
│   │   ├── inventory.py         # /api/inventory/* (overview, low-stock, movements, adjust)
│   │   ├── transactions.py      # Sales/purchase ledger CRUD
│   │   ├── purchases.py         # /api/purchases/* (confirmed stock purchases & dedup)
│   │   ├── expenses.py          # Operating expenses CRUD
│   │   ├── analytics.py         # /api/analytics/* & /api/businesses/{id}/analytics/*
│   │   ├── forecast.py          # 7-day ML forecast endpoint
│   │   ├── ai_routes.py         # Insights, /api/chat, What-If, action plan
│   │   ├── campaigns.py         # /api/campaigns/generate & business-scoped route
│   │   ├── social.py            # /api/social/generate & business-scoped route
│   │   ├── posters.py           # /api/posters/generate & /api/posters/{id}/image
│   │   └── reports.py           # Consolidated executive report endpoint
│   ├── services/
│   │   ├── ocr_service.py       # Validation, PDF rendering, OpenCV preprocessing, Gemini Vision & Tesseract
│   │   ├── receipt_parser.py    # Deterministic receipt parser (INR/GST/dates/line items)
│   │   ├── receipt_service.py   # Atomic receipt persistence, duplicate detection, stock sync
│   │   ├── analytics.py         # Deterministic KPIs, velocity, stock-out calculations
│   │   ├── forecast.py          # LinearRegression forecasting + MAE/RMSE
│   │   ├── ai_service.py        # Multilingual LLM/fallback insights, chat, What-If, NLP
│   │   ├── campaign_planner.py  # Inventory/budget-validated marketing campaigns
│   │   ├── social_generator.py  # Platform-specific social media copy generator
│   │   ├── poster_generator.py  # Pillow / Imagen promotional poster generator
│   │   ├── data_import.py       # Spreadsheet parsing & column-mapped import
│   │   └── demo_loader.py       # 90-day grocery & clothing demo data seeder
│   └── tests/
│       ├── test_receipts_and_bi.py
│       └── test_additional_features.py
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js           # Dev proxy (/api -> 127.0.0.1:8000) & Vitest config
│   ├── tailwind.config.js
│   ├── public/
│   │   └── _redirects           # Cloudflare Pages SPA fallback routing (/* /index.html 200)
│   └── src/
│       ├── App.jsx
│       ├── main.jsx
│       ├── index.css
│       ├── services/api.js
│       ├── context/             # AuthContext, BusinessContext
│       ├── components/          # AppLayout, Sidebar, Navbar, KPICard, LanguageSelector, etc.
│       ├── pages/               # Landing, Login, Register, BusinessSetup, Dashboard, Receipts, DataInput, Transactions, Purchases, Products, Expenses, AIInsights, CampaignPlanner, SocialGenerator, Forecast, WhatIf, AskAI, Reports, Settings
│       └── test/                # Receipts.test.jsx, AdditionalFeatures.test.jsx
├── data/
│   ├── grocery_demo.csv
│   └── clothing_demo.csv
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile                   # Multi-stage build with Tesseract 5.5 + OpenCV + dynamic $PORT
├── docker-compose.yml
├── render.yaml                  # Render Free Docker Blueprint configuration
└── README.md
```

---

## 9. Installation Prerequisites

- **Python**: 3.11+ (verified on Python 3.14)
- **Node.js**: 18+ and npm
- **Optional (for local offline OCR of image receipts)**:
  - Windows: `winget install --id UB-Mannheim.TesseractOCR`
  - Ubuntu/Debian: `sudo apt-get install tesseract-ocr`
- **Optional (for Gemini Vision OCR, LLM Insights/Chat, and Imagen backgrounds)**: A Google Gemini API key (`GEMINI_API_KEY`) or OpenAI API key (`LLM_API_KEY` with `LLM_PROVIDER=openai`).

---

## 10. Complete Local Installation Instructions

```bash
git clone https://github.com/Keyura-0910/BizSage-AI.git
cd BizSage-AI
cp .env.example .env
```

Edit `.env` to set a strong `SECRET_KEY` and optionally add your `GEMINI_API_KEY` and/or `TESSERACT_CMD`.

---

## 11. Backend Setup and Execution

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python start.py
```

- FastAPI server: `http://127.0.0.1:8000`
- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

---

## 12. Frontend Setup and Execution

Open a second terminal from the project root:

```bash
cd frontend
npm install
npm run dev
```

- Frontend Dev Server: `http://localhost:5173` (Vite automatically proxies `/api` requests to `http://127.0.0.1:8000`).

---

## 13. Database Configuration

- **Local Development:** Defaults to SQLite via SQLAlchemy (`backend/business_assistant.db`) with `PRAGMA foreign_keys=ON` and `PRAGMA journal_mode=WAL`.
- **Cloud Production (PostgreSQL):** Set `DATABASE_URL` to a PostgreSQL connection string (`postgres://` and `postgresql://` URLs are normalized automatically to `postgresql+psycopg://` with `pool_pre_ping=True` and `pool_recycle=300`).
- `create_tables()` in `backend/database.py` creates all tables on startup and runs dialect-safe `ensure_schema_migrations()` (`TIMESTAMP` on PostgreSQL, `DATETIME` on SQLite).
- **ORM Models (`backend/models.py`)**: `User`, `Business`, `Merchant`, `Product`, `Receipt`, `ReceiptItem`, `Transaction`, `Expense`, `InventoryMovement`.

---

## 14. Environment Variables and `.env.example`

| Variable | Purpose | Default |
|---|---|---|
| `ENVIRONMENT` | `development` or `production` | `development` |
| `SECRET_KEY` | HMAC-SHA256 signing key for auth tokens | Dev fallback (override in prod) |
| `ALLOWED_ORIGINS` | Comma-separated allowed CORS origins | `localhost:5173,127.0.0.1:5173` |
| `SERVE_FRONTEND` | Serve `frontend/dist` from FastAPI | `false` |
| `DATABASE_URL` | SQLAlchemy database connection URL (SQLite or PostgreSQL) | `sqlite:///./backend/business_assistant.db` |
| `LLM_PROVIDER` | `gemini` or `openai` | `gemini` |
<<<<<<< HEAD
| `GEMINI_API_KEY` / `LLM_API_KEY` | API key for Gemini Vision & LLM text | *(blank = deterministic fallback)* |
| `GEMINI_MODEL` | Gemini model ID | `gemini-3.5-flash-lite` (Free tier) |
| `IMAGEN_MODEL` | Google Imagen model ID (paid tier only) | `imagen-3.0-generate-002` |
=======
| `GEMINI_API_KEY` / `LLM_API_KEY` | API key for Gemini Vision, LLM text, & Imagen | *(blank = deterministic fallback)* |
| `GEMINI_MODEL` | Gemini model ID | `gemini-3.5-flash-LITE` |
| `IMAGEN_MODEL` | Google Imagen model ID | `imagen-3.0-generate-002` |
>>>>>>> 11df4ad (Enhance BizSage AI features and receipt processing)
| `OPENAI_MODEL` | OpenAI model ID (when `LLM_PROVIDER=openai`) | `gpt-4o-mini` |
| `TESSERACT_CMD` | Explicit path to `tesseract` binary | Auto-detected (`/usr/bin/tesseract` in Docker) |
| `MAX_RECEIPT_FILE_SIZE_MB` | Maximum receipt upload size in MB | `10` |
| `VITE_API_URL` | Frontend build-time API base URL (`frontend/`) | `/api` |

---

## 15. API Endpoints Overview

- **System**: `GET /api/health`
- **Auth**: `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- **Businesses**: `GET/POST /api/businesses`, `GET/PUT/DELETE /api/businesses/{id}`, `POST /api/businesses/{id}/load-demo`
- **Receipts & OCR**: `GET /api/receipts/ocr-status`, `POST /api/receipts/upload`, `POST /api/receipts/process`, `POST /api/receipts/confirm`, `GET /api/receipts`, `GET/PUT/DELETE /api/receipts/{id}`
- **Data Input**: `/api/businesses/{id}/data-input/{upload-csv,validate-csv,import-csv,upload-image,confirm-ocr,nlp-extract,confirm-nlp}`
- **Inventory & Products**: `GET /api/inventory`, `GET /api/inventory/low-stock`, `GET /api/inventory/movements`, `GET /api/inventory/{id}/movements`, `POST /api/inventory/{id}/adjust`, plus `/api/businesses/{id}/products/*`
- **Transactions, Purchases & Expenses**: `/api/businesses/{id}/transactions/*`, `/api/purchases` (`GET`, `POST`, `DELETE`), `/api/businesses/{id}/expenses/*`
- **Analytics & Forecast**: `GET /api/analytics/{overview,sales,products}`, `/api/businesses/{id}/analytics/{summary,top-products,least-selling,low-stock,nearing-stockout,slow-products,daily-sales,daily-expenses,sales-by-category,expense-by-category,dashboard}`, `GET /api/businesses/{id}/forecast`
- **GenAI, Campaigns, Social & Posters**: `POST /api/chat`, `/api/businesses/{id}/ai/{insights,chat,extract-text,whatif,action-plan}`, `POST /api/campaigns/generate`, `POST /api/social/generate`, `POST /api/posters/generate`, `GET /api/posters/{poster_id}/image`
- **Reports**: `GET /api/businesses/{id}/reports/full?period_days=30&language=English`

---

## 16. OCR and Data Processing Workflow

1. **Validation**: `validate_receipt_file()` verifies `.jpg`, `.jpeg`, `.png`, `.pdf`, non-zero size, max size (`10 MB`), and binary magic headers.
2. **PDF Decoding**: PyMuPDF (`pymupdf`) extracts embedded text layers and renders up to 5 pages at ~220 DPI PNG.
3. **OpenCV Preprocessing**:
   - *Printed mode*: EXIF transpose, blank-image rejection, resolution scaling, skew estimation & affine deskew, `fastNlMeansDenoising`, morphological illumination normalization, CLAHE contrast enhancement, unsharp sharpening, and adaptive Gaussian thresholding.
   - *Handwritten mode (`document_type="handwritten"`)*: Bilateral edge-preserving denoising, stronger CLAHE (`clipLimit=3.0`), morphological stroke consolidation, and mandatory `needs_review=True`.
4. **Extraction Hierarchy**:
   1. Google Gemini Vision (`google-genai`) returning structured JSON.
   2. Local Tesseract OCR (`pytesseract`) multi-pass (`--oem 3 --psm 6/4`) + deterministic `receipt_parser.py`.
   3. PyMuPDF embedded text layer + `receipt_parser.py`.
5. **Review & Atomic Confirmation**: Editable line items, subtotal/tax/discount reconciliation, SHA-256 `file_hash` and `dedup_signature` duplicate checks (`409 Conflict`), and atomic insertion of `Receipt`, `ReceiptItem`, `Merchant`, `Transaction`, and `InventoryMovement`.

---

## 17. Business Analytics and Inventory Management

- **Deterministic KPIs (`services/analytics.py`)**: Computes revenue, total transactions, total units sold, confirmed receipt count, average transaction value, period-over-period growth %, revenue by product/category, and daily/weekly/monthly series.
- **Stock-Out Velocity**: Calculates 30-day average daily burn rate per product to estimate `days_until_stockout`.
- **Audit vs. Inferred Stock**: Distinguishes `verified_stock` (physical shelf count) from `inferred_stock_delta` (cumulative stock changes from confirmed receipts).
- **Financial Separation**: Keeps `sale` revenue, `purchase` expenditure (`estimated_cogs`), and operating `Expense` categories separate across analytics and reports.

---

## 18. Sales Forecasting Methodology and Evaluation Metrics

- Implemented in `backend/services/forecast.py` using `sklearn.linear_model.LinearRegression`.
- Extracts calendar features `[day, month, weekday, day_of_year]` from daily sales aggregates.
- Requires `MIN_DATA_POINTS = 14` days of sales history; returns a graceful notice if insufficient.
- Evaluates on the last 7 data points using **MAE (Mean Absolute Error)** and **RMSE (Root Mean Squared Error)**, retrains on all available points, and outputs 7-day non-negative daily predictions.

---

## 19. Generative AI Integration

- **Strict Grounding**: All numerical KPIs, rankings, and stock figures are computed in Python/SQLAlchemy first and passed as JSON context to the LLM; the LLM never executes SQL.
- **Multilingual Engine**: Supports **English**, **Hindi (हिन्दी)**, and **Marathi (मराठी)** across Insights, Chat, What-If explanations, Campaigns, Social Content, and Reports, while keeping product names, numbers, currency values, and dates intact.
- **Poster Generation**: Uses Google Imagen (`imagen-3.0-generate-002`) when `GEMINI_API_KEY` is configured and renders high-resolution branded PNG/JPG posters via Pillow when offline or in demo mode (`backend/services/poster_generator.py`).
- **Offline / Demo Fallback**: When no API key is configured, all AI routes continue working via deterministic analytical responses rather than failing.

---

## 20. Application Usage Instructions

1. Open `http://localhost:5173`, register an account, and create a workspace (or load Grocery/Clothing demo data on **Manage Workspaces**).
2. Navigate to **Receipt OCR** to upload printed receipts, PDFs, or handwritten bills, review the extracted table, and click **Confirm & Save to Database**.
3. Use **Purchases** to log supplier restocks and **Inventory & Stock** to perform physical audits.
4. Explore **Dashboard**, **Sales Forecast**, **What-If Simulator**, **AI Insights**, **Ask Assistant**, **Campaign Planner**, **Social Content** (with downloadable posters), and **Reports**.

---

## 21. Screenshots

No pre-captured screenshot files are currently bundled in this repository. Once running locally, you can capture screenshots of `/app/dashboard`, `/app/receipts`, `/app/campaign-planner`, and `/app/social-generator` and place them under `docs/screenshots/`.

---

## 22. Testing Instructions and Verified Test Results

### Backend Test Suite (`pytest`)
```bash
cd backend
python -m pytest tests -v
```
- **Verified Result**: **25 passed** across [test_receipts_and_bi.py](backend/tests/test_receipts_and_bi.py) and [test_additional_features.py](backend/tests/test_additional_features.py), covering:
  - Health checks & DB-unavailable `503` handling
  - File validation, blank image rejection, OpenCV preprocessing (rotated, blurred, low-contrast, handwritten)
  - Indian currency/GST/date parsing, PyMuPDF PDF extraction, mocked Gemini Vision extraction & rate-limit handling
  - Receipt confirmation, duplicate prevention (`409`), persistence across server restart, update/delete stock reversal
  - Inventory adjustments, physical audit verification, purchase-to-expense separation
  - Campaign validation (inventory warnings, budget limits), Instagram/Facebook/WhatsApp/LinkedIn copy, English/Hindi/Marathi generation, PNG/JPG poster rendering & download, and consolidated reports.

### Frontend Test Suite & Production Build (`vitest` & `vite build`)
```bash
cd frontend
npm test
npm run build
```
- **Verified Test Result**: **2 test files passed, 4 tests passed** (`Receipts.test.jsx` and `AdditionalFeatures.test.jsx`).
- **Verified Build Result**: `vite build` succeeded cleanly, emitting production assets to `frontend/dist/`.

### Live Cloud Deployment Verification (`16/16` Checks Passed)

Verified against the deployed production stack (`https://bizsage-ai.pages.dev` + `https://bizsage-ai-backend.onrender.com` + Neon PostgreSQL):
- Frontend SPA routes (`/`, `/login`, `/register`, `/app/dashboard`, `/app/receipts`, `/app/social`) returned HTTP `200`, strict CORS enforced for `https://bizsage-ai.pages.dev`, and zero API secrets leaked into frontend assets.
- Verified user registration/login, workspace setup, demo data load, CSV & `.xlsx` imports, `stock_in` inventory adjustment & low-stock alerts, Tesseract `5.5.0` + `gemini-3.5-flash-lite` OCR & confirmation, analytics KPIs, 7-day ML sales forecasting, AI Insights & Chat, campaign & social generation, PNG/JPG poster downloads, and consolidated report export.
- Verified Neon PostgreSQL persistence across a live Render container restart (`100/100` transactions, `12/12` products, `1/1` receipts, identical revenue).

### Cloud Hosting & Redeployment Guide

1. **Architecture:**
   - **Frontend:** Cloudflare Pages Free (`root_dir: frontend`, `npm run build`, output `dist`, `VITE_API_URL=https://bizsage-ai-backend.onrender.com/api`).
   - **Backend:** Render Free Docker Web Service (`Dockerfile` + `render.yaml`, Singapore region, single Uvicorn worker, dynamic `$PORT`, Tesseract OCR `5.5.0` + OpenCV `5.0.0` + PyMuPDF).
   - **Database:** Neon Free PostgreSQL (`aws-ap-southeast-1`, pooled connection string via `DATABASE_URL`).
2. **Redeploying Future Updates:** Commit changes locally and push to `https://github.com/Keyura-0910/BizSage-AI` (`main`). Both Render (`autoDeploy: yes`) and Cloudflare Pages automatically rebuild and deploy while Neon retains all database data.

*(Note: Live external Gemini Vision / Imagen API calls require a valid `GEMINI_API_KEY`; in offline/test environments without an API key or local Tesseract binary, automated unit tests mock external Gemini calls and verify local PyMuPDF, OpenCV, Pillow, and deterministic fallback paths.)*

---

## 23. Limitations

- **Ephemeral Cloud Disk (Render Free):** Uploaded raw receipt files (`uploads/receipts/`) and server-cached poster images (`uploads/posters/`) reside on Render's temporary filesystem and reset after idle spin-down or restart. Structured receipt metadata, line items, transactions, and analytics persist in Neon PostgreSQL, and poster downloads in `SocialGenerator.jsx` fall back client-side via `image_data_url`.
- **Render Free Idle Spin-Down:** Free backend instances sleep after 15 minutes of inactivity (~45–60s cold-start on the next request).
- **Gemini Free-Tier Data Handling:** On the Gemini API Free tier (without Cloud Billing linked), Google's terms may allow submitted prompts/content to be used for product improvement—avoid submitting confidential business data.
- **Tesseract OCR on Windows:** Requires separate installation of the Tesseract binary (`UB-Mannheim.TesseractOCR`) if running local offline image OCR outside Docker.
- **Handwritten Records:** Cursive or heavily smudged handwriting relies on Gemini Vision for strong accuracy; local Tesseract struggles with freeform handwriting.
- **Poster Backgrounds:** Without `GEMINI_API_KEY` (or on Free tiers where Imagen is unavailable), `poster_generator.py` uses its programmatic Pillow renderer rather than diffusion-generated backgrounds.
- **Forecasting Model:** `LinearRegression` on calendar features is lightweight and explainable, but does not model non-linear seasonality or external holidays.
- **Database Concurrency:** Local SQLite suits single-node development; cloud production uses PostgreSQL via `DATABASE_URL`.

---

## 24. Future Enhancements

- Multi-user role-based access control (owner vs. staff cashier permissions).
- Automated cloud storage (S3/GCS) for archived receipt images and posters.
- Seasonal ARIMA / Prophet / gradient-boosted forecasting models as transaction history grows.
- Barcode / SKU scanner integration in the browser.

---

## 25. Academic Project Information

- **Project Title**: BizSage AI – Smart Business Intelligence
- **Category**: Final-Year Capstone / Major Project
- **Author**: `Keyura-0910`
- **Repository**: `https://github.com/Keyura-0910/BizSage-AI`

---

## 26. License Information

This project is published for academic portfolio and educational demonstration purposes. No dedicated `LICENSE` file is currently included in the repository; contact the repository owner (`Keyura-0910`) regarding reuse or licensing terms.
