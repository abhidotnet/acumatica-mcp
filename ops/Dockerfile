# Alternative: docker build -f ops/Dockerfile .
# The canonical Dockerfile is at the repository root (see README).
FROM python:3.11-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    MCP_SERVER_PORT=7331

WORKDIR /app

# Parent build context should be the repo root
COPY ops/requirements.txt /app/ops/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/ops/requirements.txt

COPY . /app

EXPOSE 7331

CMD ["sh", "-c", "uvicorn server:app --host 0.0.0.0 --port ${MCP_SERVER_PORT:-7331}"]
