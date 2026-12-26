# Copyright (c) 2026-2027 Mykola Shaulskyi. All rights reserved.
# SPDX-License-Identifier: AGPL-3.0-only

# Stage 1: Build static frontend bundle (Visual System v1.1)
FROM node:24-slim AS frontend-builder
WORKDIR /build
COPY contracts/generated /build/contracts/generated
COPY frontend/package.json frontend/package-lock.json /build/frontend/
RUN npm ci --prefix /build/frontend
COPY frontend /build/frontend
RUN npm run build --prefix /build/frontend

# Stage 2: Minimal Python 3.12 runtime running strictly as non-root user
FROM python:3.12-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    RIFT_MODE=hosted \
    RIFT_STATIC_DIR=/app/frontend/dist

WORKDIR /app

COPY pyproject.toml /app/pyproject.toml
COPY LICENSE NOTICE THIRD_PARTY_NOTICES.md /app/
COPY backend /app/backend
COPY contracts/python /app/contracts/python
RUN pip install --no-cache-dir .

COPY --from=frontend-builder /build/frontend/dist /app/frontend/dist

RUN groupadd -r -g 10001 kairon \
    && useradd -r -u 10001 -g 10001 -d /app -s /sbin/nologin kairon \
    && mkdir -p /var/lib/kairon/inbox \
    && chown -R kairon:kairon /app /var/lib/kairon \
    && chmod 0700 /var/lib/kairon/inbox \
    && install -d -m 0700 -o kairon -g kairon /var/lib/kairon/patch-registry

USER kairon
EXPOSE 8000

CMD ["uvicorn", "rift_oracle.hosted:create_hosted_app_from_env", "--factory", "--host", "0.0.0.0", "--port", "8000"]
