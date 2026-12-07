# Production setup

**Status (20 Nov 2026): nothing is deployed.** No host, managed database, bucket, domain, WhatsApp sender or Maps key
exists yet. Everything below that needs one of them is **BLOCKED** until it is done and observed on staging, then on
production. The readiness report lists what is verified and what is not:
[engineering-review/production-readiness.md](engineering-review/production-readiness.md).

Rules that apply throughout:
- No purchase, plan or billing change until the owner approves the hosting option and its cost
  ([decisions-needed.md](decisions-needed.md) H1, M1; Meta payment in W1/B3).
- Secrets go from the provider's console straight into the hosting secret store. Never into chat, a ticket, this
  repository, a file on a server or a command line that is logged.
- Real WhatsApp messages go only to the designated test handsets until go-live; no real customer is messaged during
  setup or testing.

## 1. What runs
One image ([Dockerfile](../Dockerfile)), three process types ([infra/staging/README.md](../infra/staging/README.md)):

| Process | Command | Database URL | Replicas |
|---|---|---|---|
| Release job, before each rollout | `python manage.py migrate --noinput`; then `python manage.py deploy_check` once a worker is running (it fails while no worker heartbeat is fresh), before traffic is routed | owner role | one-off |
| Web: API, webhook and the staff app on one origin | image default (`gunicorn --config gunicorn.conf.py …`) | app role | ≥ 1 (production ≥ 2) |
| Worker | `python manage.py run_worker` | app role | ≥ 1, always running |

- **Health:** `/healthz` (process up, and the `release` it runs) for liveness; `/readyz` (database, worker heartbeat
  under 60 s, WhatsApp status) for monitoring. `/readyz` is 503 while the worker is stale **or failing** (a step keeps
  raising). Both are exempt from the HTTPS redirect for the load balancer's plain-HTTP probes.
- **Shutdown:** on SIGTERM the web server finishes requests in flight for up to 30 s; the worker finishes the message
  in hand and stops (it never stops mid-send). Give each process a stop grace period of **at least 40 s**.
- **Logs** go to stdout/stderr. Application logs pass through a masking filter (phone numbers, codes, tokens,
  secrets); the web server's access log carries the encoded path only, never the query string or referrer.

## 2. External services
| Service | Used for | Required | Settings | Where it comes from | Cost / approval | Status |
|---|---|---|---|---|---|---|
| Container hosting | the three processes, TLS proxy, secret store | yes | `TRUSTED_PROXY_COUNT` (proxies in front) | provider console | owner approves (H1) | BLOCKED |
| Domain, DNS, TLS certificate | HTTPS origin for the staff app and the webhook | yes | `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | registrar / provider | owner (H3) | BLOCKED |
| Managed PostgreSQL **18** | all durable state | yes | `DATABASE_URL` (two URLs, §4) | provider console | part of H1 | BLOCKED |
| Private S3-compatible bucket | car and incident photos | yes | `MEDIA_STORAGE=s3`, `MEDIA_S3_*`, `AWS_*` or workload identity | provider console | part of H1 | BLOCKED |
| WhatsApp Cloud API (Meta) | customer tickets, requests, ready, rating | yes | `WHATSAPP_*` | Meta App Dashboard and Business Settings (§6) | Meta per-message pricing; payment method on the WABA (B3) | BLOCKED |
| Google Maps JavaScript API | the parking map (optional) | no | `GOOGLE_MAPS_BROWSER_KEY`, `GOOGLE_MAPS_MAP_ID` | Google Cloud console (§7) | billing account and monthly ceiling (M1) | BLOCKED (app works without it) |
| Monitoring and alerting | uptime of `/readyz`, logs | yes | none | provider or external | H5 | BLOCKED |

## 3. Configuration
Every variable, with its default, whether it is required, where to obtain it and whether it reaches a browser, is in
[.env.example](../.env.example). In staging and production they live in the hosting environment or secret store.

- **Set `SALLIMHA_ENV` explicitly** (`staging` or `production`) on every process. Never put a `.env` file on a server:
  the API reads `.env` only when it selects `local`, and a stray one could select it.
- **The API refuses to start** with a clear error naming the variable when: `DJANGO_DEBUG=1`; hosts, https origins,
  `DATABASE_URL` or `TRUSTED_PROXY_COUNT` are missing; `DJANGO_SECRET_KEY` is under 50 characters, `HASH_KEY` under 32,
  a Fernet key is malformed, or any secret is the development value from the source; the simulator, the fake
  transport or the retired `STAFF_CHANNEL=whatsapp` is on; a number is not a whole number; and, in production only,
  when the WhatsApp sender (`WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`) is
  incomplete. An empty value means the documented default.
- **Optional integrations disable themselves explicitly:** without a Maps key the app says "map not configured" and
  written locations still work; staging without the WhatsApp sender starts, and `deploy_check` reports WhatsApp
  BLOCKED.
- **Browser-facing values:** the Maps key is handed to signed-in valets at run time (`/api/maps/config`): changing it
  needs a restart, not a rebuild. `VITE_SALLIMHA_DEV_TOOLS` is build-time and must **never** be set for a production
  build; the image build fails if development tools reach the bundle (`npm run check-bundle`).
- **`SALLIMHA_RELEASE`** is a build argument (CI passes the git revision). `/healthz` reports it.

## 4. Database
1. Create the database (PostgreSQL 18, the tested version) with TLS required.
2. As the provider's admin user, run [infra/postgres/roles.sql](../infra/postgres/roles.sql) once **before** the first
   migration. It creates `sallimha_owner` (migrations), `sallimha_app` (web and worker; insert and read only on the
   audit table, owns nothing) and `sallimha_readonly`, which reads nothing until specific tables or views are granted
   for an approved reporting need (never sessions, accounts or messaging tables). Set passwords in the console or
   with `\password`. Run it with psql, `psql "<admin URL>" -f infra/postgres/roles.sql`, not a web SQL editor: the
   script turns on `ON_ERROR_STOP`, so psql exits non-zero if any step or its closing checks fail. Treat a non-zero
   exit as "not set up".
3. Store two URLs: `postgres://sallimha_owner:…@host:5432/db?sslmode=require` for the release job, and the
   `sallimha_app` one for web and worker. URL options such as `sslmode` reach the driver.
4. After the first `migrate`, run `roles.sql` again (privileges on the tables that now exist), as the admin or with
   the release job's owner URL. Later tables are covered by its default privileges.
5. The audit table also refuses UPDATE, DELETE and TRUNCATE by trigger; only local/test connections may truncate it.

Verified locally on PostgreSQL 18 (scratch database), with the script run by a **non-superuser** admin as a managed
provider's would be: migrate as owner; web, worker and `bootstrap_site` as the app role; the app role refused UPDATE,
DELETE, TRUNCATE and DISABLE TRIGGER on the audit table; the script's own checks pass. Not yet run on a managed database.

## 5. Private storage
- A private bucket: block all public access, versioning **on** (the logical backup relies on it for photos),
  encryption at rest (`MEDIA_S3_SSE=AES256` by default).
- Credentials: the platform's workload identity, or a key limited to that bucket with `s3:PutObject`,
  `s3:GetObject`, `s3:DeleteObject` on `arn:…:bucket/*`.
- Photos are only ever served through the API to signed-in staff. `deploy_check` writes, reads and deletes a test
  object in the bucket.

## 6. WhatsApp Cloud API
Full checklist with Meta's sources: [staging/whatsapp-onboarding.md](staging/whatsapp-onboarding.md). In short:
1. **Owner, Meta Business Manager:** a business portfolio; an app with "Connect with customers through WhatsApp";
   a dedicated staging number (two-step PIN kept by the owner); later business verification, the production number,
   display name approval and a **payment method** on the WABA (approval needed first).
2. **System user** with the app and WABA assigned → permanent token with `whatsapp_business_messaging` and
   `whatsapp_business_management` → `WHATSAPP_ACCESS_TOKEN`. Phone number ID → `WHATSAPP_PHONE_NUMBER_ID`.
   App secret → `WHATSAPP_APP_SECRET`. A random string you choose → `WHATSAPP_VERIFY_TOKEN`.
3. **Webhook:** callback URL `https://<host>/webhooks/whatsapp`, the verify token, subscribe the app to the WABA and
   to the **`messages`** field (messages and delivery statuses). Meta's GET verification must succeed; every POST is
   checked against `X-Hub-Signature-256` (current and previous app secret).
4. **Templates** (Arabic and English, category Utility): the inventory in section C of the onboarding guide. The
   variables must be numbered `{{1}}, {{2}}…` **in the order listed there**; the code sends them in that order
   (`messaging/catalogue.py: TEMPLATE_PARAMS`, kept identical to the guide by a test). Submit them with language
   codes `ar` and `en`, which is what the code sends: confirm on staging.
5. **Delivery status:** sent → delivered → read → failed arrive through the same webhook and update the message;
   a failed customer message raises "A customer message was not delivered" on the ticket.
6. **Staging checks (BLOCKED):** `deploy_check` WhatsApp PASS; a signed test webhook accepted and an unsigned one
   refused (`scripts/smoke-deployed.sh` checks the refusals); the full journey on the test handsets (onboarding A9,
   with the ADR-0014 handover: the valet compares ticket number and plate with the customer's WhatsApp ticket).

## 7. Google Maps (optional)
Steps after the owner approves billing and a monthly ceiling: [staging/google-maps.md](staging/google-maps.md).
Enable only the Maps JavaScript API, cap daily map loads, create a Map ID, and create a **browser key** restricted to
the staff app's `https://<host>/*` and to the Maps JavaScript API. It is a separate key from anything server-side
(the server uses no Google key). Put both values in the secret store and restart.

## 8. First deployment
1. Build the image with `--build-arg SALLIMHA_RELEASE=<git sha>` (CI does this).
2. Database and roles (§4); bucket (§5); secrets in the secret store (§3).
3. Release job: `migrate`, then `roles.sql` again (§4 step 4); a non-zero exit from either stops the release.
4. Start the worker, and web without routing traffic to it yet.
5. `deploy_check` (it fails until the worker's heartbeat is fresh). Staging may use `--allow-blocked` while WhatsApp
   is missing; **production never does**. It also fails while any demo data is present. Route traffic only when it
   passes.
6. **First organisation and admin** (an interactive shell in a web container, with the admin present):
   ```
   python manage.py bootstrap_site --org "…" --venue "…" --hooks 300 --zone "A:المنطقة أ:Zone A" \
       --admin-name "…" --admin-phone +9665XXXXXXXX --operator "your name" --dry-run
   python manage.py bootstrap_site …same options without --dry-run…
   python manage.py admin_access +9665XXXXXXXX --first-admin --reason "first installation, identity checked" \
       --operator "your name"
   ```
   `bootstrap_site` creates no credential and refuses once an organisation exists. `admin_access` prints a one-time
   setup code and the second-factor link, once, in the interactive terminal only
   ([runbooks/admin-access.md](runbooks/admin-access.md)).
7. The admin signs in (setup code, own password, authenticator app), sets the venue's map centre, adds zones if
   needed, adds supervisors and valets from **Team** (each gets a one-time setup code in person), and opens the first
   operation. The opening check lists anything missing (worker, WhatsApp, zones, key hooks).
8. Smoke test (read-only) on the exact release:
   ```
   scripts/smoke-deployed.sh https://<host> --release <git sha> --whatsapp configured
   ```
   Only when it prints `SMOKE PASS` for that release is the deployment complete.

Production starts with **no demo data**: `seed_demo` and `demo_totp` refuse outside local/test, and nothing else
creates demo records. If a database ever came from a local dump, `deploy_check` fails; `manage.py demo_data` lists
the demo organisation and any account that still accepts a published demo password or second factor, and
`--disable-sign-ins --operator "…"` stops them at once. It never deletes (the audit trail is append-only): start
from a fresh database instead.

## 9. Every release
1. CI green (backend, retired-flow suite, web build with the bundle check, contract, browser tests, image build and
   `check --deploy`).
2. Release job (`migrate` as owner, `deploy_check`), then roll web **and** worker to the same image.
3. `scripts/smoke-deployed.sh https://<host> --release <git sha> --whatsapp configured` → `SMOKE PASS`.
4. **Rollback-safe schema:** the previous release must keep working on the newer schema
   ([runbooks/rollback.md](runbooks/rollback.md)). A new NOT NULL column needs a database default (`db_default`).
   Migration `ops 0012` cannot be reversed once valets hold a registration and a job together: roll back by
   restoring a backup, never by `migrate ops 0011`. Never `--fake` a migration.

## 10. Backups, restore, rollback, rotation
- **Backups:** provider point-in-time recovery (RPO target in H4) plus `scripts/backup.sh` (checksummed dump; photos
  rely on bucket versioning). Rehearsed locally with `scripts/rehearse-restore.sh` (all PASS, including both audit
  triggers after restore). The provider-level restore must be rehearsed on staging before go-live: BLOCKED.
- **Restore:** [runbooks/backup-restore.md](runbooks/backup-restore.md). Messages being sent at the restore point come
  back as "Delivery unknown": handle them in **Settings → Advanced → Message delivery**, never by bulk resend.
- **Rollback:** [runbooks/rollback.md](runbooks/rollback.md) and §9.4.
- **Rotation:** [runbooks/secret-rotation.md](runbooks/secret-rotation.md) for every secret, including
  `FIELD_ENCRYPTION_KEY`/`HASH_KEY` (`rotate_keys`), the WhatsApp secrets and the database role passwords. Keep
  retired encryption keys in the secret store as long as backups that need them exist.

## 11. When an integration fails
| Failure | What people see | What to do |
|---|---|---|
| WhatsApp provider down | Operations health "failing"; messages queue for up to 6 h | [runbooks/whatsapp-outage.md](runbooks/whatsapp-outage.md); queued messages go out when it recovers |
| A message permanently failed or its delivery is unknown | Message delivery list in Settings | [runbooks/dead-letter-replay.md](runbooks/dead-letter-replay.md) |
| A customer's incoming message could not be processed | critical alert on their ticket | contact the customer; the technical owner replays it (`manage.py inbox_dead`) |
| Worker stopped or a step keeps failing | `/readyz` 503; Operations health "stopped" or "failing" | worker log names the step; fix and restart |
| Bucket unreachable | photo upload refused with an error; `deploy_check` media FAIL | fix credentials or bucket policy |
| Database failover | brief errors; the worker retries with backoff | nothing; state is durable |
| Maps key refused | "The map could not load"; parking continues with the written location | check the key's website and API restrictions and billing |

## 12. External setup checklist
Every item is **BLOCKED** until done and observed.
- [ ] H1 hosting provider and cost approved; H2 data location decided; H3 domains; H4 RPO and backup retention;
      H5 monitoring and on-call.
- [ ] Managed PostgreSQL 18 with TLS; `roles.sql` applied; two URLs in the secret store.
- [ ] Private bucket with versioning; least-privilege credentials.
- [ ] Every secret generated and stored (§3); `deploy_check` PASS with no `--allow-blocked` (production).
- [ ] Meta: portfolio, app, staging number, system-user token, webhook verified and subscribed to `messages`, seven
      customer templates approved in Arabic and English, test handsets; for production: business verification,
      production number, display name, payment method.
- [ ] Google: billing approved with a ceiling, key restricted, Map ID (optional).
- [ ] First organisation and admin (§8.6); admin second factor enrolled.
- [ ] Real WhatsApp journey on the test handsets (onboarding A9); provider-level restore rehearsal; load test against
      the declared targets (docs/06); rollback rehearsal.
- [ ] `scripts/smoke-deployed.sh` → `SMOKE PASS` on the exact production release.
