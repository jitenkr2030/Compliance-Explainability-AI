FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    nodejs \
    npm \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN uv pip install --no-cache-dir -r requirements.txt

# Install plotly and other visualization deps
RUN uv pip install plotly kaleido

COPY services/dashboard/ ./services/dashboard/
COPY services/shared/ ./services/shared/

RUN useradd -m -u 1000 compliance && chown -R compliance:compliance /app
USER compliance

EXPOSE 8004

HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8004/health || exit 1

CMD ["python", "services/dashboard/main.py"]
