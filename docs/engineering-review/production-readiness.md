# Production readiness (22 Nov 2026)

**Verdict: not ready for production.** The application side is prepared and checked locally, but every live
integration and every hosting step is still **BLOCKED**: there is no host, managed database, bucket, domain,
WhatsApp sender, Maps key or provider-level restore yet. Nothing is deployed and no real customer was messaged.

How to set it up: [../PRODUCTION_SETUP.md](../PRODUCTION_SETUP.md). What was found and fixed:
[findings.md](findings.md). Evidence ledger: [progress.md](progress.md). Branch `review/engineering-2026-11-19`
(local; not pushed, so CI has not run on it).

## 1. Verified (run and observed in this review, locally)
| Item | Evidence |
|---|---|
| Production build has no development tools (simulator page, its API calls and copy) | `npm run build` + `npm run check-bundle` (8 files, none found); the check fails a dev-tools build; the image build of 765cb1a ran it |
| The image builds and runs | `docker build` of 765cb1a + `scripts/smoke-image.sh`: release job migrates, web and worker answer health and readiness, console served, no simulator; `deploy_check` fails only on local media (no bucket) with WhatsApp BLOCKED |
| Start-up refuses unsafe configuration outside local/test | `tests/test_production_guards.py`: DEBUG, missing hosts/https origins/DATABASE_URL/proxy count, weak or malformed keys, the development key values, simulator, fake transport, retired staff channel, production without the WhatsApp sender; empty values mean the default |
| Production starts with no demo data; demo data is detected | `seed_demo`/`demo_totp` refuse outside local/test; `deploy_check` fails on demo records; `demo_data` reports or disables sign-ins (tests) |
| First organisation and admin without hand-written SQL | `bootstrap_site` (12 tests) + `admin_access --first-admin` end to end |
| Database roles: owner for migrations, app role cannot alter, empty, un-trigger or drop the audit table | `infra/postgres/roles.sql` on local PostgreSQL 18 with a scratch database, run as a non-superuser provider admin (before and after migrate) and as the owner (the release job): migrate as owner; web, worker and `bootstrap_site` as the app role; read-only role reads nothing; psql stops and exits non-zero on any error |
| Audit trail append-only, TRUNCATE included, and it survives a restore | core migrations 0003/0008; `scripts/rehearse-restore.sh` all PASS (row counts, both triggers) |
| Backup and restore round trip | `scripts/rehearse-restore.sh` (local Docker PostgreSQL, synthetic data) |
| Web server and worker start, answer health checks and stop cleanly on SIGTERM | gunicorn with `gunicorn.conf.py` + worker in staging mode with placeholder secrets; a worker stuck in its failure loop stops on SIGTERM (test) |
| Read-only smoke test of a deployed URL, proving the release | `scripts/smoke-deployed.sh` against the local staging-mode stack: SMOKE PASS; fails on a wrong release and on a missing sender |
| Logs hold no customer number, code or token | masking filter; gunicorn access log path-only and still encoded (real gunicorn checked); a full flow's log output (test) |
| HTTPS redirect, HSTS, frame, nosniff, referrer policy, Secure cookies | smoke test against the staging-mode stack |
| Webhook refuses a wrong verify token and an unsigned call | smoke test; webhook tests |
| Template variables in the documented order and the wording order | contract tests against `docs/staging/whatsapp-onboarding.md` |
| Test runs cannot reach real WhatsApp, a bucket or Google | `tests/test_isolation.py` |
| Backend suite, retired-flow suite, lint, types, migrations, contract, dead code, static analysis | final results in progress.md (last section) |

## 2. Implemented, not yet verified against the real service
| Item | Why unverified | How it will be verified |
|---|---|---|
| WhatsApp Cloud API sends, template mode, Graph error classification (temporary, configuration, closed window) | no sender; codes taken from Meta's reference, not observed | staging journey (onboarding A9) on test handsets |
| Webhook signature with the real app secret; Meta's GET verification; delivery statuses | no Meta app | onboarding A6; `deploy_check` WhatsApp PASS |
| Template approval with language codes `ar` and `en` and the variable order | not submitted | onboarding A7, B4 |
| Ticket numbers and codes wrapped in invisible left-to-right isolation marks (U+2066/U+2069, AT-38) in every customer message | tested on our side only; whether Meta accepts the marks in template variables and how WhatsApp shows them is not observed. If Meta refused them, every ticket message would fail | onboarding A9 (real handsets, Arabic and English, Android and iPhone) |
| Private S3 bucket (write, read, delete, encryption) | tested against an emulator only | `deploy_check` media PASS on staging |
| `sslmode=require` and role passwords on a managed database | no managed database | first deployment |
| Google Maps browser key restrictions | no key, billing not approved | staging/google-maps.md "Check" |
| Graceful stop within the platform's grace period | no platform | first deployment (grace ≥ 40 s) |
| CI on this branch | not pushed | push, then the CI run |

## 3. Blocked (external inputs and approvals; nothing purchased)
- H1 hosting provider and cost; H2 data location; H3 domains and TLS; H4 RPO and backup retention; H5 monitoring and
  on-call; M1 Google billing ceiling; Meta business verification, numbers, display name, templates, payment method.
- Provider-level restore rehearsal (point-in-time recovery) on staging.
- The real WhatsApp journey on designated test handsets, and the real-device rehearsal (camera, locked screens, GPS).
- Load test against the declared targets (docs/06).
- `scripts/smoke-deployed.sh … --whatsapp configured` → SMOKE PASS on the exact production release.

## 4. Open items that are not blockers but should be known
- Two medium findings remain open, both about tests rather than product behaviour, each deferred with its reason in
  findings.md: the shared backend fixtures still build tickets through the retired intake (B09-14), and the browser
  suite shares one seed, so a CI retry runs against the first attempt's leftovers (B10-10, mitigated). Six more are
  partly fixed, documented, ruled on or waiting for a decision: B02-01 (decision V5), B03-03 (migration 0012 is
  restore-only once live; documented), B03-04 (ruling), B07-06 (pages other than Outages still open on a closed
  operation remembered in the tab), B08-02 (after a lost reply, a retry with a changed body is refused and shows "not
  found" until the next poll; nothing is done twice) and B10-03 (creating and closing an operation is not driven in the
  browser). 81 low findings are recorded and not fixed. No open finding is a known defect in protected behaviour.
- Owner decisions (docs/decisions-needed.md): B02-01 / V5, what a released unclaimed car's ticket becomes and its
  retention; V4, how the app tells a valet about an excellent rating (today the valet is not told).
- The retired valet WhatsApp flow remains in the code for its tests (decision V1); it is refused outside local/test.
