# B06: configuration, deployment, CI and scripts

**Reviewer:** the coordinating session (this batch drives production readiness). Every file below was read in full.

| path | reviewed | findings | assessment |
|---|---|---|---|
| .dockerignore | yes | — | Keeps `.env*`, caches, `var/`, `dist` and `.git` out of the build context |
| .env.example | yes | B06-07 | Names only, but incomplete and not grouped by required/optional or backend/browser |
| .github/workflows/ci.yml | yes | — | backend, web (contract diff), e2e, image + `check --deploy`; actions pinned to major versions; least-privilege `contents: read` |
| .gitignore | yes | — | Secrets, media, dumps, build output ignored |
| Dockerfile | yes | B06-06 | Multi-stage, non-root uid 10001, frozen deps, no secrets. The console is built once, simulator included |
| Makefile | yes | B06-08 | Clear; `deadcode` added on 19 Nov; nothing loads `.env` |
| contracts/package.json | yes | — | Pins openapi-typescript 7.13.0 with its own TypeScript 5.9.3 (independent of the app's TS 7) |
| docker-compose.yml | yes | — | Local DB only, bound to 127.0.0.1 |
| infra/postgres/init.sql | yes | B06-09 | Refers to a `roles.sql` that does not exist |
| infra/staging/README.md | yes | B06-10 | Accurate process model and release gate |
| infra/staging/oci-riyadh-plan.md | yes | B06-11 | Draft; says PostgreSQL 16+, but the app is tested on 18 |
| scripts/backup.sh | yes | — | Checksummed dump + media; S3 relies on provider versioning (documented) |
| scripts/demo.sh | yes | — | Local only; uses run-local-backend.sh |
| scripts/rehearse-restore.sh | yes | — | Round trip with row counts and the audit trigger |
| scripts/restore.sh | yes | — | Refuses a checksum mismatch; restores into an empty DB |
| scripts/run-local-backend.sh | yes | — | Local/test only; Maps values from `.env` for local (hardened 19 Nov) |
| scripts/smoke-image.sh | yes | — | Staging-mode image smoke with placeholders; checks that the simulator is absent |
| services/api/manage.py | yes | — | Standard |
| services/api/pyproject.toml | yes | — | Pinned/bounded deps; Ruff with security rules; Vulture config |
| services/api/sallimha/__init__.py | yes | — | Empty |
| services/api/sallimha/settings.py | yes | B06-01..05, B06-10 | Mostly fail-closed outside dev; gaps below |
| services/api/sallimha/urls.py | yes | — | Console catch-all excludes api/, webhooks/, health and assets |
| services/api/sallimha/wsgi.py | yes | — | Standard |
| services/api/vulture_allowlist.py | yes | — | One framework-called name, with its reason |

## Findings
| id | sev | category | evidence | scenario / cost | fix | conf |
|---|---|---|---|---|---|---|
| B06-01 | high | security | settings.py:40 `DEBUG = … == "1"` with no guard outside dev | `DJANGO_DEBUG=1` on production shows tracebacks with settings, SQL and request data to anyone who causes an error | Refuse `DEBUG` outside local/test at start-up | 95 |
| B06-02 | medium | config | settings.py:41-44: hosts and origins default to localhost in every environment | A production deploy missing them answers every request with 400 and nothing says why | Require both explicitly outside local/test, with an actionable error; check origins are https | 90 |
| B06-03 | medium | config | settings.py:115-123: outside dev a missing `DATABASE_URL` becomes `postgres://missing` | Fails at the first query with a host-resolution error instead of a configuration error | Raise `ImproperlyConfigured("DATABASE_URL must be set …")` | 95 |
| B06-04 | medium | config | settings.py:47-48: only presence of `FIELD_ENCRYPTION_KEY`/`HASH_KEY` is checked | A malformed Fernet key passes start-up and fails the first registration with a 500 | Validate the Fernet key (and previous keys) and a minimum HASH_KEY length at start-up | 85 |
| B06-05 | high | production gap | `Organization`/`Venue`/`KeyStation` are created only by `seed_demo` (refused outside dev); runbooks/admin-access.md:57 and staging-inputs.md:47 say the bootstrap steps are "to be written" | A production database cannot get its organisation, venue, key board, zones or first admin without hand-written SQL/shell | Add a secure, idempotent bootstrap command and document it | 95 |
| B06-06 | medium | production behaviour | Dockerfile builds the console once; `pages/Simulator.tsx` and the dev API calls ship in the production bundle (the server refuses them with 404) | Dead development UI in production; violates "remove simulator pages from the production build" | Build-time flag: dev tools only when `VITE_SALLIMHA_DEV_TOOLS=1` (demo, e2e); the image builds without it; verify the bundle | 90 |
| B06-07 | low | docs/config | .env.example lacks `STAFF_CHANNEL`, `OUTBOX_TRANSIENT_RETRY_WINDOW_S`, `AWS_*` and `SECURE_*`; there is no required/optional or backend/browser marking | The operator cannot tell what is required or where to get it | Rewrite, grouped, with explanations | 90 |
| B06-08 | low | dev experience | Nothing reads `.env` (except two Maps names in run-local-backend.sh); the README says "copy to .env" | Local settings in `.env` are silently ignored | Load `.env` in settings for `SALLIMHA_ENV=local` only, never over real env vars, never under pytest | 85 |
| B06-09 | low | docs | infra/postgres/init.sql:2 mentions infra/postgres/roles.sql (not in the repo) | Misleads whoever sets up database roles | Point to the actual guidance (ADR-0003) or document the roles in PRODUCTION_SETUP | 95 |
| B06-10 | medium | config | With `WHATSAPP_TRANSPORT=cloud` in production, empty `WHATSAPP_ACCESS_TOKEN`/`PHONE_NUMBER_ID`/`VERIFY_TOKEN` pass start-up (only deploy_check reports BLOCKED) | Every customer message dead-letters after the retry window; the webhook refuses verification | Production: refuse to start without them; staging keeps BLOCKED via deploy_check | 85 |
| B06-11 | low | docs | oci-riyadh-plan.md item 6 "PostgreSQL 16+" | The application is only tested on PostgreSQL 18 | State 18 (tested) or test on the provider's version | 70 |
| B06-12 | info | ops | Dockerfile CMD: gunicorn `--timeout 30`; no `--graceful-timeout` | Gunicorn's default graceful timeout (30 s) applies on SIGTERM; acceptable | none | — |
