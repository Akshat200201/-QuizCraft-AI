# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --home-dir /app app

# --- dependencies (cached layer) ---
FROM base AS deps
COPY pyproject.toml ./
# Install only third-party dependencies first so source edits don't bust this layer.
RUN python -c "import tomllib;d=tomllib.load(open('pyproject.toml','rb'));print('\n'.join(d['project']['dependencies']))" > /tmp/req.txt \
    && pip install -r /tmp/req.txt

# --- development image: adds dev tools, source is bind-mounted by compose ---
FROM deps AS dev
RUN python -c "import tomllib;d=tomllib.load(open('pyproject.toml','rb'));print('\n'.join(d['project']['optional-dependencies']['dev']))" > /tmp/req-dev.txt \
    && pip install -r /tmp/req-dev.txt
COPY . .
RUN mkdir -p /app/storage && chown -R app:app /app
USER app
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# --- production image ---
FROM deps AS prod
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini pyproject.toml ./
RUN mkdir -p /app/storage && chown -R app:app /app
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request,sys;sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/live',timeout=2).status==200 else 1)"
# Migrations are run as a separate release step: `alembic upgrade head`.
# uvicorn handles SIGTERM with graceful shutdown (lifespan disposes the DB pool).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
