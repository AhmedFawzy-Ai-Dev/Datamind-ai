# DataMind AI API — Python 3.12 (host may be 3.14; the container is the source of truth)
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/srv

WORKDIR /srv

# System deps kept minimal; scientific wheels are prebuilt for 3.12.
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# ---- Test/build stage: install dev deps and run the suite ----
FROM base AS test
COPY requirements.txt requirements-dev.txt ./
RUN pip install --timeout 120 --retries 5 -r requirements-dev.txt \
    && pip freeze > /srv/requirements.lock.txt
COPY . .
CMD ["pytest"]

# ---- Runtime stage: slim, runtime deps only, non-root ----
FROM base AS runtime
COPY requirements.txt ./
RUN pip install --timeout 120 --retries 5 -r requirements.txt
# Gemini provider in its own layer so its heavier deps don't force a full rebuild.
RUN pip install --timeout 300 --retries 10 "langchain-google-genai>=2.0" \
    && pip freeze > /srv/requirements.lock.txt
COPY . .
RUN chmod +x docker-entrypoint.sh \
    && useradd --create-home --uid 10001 appuser \
    && mkdir -p /data/storage \
    && chown -R appuser:appuser /srv /data/storage
USER appuser
# A fresh named volume mounted at /data/storage inherits this ownership.
VOLUME ["/data/storage"]
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health').status==200 else 1)"
CMD ["./docker-entrypoint.sh"]
