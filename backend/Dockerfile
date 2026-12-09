# Backend Dockerfile for FastAPI
FROM python:3.11-slim

WORKDIR /app

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install CPU-only PyTorch first (much smaller than the default CUDA wheel).
# torch is pinned here so the requirements install below reuses it.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.2.0"

# Install python dependencies
COPY requirements.txt .
RUN pip install -r requirements.txt

# Copy application source code
COPY . .

# Create media directory and model cache directory (BGE-M3 weights are mounted here)
RUN mkdir -p /app/media /app/models

ENV HF_HOME=/app/models/hf \
    EMBEDDING_MODEL_PATH=/app/models/bge-m3

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
