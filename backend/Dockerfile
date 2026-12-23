FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends tesseract-ocr curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY ml /ml
COPY backend /app

RUN pip install --no-cache-dir -e /ml -e /app \
    && useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/var/media \
    && chown -R appuser:appuser /app/var

USER appuser
EXPOSE 8000

CMD ["sh", "-c", "python scripts/init_db.py && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
