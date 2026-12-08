#!/bin/sh
# Vercel build step for services/api (ADR-0017). Vercel runs it from services/api after installing the Python
# dependencies (pyproject.toml [tool.vercel.scripts]). It:
#   1. builds the production staff app (no development tools; the bundle check fails the build if they leaked in);
#   2. copies it to services/api/console_dist, which the deployed function serves (settings._console_dist_default);
#   3. on production deployments only, applies database migrations through the direct (unpooled) database URL.
# Preview deployments never migrate: they would change the shared staging database from an unmerged branch.
set -eu

repo_dir=$(cd "$(dirname "$0")/.." && pwd)
api_dir="$repo_dir/services/api"
web_dir="$repo_dir/apps/web"

echo "vercel-build: building the staff app"
npm --prefix "$web_dir" ci --no-fund --no-audit
npm --prefix "$web_dir" run build
npm --prefix "$web_dir" run check-bundle

if [ -e "$api_dir/console_dist" ]; then
  echo "vercel-build: services/api/console_dist already exists; remove it by hand before building" >&2
  exit 1
fi
mkdir "$api_dir/console_dist"
cp -R "$web_dir/dist/." "$api_dir/console_dist/"

if [ "${VERCEL_ENV:-}" = "production" ]; then
  if [ -z "${DATABASE_URL_UNPOOLED:-}" ]; then
    echo "vercel-build: DATABASE_URL_UNPOOLED is not set; migrations need the direct (unpooled) database URL" >&2
    exit 1
  fi
  echo "vercel-build: applying migrations (production deployment)"
  (cd "$api_dir" && DATABASE_URL="$DATABASE_URL_UNPOOLED" python manage.py migrate --noinput)
else
  echo "vercel-build: ${VERCEL_ENV:-local} deployment, migrations skipped"
fi
