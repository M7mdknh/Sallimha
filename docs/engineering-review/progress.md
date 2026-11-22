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

## 2026-11-19/20: batches B08, B10 and B12 returned (B08 and B10 were cut off by the usage limit and resumed)
| batch | files | critical | high | medium | low | report |
|---|---|---|---|---|---|---|
| B08 frontend components and valet app | 24 | 0 | 1 | 5 | 10 | B08-frontend-components.md |
| B10 browser tests | 13 | 0 | 2 | 10 | 11 | B10-e2e.md |
| B12 this review's own additions (+ re-review of 9 changed files) | 9 (+9) | 0 | 0 | 3 | 7 | B12-review-additions.md |

## 2026-11-20: fixes committed since the last entry (each red first unless stated)
| commit | finding(s) | what |
|---|---|---|
| a9ba4c6 | B04-02 | dashboard and operations list put the open operation first |
| 0293b84 | B12-01, B12-10 | access log keeps the path encoded (an encoded CR/LF forged a line); checked on a real gunicorn |
| c02911b | B12-02 | development key values in the source refused when deployed |
| 6547f5a | B12-03, 05, 06, 08 | sign-in name validated; demo disabling complete; remote `seed_demo --reset` refused |
| 7412380 | new | heartbeat column has a database default, so a rolled-back worker can still beat |
| 38bb669 | new | `/healthz` names the release; `scripts/smoke-deployed.sh` (local rehearsal: SMOKE PASS) |
| 4732293, 4715347 | B03-02, B06-09 | `infra/postgres/roles.sql`; read-only role reads nothing (Security Guidance hook flagged the first version) |
| 3d21a63 | B12-04, B06-11 | `docs/PRODUCTION_SETUP.md` |
| 462659c | B02-04 | outage alert on every open operation |
| a578f32 | B01-04 | accept on a task with no offer deadline → stale, not 500 |
| 57721ed | B01-05 | clearing a hold closes its alert |
| fd06f80 | B04-06 | search with '²' → empty, not 500 |
| b6965c7 | B07-01, 02, 03, 04, 05, 07; B08-01, B08-02 (wording) | truthful states when the server or session fails |
| a7a0bcd | B08-03 | next registration starts empty after a lost reply |
- **Ruling (B12-07):** a `.env` that selects `local` when the real environment sets no `SALLIMHA_ENV` is not changed in
  code: local tools rely on it. PRODUCTION_SETUP says to set `SALLIMHA_ENV` explicitly and never to place a `.env` on
  a server, and `deploy_check` fails a local environment. Cost if wrong: a non-container host with a stray `.env` and no
  `SALLIMHA_ENV` would start with development defaults.
- **Ruling (B12-09):** gunicorn's own error log can include a full URI for an exception that escapes Django (Django
  catches them all in practice). Recorded, not changed.
- **Verified locally (not on a host):** `infra/postgres/roles.sql` on PostgreSQL 18 (owner migrates; web, worker and
  `bootstrap_site` run as the app role; the app role is refused UPDATE, DELETE, TRUNCATE, DISABLE TRIGGER and DROP on
  the audit table); `scripts/smoke-deployed.sh` against gunicorn + worker in staging mode (SMOKE PASS, and it fails a
  wrong release or a missing WhatsApp sender).

## 2026-11-20: stopped at the usage limit — resume here
- **Committed since the last entry:** 5da6d45 panel key (B08-06), 1b83ce8 browser tests for a hold blocking handover
  (B10-01) and keyboard-only use with visible focus (B10-02). Browser specs run in this session: resilience (7 pass),
  corrections (1 pass), holds-keyboard (2 pass). The FULL Playwright suite has not been re-run since b6965c7.
- **Paused reviewers (resume with SendMessage, same agents):** B09 backend tests (pr-test-analyzer) and B11 docs and
  brand (general-purpose). Their reports are not written yet. B13 (files added during the review: roles.sql,
  smoke-deployed.sh, core migrations 0008-0010, inbox_dead, resilience/holds-keyboard specs) has not been launched.
- **Next fixes, in order:** B01-01 (alert `custody_ack_overdue` for a RESERVED retrieval task with an unacknowledged
  RETRIEVAL_TRANSFER older than accepted_warning_s, deduped per transfer, in `dispatch.raise_alerts`; stop offering
  `custody_transfer` in `console/live.py` while the current task is RESERVED), B02-03 (carryover propose/approve/
  release refused while a live move holds the car), B04-03 (codes on DRF 401/403/428), B05-07/B02-02 (inbox payload
  retention), B05-08..11, B03-03..08, B01-03/06/07, the remaining B07/B08/B10 mediums, then lows.
- **Still to write:** `docs/engineering-review/findings.md` (prioritised list across batches with status) and
  `docs/engineering-review/production-readiness.md` (verified / implemented-unverified / blocked).
- **Final checks not yet run on the final tree:** full backend + retired-flow suites, ruff, tsc, build + check-bundle,
  contract, `make deadcode`, Semgrep/CodeQL, full Playwright (desktop + mobile, valet journey on phone and tablet),
  coverage reconciliation (169 files pending at the last count), re-review of files changed after their batch.
- Uncommitted on purpose: the evidence screenshots rewritten by the browser runs (docs/evidence/screens), and the
  owner's `.claude/` and `skills-lock.json`.

## 2026-11-21: resumed after the usage limit; batches B09 and B11 returned
| batch | files | critical | high | medium | low | report |
|---|---|---|---|---|---|---|
| B09 backend tests | 81 | 0 | 3 | 12 | 14 | B09-backend-tests.md |
| B11 docs and brand | 83 | 0 | 3 | 8 | 15 | B11-docs-brand.md |

## 2026-11-21: fixes committed (red first unless stated)
| commit | finding(s) | what |
|---|---|---|
| 3259b87 | B01-01 | unacknowledged custody transfer alerts; a doomed second transfer is not offered |
| d0a4fd0 | B02-03 | no carryover while the car is being moved |
| 26aeef0 | B04-03 | DRF refusals carry codes (not_signed_in, session_ended, not_permitted, csrf_failed) |
| 8a0135f, 217c5c3 | B05-07, B02-02 | retention reaches the webhook inbox and unbound replies |
| 4863605 | B05-11 | same-key retry while the first request runs replays its success (advisory lock) |
| 5a240f3 | B05-10 | key rotation merges a conversation that exists under the new hash |
| d8d9ad2, 1f1521f, c7ae49a | B11-01..24, 26 | docs an operator follows: release order, relay, container commands, replay screen, reference docs |
| 1fcafce | B11-25 | template variables numbered in wording order |
| 2787e2c | B05-08 | Cloud API refusals classed by Meta's error codes (reference read 21 Nov; confirm on staging) |
| 5b85292, 6165f8c | B09-01..03, 06, 09..12, 15; B10-11 | app-mode tests incl. three real-concurrency races (stable 5/5) |
| a528690 | B09-04 | tests cannot reach real WhatsApp, a bucket or Google |
| 0905ef6 | B05-09 | correlation id per inbox item, outgoing message and worker step |
| 42f93db | B07-06 (part) | outage reports never go to a closed operation |
| 40042dc | B08-05 | unusable photos explained before upload; no blank photo; previews freed |
| 3291b09 | B08-04 | alert sound works after a reload or with storage blocked (no automated test: autoplay) |
| 6a81d56 | B03-07 | holds, incidents and alerts must belong to their ticket's event (ops 0014) |
| 58b5e53, fd597a1 | B04-01 | each ticket command documents its own request and response |
| 1b83ce8, 88408c3 | B10-01, 02, 06, 08 | browser: hold blocks handover; keyboard only; tablet journey with touch; plate at handover |
| 6aeeedb | — | findings.md and production-readiness.md |
- **Process slips, both corrected:** 8a0135f and 58b5e53 were committed while one test failed, because the run's exit
  status was piped through `tail` or echoed rather than checked. The next commits (217c5c3, fd597a1) restored green
  suites. Since then every commit is made only inside `if [ $rc -eq 0 ]`.
- **Mutation check:** removing the hold check from `assisted_handover` makes the new app-mode test fail.

## 2026-11-21/22: final fixes and closing checks
| commit | finding(s) | what |
|---|---|---|
| 90434de | — | ledger for the 21 Nov fixes and batches B09/B11 |
| e9fd51f | B10-04, B10-05 | browser tests that could not fail now can |
| 4474a3e | B09-13 | every ticket command refuses a ticket outside the actor's scope, route by route |
| 7dc4ac7 | B09-05 | outbox guarantees tested on customer messages |
| ba4f80b | B10-07 | the losing valet is told (the test found a real defect: the list remounted and lost the message) |
| 9ef4c6d | B09-07 | AT-38: ticket numbers and codes isolated left to right (the test found it was not implemented) |
| 6c099e7 | B13-01 | roles.sql works for a managed provider's non-superuser admin and checks its result |
| 36f8fb8 | B13-02, B13-04 | 404 coded not_found; a late send result finishes only its own claim |
| 018d98e | B13-05, 07, 08, 09 | signal handler, /readyz wording, log test, unawaited click |
| a7295da | B09-08 | dispatcher tests that could not fail in the app marked for the retired flow; app versions added |
| 212f03e | B10-12 | app-mode rating outcomes tested; decisions V4 and V5 recorded |
| 3add4f7 | B10-10 (mitigation) | new browser tests leave every valet free |
| 3d101ef | B13-03, B13-06, B10-09 | 15 s read timeout; smoke test crawls every chunk; custody browser test |
| 554659b | — | coverage.csv reconciled |
| d6c8cbe | — | keyboard test waited for nothing (trace: Tab 3 ms before the session check); findings/readiness updated |
| 7b75cac | B14-01, 02, 03 (B14-04 ruling) | roles.sql stops on any error and runs as the owner; smoke fails when it reads no chunk |
| 765cb1a | B14-05, B10-03 (part) | finder ignores invisible direction marks; exceptions.spec.ts (unclaimed car, incident, report, 360 px) |
- **B13 (files added during the review) and the final independent review** returned; their findings are in
  `batches/B13-*.md` and fixed as listed above. `custody.spec.ts` was written after that review and was not
  independently reviewed (coverage.csv says so).
- **Coverage:** 417 reviewed, 133 excluded (generated, lockfiles, binaries, evidence, this review's own records; see
  inventory.md), 1 removed, 0 pending; 550 tracked files = 417 + 133. Files changed after their independent review
  are marked in the verification column; those changed after B14 (and `custody.spec.ts`, `exceptions.spec.ts`)
  were checked by the coordinator only, not independently re-read.
- **Findings (219):** high 16/16 fixed; medium 67 fixed, 6 partly fixed / decision / documented / ruling (B02-01,
  B03-03, B03-04, B07-06, B08-02, B10-03), 2 open and deferred with reasons (B09-14, B10-10); low 41 fixed, 5
  ruling/partly, 81 recorded and not fixed; info 1.

### Final results on the final revision (765cb1a, 22 Nov, local)
Later commits change only review records (this ledger, findings, coverage, readiness).
| check | result |
|---|---|
| backend suite `SALLIMHA_ENV=test uv run pytest` | 868 passed |
| retired valet-WhatsApp flow `-m whatsapp_staff` | 91 passed |
| `make lint` (ruff, tsc) | pass |
| `makemigrations --check` | no changes |
| `make contract` | regenerated, no diff in contracts/ or schema.ts |
| `make deadcode` (Vulture, Knip) | clean |
| `npm run build` + `npm run check-bundle` | 8 files, no development tools |
| Playwright, full suite (desktop + mobile) | 61 passed, 31 skipped by design (device-specific tests run once), 0 failed. Earlier on d6c8cbe one run failed on the keyboard test's race (Tab pressed before the form existed; fixed in d6c8cbe, then 5 of 5) |
| valet journey on a 360 px phone (mobile project) and on tablets with touch (`tablet.spec.ts`) | pass |
| `docker build --build-arg SALLIMHA_RELEASE=765cb1a` (tag `sallimha:review-765cb1a`; the owner's `sallimha:local` untouched) + `scripts/smoke-image.sh` | built; the build ran `check-bundle` (8 files, no development tools); release 765cb1a in the image; default command gunicorn with `gunicorn.conf.py`. Image smoke: migrate as a release job, health, readiness with the worker, console and assets, HTTPS redirect, no simulator; `deploy_check` fails only on local media (no bucket) with WhatsApp BLOCKED |
| `scripts/smoke-deployed.sh` against gunicorn + worker in staging mode (placeholder secrets, scratch database) | SMOKE PASS for release 765cb1a (16 checks); both processes stopped on SIGTERM. A wrong release gives SMOKE FAIL (checked on d6c8cbe); a site whose chunks cannot be followed gives FAIL (B14-01) |
| Semgrep 1.186 (p/python, django, typescript, react, javascript, secrets) / CodeQL 2.27.4 security-and-quality | Semgrep 2 results, both the webhook challenge echo (text/plain, only after the verify token matches): false positive. CodeQL Python 36 quality notes; the one security-tagged result is inside a test. CodeQL JavaScript 1: the photo thumbnail from a local blob URL, a false positive. Same as every earlier run |
- **B14 (fresh review of the production changes after ba4f80b, 8 files):** 4 low findings. B14-01..03 fixed, each
  shown failing first (zero-chunk smoke site; roles.sql as the owner; plain `psql -f` exit status), and B14-04 is a
  ruling (button titles; check on staging). Report: `batches/B14-final-delta.md`.
- **After B14:** checking its residual note on the isolation marks found B14-05 (the finder ignored no direction
  marks; fixed red first), and B10-03 was partly closed with `exceptions.spec.ts`, shown to fail when approval is
  offered to a supervisor (creating and closing an operation is still not driven in the browser). Staging A9 and production-readiness.md now include checking the marks on real handsets.
- **Left uncommitted on purpose:** the evidence screenshots in `docs/evidence/screens`, which every full browser run
  rewrites, and the owner's `.claude/` and `skills-lock.json`. `apps/web/dist` was last built as a production bundle.
- **Not run here and still BLOCKED:** CI on this branch (not pushed), the real WhatsApp journey, a managed database,
  the bucket, Maps key restrictions, the provider-level restore, the load test (production-readiness.md).
