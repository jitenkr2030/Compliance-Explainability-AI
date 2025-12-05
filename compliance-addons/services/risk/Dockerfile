FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN uv pip install --no-cache-dir -r requirements.txt

COPY services/risk/ ./services/risk/
COPY services/shared/ ./services/shared/

RUN useradd -m -u 1000 compliance && chown -R compliance:compliance /app
USER compliance

EXPOSE 8003

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8003/health || exit 1

CMD ["python", "services/risk/main.py"]
