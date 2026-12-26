FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MCPHUB_CACHE_DIR=/data \
    MCP_TRANSPORT=http \
    MCP_HOST=0.0.0.0

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY mcphub ./mcphub
COPY scripts ./scripts
COPY pyproject.toml README.md ./

RUN useradd --create-home --uid 10001 mcphub \
    && mkdir -p /data \
    && chown -R mcphub:mcphub /data /app
USER mcphub

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "scripts/healthcheck.py"]

CMD ["python", "-m", "mcphub.cli", "gateway", "--host", "0.0.0.0"]
