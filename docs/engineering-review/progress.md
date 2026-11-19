# Engineering review: progress ledger

Newest last. Every line records something that actually happened, with evidence.

## 2026-11-19: set-up
- **Capabilities:** verified in this session on 19 Nov (agent smoke tests). Since then, every agent type used for
  the first time was verified on first use.
  - PR Review Toolkit: all six agents.
  - Feature Dev: code-explorer and code-reviewer. code-architect not yet used.
  - Audit Context Building: function-analyzer.
  - Static Analysis: Semgrep 1.186.0, CodeQL 2.27.4.
  - Property-Based Testing: skill loaded. Hypothesis is not yet a dependency.
  - Context7 MCP: connected.
  - Project Playwright 1.65.1.
  - Impeccable 4.9.0 hooks and Security Guidance 2.0.20 hooks: both have execution evidence.
  - Playwright MCP: not configured; not required.
- **Branch:** `review/engineering-2026-11-19` from `4b0e3fc`. The pending review fixes were committed first as
  `6914146`, the starting revision.
- **Baseline** (run on the identical tree just before the branch was made):
  - Ruff, TypeScript, `makemigrations --check`, build and contract: PASS.
  - `make deadcode` (Vulture + Knip): no findings.
  - Backend pytest: 665 passed. Retired-flow suite (`-m whatsapp_staff`, all legacy): 89 passed.
  - Playwright, desktop and mobile: 46 passed, 0 failed, 16 skipped. All 16 are mobile-project copies of tests that
    run their own phone-sized contexts in the desktop project; see `docs/evidence/review-2026-11-19.md`.
  - Semgrep: 1 false positive (webhook challenge echo).
  - CodeQL: Python 21 quality notes; JS 1 false positive.
  - Logs: the scratchpad directory of the session (not kept).
- **coverage.csv generated:** 493 rows, 383 pending, 110 excluded (104 binary or evidence, 2 generated, 4
  lockfiles).

## 2026-11-19: review batches B01, B02, B04, B05 returned (agents read every file fully; reports in batches/)
| batch | files | critical | high | medium | low | report |
|---|---|---|---|---|---|---|
| B01 workflow services | 9 | 0 | 0 | 2 | 11 | B01-workflow-services.md |
| B02 ops models and other services | 39 (38 files + catalogue JSON) | 0 | 1 | 4 | 11 | B02-ops-other.md |
| B04 console API | 15 | 0 | 0 | 3 | 6 | B04-console.md |
| B05 messaging and core | 40 | 0 | 3 | 9 | 12 | B05-messaging-core.md |
| B06 config, deploy, CI, scripts (coordinator) | 24 | 0 | 2 | 5 | 4 (+1 info) | B06-config-deploy.md |
- A01's three worker observations: all confirmed by B05 (B05-04 step isolation, B05-18 `sigtimedwait` swallows
  SIGTERM — reproduced by the agent on Python 3.14.4, B05-06 heartbeat threshold).
- B05-13 (gunicorn access log bypasses masking) was found independently by the coordinator (B06-13 below).

## 2026-11-19: production-readiness fixes (uncommitted until the commit lines below)
- **B06-01..04, 08, 10: settings fail closed** — DEBUG refused outside local/test; hosts, https origins and
  DATABASE_URL required; Fernet and HASH_KEY validated at start-up; local-only `.env` loader; production requires the
  WhatsApp sender. Tests: `tests/test_production_guards.py` (red first).
- **B06-14 (new, medium): an empty value was not the default.** `CONSOLE_DIST=` made the static root the current
  directory (with the new `.env` loader, the API's own source folder would have been served locally);
  `TRUSTED_PROXY_COUNT=` passed the "explicit" check and silently meant 0; `SECURE_HSTS_SECONDS=`/
  `OUTBOX_TRANSIENT_RETRY_WINDOW_S=` crashed with a bare `ValueError`; an unknown `WHATSAPP_TRANSPORT` was accepted.
  Fixed with `_env`/`_whole`/`_directory`; relative directories resolve against the repository root. 16 tests, red
  first.
- **Ruling:** `STAFF_CHANNEL=whatsapp` is refused outside local/test — ADR-0011 retired it and nothing deploys it
  (grep of scripts, CI, Dockerfile, docs); the code and its tests stay (decision V1). Cost if wrong: a deployment that
  relied on the retired channel would not start, with an error naming the variable.
- **B06-06: dev tools out of the production bundle.** Simulator moved to `apps/web/src/dev/` (page, API calls, copy);
  compiled in only by the Vite dev server or `VITE_SALLIMHA_DEV_TOOLS=1` (Vite `define`, replaced at each use site;
  a module-level constant was NOT inlined by the bundler — caught by the new check). `npm run check-bundle` fails a
  build that contains dev tools; it runs in CI and in the image build. Production build: no Simulator chunk, check
  PASS; dev build: check fails as intended. Playwright with the dev build: 46 passed, 0 failed, 16 skipped.
- **B06-05: `manage.py bootstrap_site`** creates the organisation, venue, key board, zones and first admin (no
  credential; next step `admin_access --first-admin`), refuses once an organisation exists (advisory lock), `--dry-run`
  writes nothing. 12 tests, red first.
- **Demo data:** `ops/services/demo_data.py` finds the demo organisation by exact name and accounts that still accept
  a published demo password (`hashers.check_password`, no re-hash write) or the demo second factor. `deploy_check`
  FAILs while any exist; `manage.py demo_data` reports by default, `--disable-sign-ins --operator` stops them. No
  deletion (append-only audit, PROTECT foreign keys); clean path is a fresh database. 7 tests, red first.
- **B06-13 (new, medium; = B05-13): gunicorn access log** logged the full request line, so Meta's
  `hub.verify_token` would reach hosted logs unmasked (shown with gunicorn's own formatter). `services/api/
  gunicorn.conf.py` logs the path only (no query string, no referrer) and sets `graceful_timeout`; the image uses it.
  2 tests.
- **B06-07:** `.env.example` rewritten (9 groups; required/optional; where to obtain; backend vs browser; build-time
  vs restart). `scripts/init_local_env.py` creates `.env` (mode 600) or appends missing names only; prints names,
  never values; refuses a symlink. Exercised on throwaway files; the real `.env` was created from the example
  (placeholders only). The Maps-only loop in `run-local-backend.sh` was removed (the settings loader covers it).
- Backend suite after these changes: **715 passed, 0 failed**; Ruff clean; `tsc` clean; Knip clean.
- An attempt to delete and regenerate the freshly created `.env` was refused by the permission classifier; the file
  was left as created and the settings were changed instead (relative paths resolve against the repository root).

## 2026-11-19: batches B03 and B07 returned
| batch | files | critical | high | medium | low | report |
|---|---|---|---|---|---|---|
| B03 migrations (code-reviewer; report saved by the coordinator from its reply) | 26 | 0 | 1 | 4 | 4 | B03-migrations.md |
| B07 frontend pages (+ dev tools, bundle check) | 37 | 0 | 0 | 7 | 9 | B07-frontend-pages.md |
- B07 confirmed: no dev tools in the production bundle, no unsafe HTML or open redirect, admin pages refused by the
  server, no credential reaches the browser, only the three ADR-0011 roles, no collection code.
- B03-01 is the same defect as B05-23 (audit TRUNCATE).

## 2026-11-19: fixes committed (each red first; suite green after each)
| commit | finding(s) | what |
|---|---|---|
| 6d1c84f | B06-01..04, 08, 10, 14 | settings fail closed; empty values mean the default; retired channel refused when deployed |
| fd1b897 | B06-06 | dev tools out of the production bundle; `check-bundle` in CI and the image |
| 006b9d4 | B06-05 | `bootstrap_site`; demo-data detection in `deploy_check`; `demo_data` command |
| 40e00e8 | B06-13 = B05-13 | gunicorn access log without query strings or referrers |
| 97b0cbc | B06-07 | `.env.example` rewritten; `init_local_env.py` |
| 89539a1 | B02-16 (high) | releasing an unclaimed car refuses an active hold |
| 880de2f | B01-02 | `place_hold` locks the ticket and refuses a car that has gone |
| 2be7723 | B05-03 (high) | template variables in the documented order (jsonb reordered `guest.ticket`) |
| b1c2add | B03-01 = B05-23 (high) | audit TRUNCATE refused on deployed connections; `?sslmode=` reaches the driver (new) |
| bf58b6d | B05-04, B05-18 | worker steps isolated and reported as "failing"; SIGTERM honoured in the failure loop |
| f364c7b | B05-01 (high), B05-05, B05-06 | outbox claims one message at a time; lease 60 s; 10 s budget; stop between messages |
| 39462c8 | B05-02 (high) | dead customer messages: longer backoff, critical alert, audited `inbox_dead` replay |
- **Ruling (B05-02):** replay is a server command for the technical owner, not a console screen — the alert tells the
  supervisor to contact the customer and act for them at once; a console replay screen would add a new admin
  surface. Cost if wrong: replays need someone with server access.
- **Ruling (worker/outbox):** heartbeat stale threshold raised from 15 s to 60 s, justified by the new 10 s send
  budget plus one in-flight send (guard test). Cost if wrong: a dead worker is noticed up to 45 s later.
- Full backend suite after f364c7b: 738 passed, 0 failed; retired-flow suite 89 passed. Restore rehearsal: all PASS
  (now also checks the TRUNCATE trigger).
