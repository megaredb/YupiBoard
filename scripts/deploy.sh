#!/usr/bin/env bash
# One-command idempotent VPS deploy / update script for YupiBoard (single-subdomain stack).
#
# Usage:
#   ./scripts/deploy.sh                 # Pull latest code, build, migrate DB, restart & verify
#   ./scripts/deploy.sh --no-pull       # Skip git pull (deploy current working tree)
#   ./scripts/deploy.sh --seed          # Also seed QA demo data (skips if DB already has data)
#   ./scripts/deploy.sh --reseed        # Reset & re-seed QA demo data (DESTRUCTIVE!)
#   ./scripts/deploy.sh --create-admin  # Run interactive admin creator after deploy

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

COMPOSE_ARGS=(-f compose.prod.yml)
if [[ -f compose.proxy.override.yml ]]; then
  COMPOSE_ARGS+=(-f compose.proxy.override.yml)
fi
DO_PULL=1
DO_SEED=0
DO_RESEED=0
DO_CREATE_ADMIN=0

for arg in "$@"; do
  case "$arg" in
    --no-pull)       DO_PULL=0 ;;
    --seed)          DO_SEED=1 ;;
    --reseed)        DO_RESEED=1 ;;
    --create-admin)  DO_CREATE_ADMIN=1 ;;
    -h|--help)
      sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'
      exit 0
      ;;
    *)
      echo "Unknown option: $arg (use --help for usage)" >&2
      exit 1
      ;;
  esac
done

log() {
  printf '\033[1;34m[deploy]\033[0m %s\n' "$*"
}

fail() {
  printf '\033[1;31m[deploy] ERROR:\033[0m %s\n' "$*" >&2
  exit 1
}

command -v docker >/dev/null 2>&1 || fail "docker is not installed."
docker compose version >/dev/null 2>&1 || fail "docker compose v2 plugin is not available."

if [[ ! -f .env ]]; then
  fail "Missing .env file. Copy .env.prod.example to .env and configure your domain & secrets first."
fi

# Reject unedited placeholder secrets before touching containers.
if grep -qE 'replace-with-' .env; then
  fail ".env still contains placeholder values ('replace-with-...'). Replace them before deploying."
fi

# Read key variables from .env without executing arbitrary shell code.
read_env_var() {
  local key="$1"
  local default_val="${2:-}"
  local raw
  raw="$(grep -E "^${key}=" .env | tail -n 1 | cut -d '=' -f 2- || true)"
  raw="${raw%\"}"
  raw="${raw#\"}"
  raw="${raw%\'}"
  raw="${raw#\'}"
  echo "${raw:-$default_val}"
}

DOMAIN="$(read_env_var DOMAIN yupiboard.example.com)"
APP_PORT="$(read_env_var APP_PORT 8088)"
COMPOSE_PROFILES_VAL="$(read_env_var COMPOSE_PROFILES "")"

mkdir -p secrets

if [[ "$DO_PULL" -eq 1 ]]; then
  log "Pulling latest changes from git..."
  git pull --ff-only
fi

log "Building Docker images (${COMPOSE_ARGS[*]})..."
docker compose "${COMPOSE_ARGS[@]}" build

log "Starting services and applying Alembic migrations..."
docker compose "${COMPOSE_ARGS[@]}" up -d --remove-orphans

HEALTH_URL="http://127.0.0.1:${APP_PORT}/api/v1/health"
log "Waiting for health check at ${HEALTH_URL}..."
READY=0
for attempt in $(seq 1 45); do
  if curl -fsS --max-time 3 "$HEALTH_URL" >/dev/null 2>&1; then
    READY=1
    break
  fi
  sleep 2
done

if [[ "$READY" -ne 1 ]]; then
  echo ""
  docker compose "${COMPOSE_ARGS[@]}" ps
  echo ""
  docker compose "${COMPOSE_ARGS[@]}" logs --tail=60 backend migrate frontend
  fail "Health check did not become ready at ${HEALTH_URL} within 90s."
fi

if [[ "$DO_RESEED" -eq 1 ]]; then
  log "Resetting and seeding QA demo data..."
  docker compose "${COMPOSE_ARGS[@]}" exec -T backend python -m app.scripts.seed --reset
elif [[ "$DO_SEED" -eq 1 ]]; then
  log "Seeding QA demo data..."
  docker compose "${COMPOSE_ARGS[@]}" exec -T backend python -m app.scripts.seed
fi

if [[ "$DO_CREATE_ADMIN" -eq 1 ]]; then
  log "Creating/promoting admin account..."
  docker compose "${COMPOSE_ARGS[@]}" exec backend python -m app.scripts.create_admin
fi

log "Pruning dangling Docker images..."
docker image prune -f >/dev/null 2>&1 || true

echo ""
docker compose "${COMPOSE_ARGS[@]}" ps
echo ""
log "Deploy complete!"
log "  Local gateway: http://127.0.0.1:${APP_PORT}"
log "  Public URL:    https://${DOMAIN}"
if [[ "$COMPOSE_PROFILES_VAL" == *"mailpit"* ]]; then
  log "  Mailpit QA UI: https://${DOMAIN}/mailpit/"
fi
