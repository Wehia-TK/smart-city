# syntax=docker/dockerfile:1
# Smart Compound API image. Build from the repository root:
#   docker build -f backend/Dockerfile -t smart-compound-api .
# Runs gunicorn on port 8000 as a non-root user. The Flutter web app is deployed separately
# (Azure Static Web Apps), so this image contains only the API.

# Base image pinned by digest; Dependabot (docker ecosystem) proposes updates.
ARG PYTHON_IMAGE=python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

FROM ${PYTHON_IMAGE} AS build
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY requirements.txt .
RUN python -m venv /opt/venv \
 && /opt/venv/bin/pip install --upgrade pip \
 && /opt/venv/bin/pip install -r requirements.txt \
 && /opt/venv/bin/pip uninstall --yes pip

FROM ${PYTHON_IMAGE} AS runtime
ARG SC_VERSION=dev
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SC_VERSION=${SC_VERSION} \
    PORT=8000 \
    GUNICORN_THREADS=8
LABEL org.opencontainers.image.title="smart-compound-api" \
      org.opencontainers.image.source="https://github.com/Wehia-TK/smart-city" \
      org.opencontainers.image.revision="${SC_VERSION}"

# Security fixes released since the base image was built; pip is not needed at run time (its
# vendored libraries would only add scanner findings and attack surface).
RUN apt-get update \
 && apt-get upgrade --yes --no-install-recommends \
 && rm -rf /var/lib/apt/lists/* \
 && python -m pip uninstall --yes pip \
 && groupadd --system --gid 10001 app \
 && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --from=build /opt/venv /opt/venv
WORKDIR /srv/api
COPY --chown=app:app backend/demo_server/*.py ./

USER 10001:10001
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import os, urllib.request; urllib.request.urlopen(f\"http://127.0.0.1:{os.environ.get('PORT', '8000')}/api/health\", timeout=4)"]

# One worker process with threads: the server keeps the document in memory and reloads it per
# request from PostgreSQL, so scaling happens by adding Container App replicas, not workers.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 1 --threads ${GUNICORN_THREADS} --worker-class gthread --timeout 30 --graceful-timeout 20 --access-logfile - --error-logfile - app:app"]
