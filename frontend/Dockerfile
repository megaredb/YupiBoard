# syntax=docker/dockerfile:1

# Stage 1: Export OpenAPI schema directly from FastAPI (no DB/Redis required)
FROM ghcr.io/astral-sh/uv:python3.14-bookworm-slim AS openapi

ENV UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

COPY backend/app ./app
RUN uv run --no-dev python -m app.scripts.export_openapi -o /tmp/openapi.json


# Stage 2: Generate Orval API client and build Vite SPA bundle
FROM node:24-slim AS builder

ENV PNPM_HOME="/pnpm" \
    PATH="$PNPM_HOME:$PATH"

RUN corepack enable && corepack prepare pnpm@12.4.0 --activate

WORKDIR /workspace

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml tsconfig.json ./
COPY frontend/package.json ./frontend/package.json
COPY backend/package.json ./backend/package.json

RUN pnpm install --frozen-lockfile --filter frontend...

COPY frontend ./frontend
COPY --from=openapi /tmp/openapi.json ./frontend/openapi/openapi.json

ARG VITE_API_BASE_URL=""
ARG VITE_PUBLIC_WEB_URL=""
ARG VITE_GOOGLE_CLIENT_ID=""
ARG ANDROID_CERT_SHA256=""

ENV VITE_API_BASE_URL=$VITE_API_BASE_URL \
    VITE_PUBLIC_WEB_URL=$VITE_PUBLIC_WEB_URL \
    VITE_GOOGLE_CLIENT_ID=$VITE_GOOGLE_CLIENT_ID \
    ANDROID_CERT_SHA256=$ANDROID_CERT_SHA256

RUN pnpm --filter frontend run generate:api && pnpm --filter frontend run build


# Stage 3: Serve static SPA with Nginx
FROM nginx:1.27-alpine AS runtime

COPY frontend/nginx.conf /etc/nginx/conf.d/default.conf
COPY frontend/docker-entrypoint.d/40-runtime-config.sh /docker-entrypoint.d/40-runtime-config.sh
RUN chmod +x /docker-entrypoint.d/40-runtime-config.sh
COPY --from=builder /workspace/frontend/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -qO- http://127.0.0.1/healthz || exit 1
