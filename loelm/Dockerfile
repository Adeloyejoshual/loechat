# LoeLM's own inference service; no hosted model API or third-party weights.
# Build with repository root as the Docker context.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LOELM_CHECKPOINT_PATH=/app/checkpoints/loelm-en-v2.pt

WORKDIR /app
COPY loelm/requirements-inference.txt ./requirements-inference.txt
RUN pip install --no-cache-dir -r requirements-inference.txt
COPY loelm/ ./

EXPOSE 10000
CMD ["sh", "-c", "uvicorn inference:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
