#!/usr/bin/env bash
# Local/test only: migrate, seed the synthetic demo, then run the worker and the API together.
# Used by `make demo` and the Playwright suite. Never use for staging or production.
set -euo pipefail
cd "$(dirname "$0")/../services/api"
export SALLIMHA_ENV="${SALLIMHA_ENV:-local}" SIMULATOR_ENABLED=1 WHATSAPP_TRANSPORT=fake
# The local Docker database unless the caller chose another; set here so a DATABASE_URL in .env never decides
# which database `seed_demo --reset` empties (seed_demo also refuses a database not on this machine).
export DATABASE_URL="${DATABASE_URL:-postgres://sallimha:sallimha-local-only@127.0.0.1:55432/sallimha}"
# With SALLIMHA_ENV=local the API reads the git-ignored .env itself (sallimha/settings.py: never over a variable
# set here, never under pytest). The Playwright suite runs with SALLIMHA_ENV=test, so it never reads .env and
# never calls Google.
uv run python manage.py migrate --noinput
uv run python manage.py seed_demo --reset ${SEED_ARGS:-}
uv run python manage.py run_worker --poll 0.5 --id local-worker &
WORKER=$!
trap 'kill $WORKER 2>/dev/null || true' EXIT INT TERM
uv run python manage.py runserver 127.0.0.1:8100 --noreload
