# Stage 1: Build React + Vite Frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: Python Backend + Tesseract OCR + Built Frontend
FROM python:3.12-slim AS runtime
WORKDIR /app

# Install system dependencies for OpenCV, PyMuPDF, and Tesseract OCR
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    libgl1 \
    libglib2.0-0 \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./backend/requirements.txt
RUN pip install --no-cache-dir -r ./backend/requirements.txt

COPY backend/ ./backend/
COPY data/ ./data/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Persist SQLite database and confirmed receipt uploads via mounted volume
RUN mkdir -p /data/uploads/receipts/pending /data/uploads/receipts/confirmed
ENV PYTHONUNBUFFERED=1 \
    ENVIRONMENT=production \
    SERVE_FRONTEND=true \
    DATABASE_URL=sqlite:////data/business_assistant.db \
    TESSERACT_CMD=/usr/bin/tesseract

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/api/health || exit 1

WORKDIR /app/backend
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
