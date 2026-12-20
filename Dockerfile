FROM node:24-bookworm-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DATA_DIR=/app/data FASTEMBED_CACHE_PATH=/opt/contractiq-models
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr-eng tesseract-ocr libgomp1 \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home -u 10001 appuser
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p /app/data /opt/contractiq-models \
    && chown -R appuser:appuser /app/data /opt/contractiq-models
COPY backend/ backend/
COPY --chown=appuser:appuser samples/ samples/
COPY --from=web /web/dist/ frontend/dist/
USER appuser
RUN python -c "import json; from backend.jobs import examples; from pathlib import Path; Path('samples/minilm-index.json').write_text(json.dumps(examples()))"
ENV HF_HUB_OFFLINE=1
EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]

