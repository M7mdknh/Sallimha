# B12: review additions (code written during this review)

- **Revision reviewed:** the nine new files were read at `1cc9da2`. HEAD moved three times during the review
  (`b1c2add`, `bf58b6d`, then `f364c7b`). Of the 18 files in this batch, only `services/api/sallimha/settings.py`
  changed after that:
  - `b1c2add`: URL query parameters become database `OPTIONS`, and IS_DEV connections set `allow_truncate`. This
    hunk (lines 182-201) was re-read and reviewed.
  - `f364c7b`: `WORKER_HEARTBEAT_STALE_SECONDS` (lines 325-327, B05-06) was read but not assessed; it belongs to B05.
  - Line numbers in this report are those at `f364c7b`.
- **Read first:** CLAUDE.md, docs/engineering-review/README.md, progress.md (the 19 Nov production-readiness
  section), ADR-0012, docs/runbooks/admin-access.md and B06-config-deploy.md, so that open B06 items are not reported
  again.
- **Method:**
  - Every file below was read in full with the Read tool. For the re-review files, `git diff 6914146 -- <path>` was
    read first, then the whole current file.
  - Claims were checked against the code they depend on:
    - in the project: `ops/services/staffdir.py` (`_ensure_user`, `find_by_identifier`, `normalize_identifier`,
      `grant_admin_access`, `deactivate`/`reactivate`), `console/auth_flow.py` sign-in, `console/common.py`
      sessions, `core/audit.py`, `core/locks.py`, `messaging/inbound.py`, `ops/models`, `core/phone.py`,
      `ops/migrations/0013`, tests/e2e/playwright.config.ts, ci.yml, .dockerignore and the Makefile;
    - in the installed libraries: gunicorn 23.0.0 (`glogging.py`, `http/wsgi.py`, `http/message.py`,
      `workers/base.py`, `arbiter.py`, `config.py`) and Django 6.1 `contrib/auth/hashers.py`.
  - Read-only throughout: no tests, builds or servers were run.
  - Secret-like values are cited by file:line only.

## 1. Per-file table

| path | reviewed | findings | assessment |
|---|---|---|---|
| services/api/ops/services/bootstrap.py | yes | B12-03, B12-04 | One transaction, advisory lock in its own namespace, no credential, clean audit summary. The sign-in name is not validated. |
| services/api/ops/management/commands/bootstrap_site.py | yes | B12-03, B12-04 | The dry run rolls back after the real checks. An `IntegrityError` (username taken) escapes as a traceback. |
| services/api/ops/services/demo_data.py | yes | B12-05, B12-04 | Detection is precise and read-only. Disabling is weaker than `deactivate`, and its docstring overstates reversibility. |
| services/api/ops/management/commands/demo_data.py | yes | B12-04 | Report is the default; `--operator` required; prints ids and counts only. Points operators to a document that does not exist. |
| services/api/gunicorn.conf.py | yes | B12-01, B12-09, B12-10 | Query string and referrer are gone, but the decoded path allows CR/LF log injection. `graceful_timeout` is gunicorn's default. |
| scripts/init_local_env.py | yes | B12-04 | O_EXCL create with mode 600; append-only; names only; refuses symlinks. The parse is correct for the current example. |
| services/api/tests/ops/test_bootstrap.py | yes | B12-06, B12-04 | Tests are meaningful. Missing: the lock, `--admin-username`, and a dry run on an installed site. |
| services/api/tests/ops/test_demo_data.py | yes | B12-06 | Tests are meaningful. The second-factor branch is never tested on its own. |
| services/api/tests/staging/test_gunicorn_config.py | yes | B12-06 | Fails for `%(r)s`, `%(q)s`, `%(f)s` and the referer header. No control-character case. |
| services/api/sallimha/settings.py | yes | B12-02, B12-07, B12-08 | Fail-closed checks are sound. Published development values pass the deployed start-up. A `.env` file can select `local`. |
| services/api/core/management/commands/deploy_check.py | yes | B12-02 | The demo-data line is sound. The secrets line misses the development Fernet key and app secret. |
| services/api/ops/management/commands/seed_demo.py | yes | — | Only the `DEMO_ORG_NAME` constant changed; it is kept in step with detection. |
| .env.example | yes | B12-02, B12-04 | Complete: every name the code reads, checked by grep. Line 7 overstates the start-up guard; line 8 names a missing document. |
| Dockerfile | yes | — | `check-bundle` gates the image; `--config` is used (gunicorn would also load `./gunicorn.conf.py` by default). |
| scripts/run-local-backend.sh | yes | B12-08 | Run directly, it takes every `.env` value, including `DATABASE_URL`, before `seed_demo --reset`. `demo.sh` and Playwright set their own `DATABASE_URL`. |
| apps/web/vite.config.ts | yes | — | The `define` flag is true only for `serve` or an explicit shell variable. A `.env` file cannot set it. |
| apps/web/src/Console.tsx | yes | — | The lazy Simulator sits behind a compile-time constant, and the route falls back to OpsHome. |
| apps/web/src/pages/SettingsTabs.tsx | yes | — | The tab is behind the flag and `me.simulator`. The static `dev/strings` import is tree-shaken (claimed in progress.md; not rebuilt here). |

## 2. Findings

### B12-01: Access-log path is percent-decoded, so a request can forge log lines (medium, security/logging)
- **Evidence:**
  - `services/api/gunicorn.conf.py:13` logs `%(U)s`.
  - In gunicorn 23, `glogging.py:306` takes `U` from `environ['PATH_INFO']`, and `http/wsgi.py:191` builds it with
    `util.unquote_to_wsgi_str` (percent-decoded, `util.py:652-653`).
  - `SafeAtoms` (`glogging.py:95-103`) escapes only `"`.
  - The request-line parser (`http/message.py:429-446`) does not reject encoded control characters.
  - The previous format used `%(r)s`, which comes from `RAW_URI` and keeps `%0A` encoded.
- **Scenario:**
  1. An unauthenticated client sends a request target such as
     `/x%0D%0A10.0.0.9%20[19/Nov/2026:…]%20%22POST%20/api/tickets/5/cancel%20HTTP/1.1%22%20200%20…`. The spaces
     arrive as `%20`, because a request target cannot hold raw spaces.
  2. gunicorn writes an access line whatever the response status. In it, `%(U)s` holds the decoded CR/LF, so the
     line splits in two.
  3. The second line reads like a genuine request. Its quotes appear escaped as `\"` (`SafeAtoms`), which makes the
     forgery imperfect but does not prevent the split.
  4. Hosted log pipelines that store one event per line keep the forged event. `%1B` can also inject terminal
     escapes for anyone reading logs in a terminal.
- **Cost:** log integrity during an incident: forged or hidden access lines. The database audit trail is not
  affected. The B06-13 fix introduced this regression.
- **Fix:** keep the path-only format but stop logging decoded bytes. For example, set
  `logger_class = PathOnlyLogger` in gunicorn.conf.py, where `atoms()` sets `atoms["U"]` to the still-encoded
  `environ["RAW_URI"].split("?", 1)[0]`. Alternatively, escape control characters with `unicode_escape`.
- **Test gap:** test_gunicorn_config.py:20-28 uses a clean `PATH_INFO`. Add `RAW_URI="/x%0Aforged"` and
  `PATH_INFO="/x\nforged"`, and assert that the formatted line has no `\n` or `\r`.
- **Confidence:** 85.

### B12-02: Published development key values pass the deployed start-up; the development Fernet key and app secret also pass `deploy_check` (medium, security/config)
- **Evidence:**
  - `settings.py:77-83` `_secret` accepts any non-empty value, including the development default written in
    source.
  - `_at_least` (`settings.py:96-99`) checks length only:
    - The development `DJANGO_SECRET_KEY` default (`settings.py:116`) is 58 characters, so it passes the 50-character
      check. Only `deploy_check.py:40-42` (`startswith("dev-only")`) catches it.
    - The development `FIELD_ENCRYPTION_KEY` default (`settings.py:129`, repeated as "well-formed" in
      tests/test_production_guards.py:10) is a valid 32-byte Fernet key. It passes `_fernet_keys`
      (`settings.py:102-112`), and `deploy_check` never examines `FIELD_ENCRYPTION_KEY`.
    - The development `WHATSAPP_APP_SECRET` default (`settings.py:295`) passes start-up. `deploy_check.py:94-99`
      checks only that it is present.
    - Only the development `HASH_KEY` (17 characters) is refused.
  - `.env.example:7` says the API refuses to start with "a development value", and the `settings.py:3-5` docstring
    says staging and production "refuse to start without real secrets".
- **Scenario:**
  - An operator fills the staging or production secret store from values visible in the repository. The
    development key looks "well-formed", and the test file labels it so.
  - Every phone number is then encrypted with a public key, and both start-up and the release gate pass.
  - With the development app secret, anyone can sign webhook calls that verify.
- **Cost:** encryption at rest silently worthless. Inbound webhook authenticity is lost if the app secret is
  copied. This needs an operator mistake, but nothing stops it, and the documentation says something does.
- **Fix:**
  - In `_secret`, outside local/test, refuse a value equal to `dev_default` with a message naming the variable.
  - Add `FIELD_ENCRYPTION_KEY` (compared against the development key) and `WHATSAPP_APP_SECRET` to `deploy_check`'s
    weak-secrets line.
  - This completes B06-04, which covered malformed keys only.
- **Test gap:** test_production_guards.py has no "development value outside dev" case for any of the four secrets.
- **Confidence:** 90.

### B12-03: `bootstrap_site --admin-username` is stored unvalidated; a phone-shaped name makes the first admin unreachable, with no re-run (medium, correctness/input validation)
- **Evidence:**
  - `bootstrap.py:82` stores `(admin_username or "").strip()[:150]` as given, and `_ensure_user`
    (`staffdir.py:60`) saves it verbatim.
  - Every lookup normalises first:
    - `find_by_identifier` (`staffdir.py:133-135`) applies `normalize_identifier` (`staffdir.py:124-130`, which
      turns any parseable number into E.164) and then `username__iexact`.
    - Sign-in (`console/auth_flow.py:118,140`) normalises and then `authenticate` matches exactly.
  - `bootstrap_site.py:68-72` prints `admin_access {sign_in} --first-admin` with the raw name.
  - A second run is refused (`bootstrap.py:96-97`).
- **Scenario:**
  1. The operator passes `--admin-username 0551230001`: the admin's own number in local format, a natural reading of
     "Sign-in name if not the mobile number".
  2. The username is stored as `0551230001`.
  3. The printed `admin_access 0551230001 --first-admin` normalises to `+966551230001`, finds nothing, and refuses
     ("no staff account signs in as …"). Typing the E.164 number also finds nothing. Sign-in can never match.
  4. `bootstrap_site` now refuses because an organisation exists.
  5. No tool reaches the account. Recovery means editing the database by hand, or dropping and recreating it.
     `flush` is now refused on deployed connections by the audit TRUNCATE trigger
     (core/migrations/0008_audit_no_truncate.py:13-22; settings set `allow_truncate` only when IS_DEV).
- **Related input gaps:**
  - A name that an existing auth user already holds raises a raw `IntegrityError` traceback. The command catches only
    `DomainError` at `bootstrap_site.py:66`. The transaction rolls back, so nothing is left half-created.
  - Whitespace inside the name makes the printed next step mis-parse.
  - Names over 150 characters are truncated silently instead of refused.
  - `pickup_ar` and `pickup_en` are also truncated silently at 120 (`bootstrap.py:84`), unlike every other field,
    which is refused when too long.
- **Cost:** first installation dead-ends. This is bounded, because nothing else is in the database yet, but it
  needs a destructive database action at the provider.
- **Fix:** in `make_plan`:
  - Refuse an `admin_username` that `normalize_identifier` would change (it parses as a phone number), or store the
    normalised form.
  - Refuse whitespace or characters outside Django's username validator, and lengths over 150.
  - Refuse a name an auth user already has (`username__iexact`). This also turns the dry run's traceback into a
    named refusal.
- **Test gap:** test_bootstrap.py never passes `admin_username`.
- **Confidence:** 85.

### B12-04: The setup document these commands send operators to does not exist; two operator documents still say the bootstrap is "to be written" (low, docs)
- **Evidence:**
  - `docs/PRODUCTION_SETUP.md` is absent. It is referenced at:
    - bootstrap.py:1 and bootstrap_site.py:1;
    - ops/services/demo_data.py:1 and :9;
    - ops/management/commands/demo_data.py:1, and in its operator-facing output at :37-38;
    - scripts/init_local_env.py:11 and .env.example:8;
    - test_bootstrap.py:2 and core/migrations/0008_audit_no_truncate.py:6.
  - docs/staging-inputs.md:47 says "bootstrap steps to be written with the hosting choice".
  - docs/runbooks/admin-access.md:57 sends the first admin to "the staging bootstrap steps (docs/staging-inputs.md)".
    Neither names `manage.py bootstrap_site`.
- **Scenario:** an operator follows `demo_data`'s printed advice ("start from a fresh database
  (docs/PRODUCTION_SETUP.md)") and finds nothing. The first-admin runbook does not mention the command that now
  exists.
- **Cost:** the first installation and the demo-data clean-up have no written procedure. This is a production
  readiness gap in documentation, not in code.
- **Fix:** write docs/PRODUCTION_SETUP.md (fresh database → migrate → `deploy_check` → `bootstrap_site --dry-run` →
  `bootstrap_site` → `admin_access --first-admin` → Settings). Point staging-inputs.md:47 and admin-access.md:57 at
  it.
- **Test gap:** none (documentation).
- **Confidence:** 95.

### B12-05: `disable_demo_sign_ins` is weaker than `deactivate`, and its docstring overstates reversibility (low, consistency/docs)
- **Evidence:** `ops/services/demo_data.py:59-74` sets `enabled=False`, makes the password unusable, clears the
  factor and bumps `session_epoch`. Compared with `staffdir.deactivate` (`staffdir.py:195-218`):
  - it does not set the auth user's `is_active=False`;
  - it does not revoke pending `AccountSetup` codes;
  - it raises no `custody_exception` alert for a demo valet holding a live task;
  - it does not re-check the account after taking the row lock: detection runs at :64, unlocked, before the per-row
    `select_for_update` at :65.

  The module docstring (`demo_data.py:9-10`) says the change "is reversible only by the controlled admin procedure".
  But `grant_admin_access` refuses a disabled target (`staffdir.py:276-277`, `staff_disabled`), and after the call
  the demo organisation has no enabled admin who could `reactivate` anyone in the app.
- **Scenario:** a restored dump in which the local demo had issued a setup code. The code stays live in the table.
  It cannot be used while `enabled=False` (`complete_setup` checks `staff.enabled`, `staffdir.py:142`), so the
  practical risk is small. The docstring would mislead whoever tries to undo the change.
- **Cost:** low. These are demo accounts, and sign-in and sessions both check `staff.enabled`
  (`auth_flow.py:142`, `common.py:36`).
- **Fix:**
  - Revoke pending setup codes and set `is_active=False` in the same transaction.
  - Re-run the password and factor check on the locked row before changing it.
  - Correct the docstring: "not reversible with the tooling; demo accounts are meant to stay off".
- **Test gap:** `test_disabling_demo_sign_ins_touches_only_demo_accounts` does not assert `session_epoch`,
  `is_active` or setup-code revocation.
- **Confidence:** 80.

### B12-06: Tests would stay green if several of the guarantees they name were removed (low, tests)
- **Evidence and cases:**
  - **Demo second factor.** `find_demo_records` ORs the password check with `_demo_factor` (`demo_data.py:54`). The
    only seeded account with a factor (admin) also keeps the demo password, and
    `test_a_renamed_demo_account_with_a_changed_password_is_not_reported` (test_demo_data.py:43-51) blanks the
    factor together with the password. So deleting `or _demo_factor(staff)` leaves every test green. Missing case:
    change the demo admin's password, keep the factor, and expect it to be reported.
  - **Advisory lock.** Deleting `pg_advisory_xact_lock` at bootstrap.py:94-95 leaves every test green. The tests
    are sequential (test_bootstrap.py:61-66). Missing case: two transactional runs in threads (like the existing
    concurrency suites), with exactly one organisation afterwards.
  - **Dry run on an installed site.** `--dry-run` against an existing organisation must still refuse
    (bootstrap_site.py:62 claims this). It is not tested.
  - **`--admin-username`:** untested (B12-03).
  - **Access log:** no control-character case (B12-01).
  - **Graceful shutdown.** `test_shutdown_lets_requests_finish_and_the_server_logs_to_stdout` asserts
    `graceful_timeout >= timeout`. That holds for gunicorn's defaults too (both are 30), so it tests the file, not
    a behaviour (B12-10).
- **Scenario:** a later refactor drops the second-factor check, or the advisory-lock line. CI stays green, and a
  restored dump with a live demo second factor (or two simultaneous bootstrap runs) is no longer caught.
- **Cost:** future regressions in demo-sign-in detection or bootstrap serialisation would ship unnoticed.
- **Fix:** add the cases above. The lock test needs `transaction=True`.
- **Test gap:** this finding is the test gap.
- **Confidence:** 85.

### B12-07: The local `.env` can select `SALLIMHA_ENV=local` itself, which reopens the silent fallback the settings comment says was removed (low, config)
- **Evidence:**
  - `settings.py:41-45` reads `REPO_ROOT/.env` in every environment (pytest excepted).
  - The file is applied when either the real environment or the file says `local`:
    `(os.environ.get("SALLIMHA_ENV") or _LOCAL_FILE.get("SALLIMHA_ENV")) == "local"`.
  - `settings.py:47-49` says an unset value "used to fall back to local, which would quietly enable the simulator,
    the fake transport and the development secrets on a misconfigured server".
  - The `.env` that `init_local_env.py` creates contains `SALLIMHA_ENV=local` (.env.example:20).
  - `_read_env_file` catches only `OSError` (`settings.py:21-24`). A `.env` that is not UTF-8 raises
    `UnicodeDecodeError` at import in any environment. A UTF-8 BOM before a first-line `SALLIMHA_ENV` is not
    stripped, though the example starts with a comment.
- **Scenario:** a non-container deployment, such as a VM running from a checkout, where `scripts/init_local_env.py`
  was once run and the service unit lacks `SALLIMHA_ENV`. The server starts as `local`: `DEBUG=1`, the simulator,
  the fake transport and the development keys. Before this change it refused to start.
- **Mitigations (why this is uncertain):**
  - In the image `REPO_ROOT` is `/` (`BASE_DIR` is `/app/api`). `/.env` is neither copied (.dockerignore:2) nor
    writable by uid 10001.
  - `deploy_check`'s `environment` line FAILs for `local` (deploy_check.py:35-36), so the release gate catches it.
  - ADR-0004 deploys the image.
- **Cost:** low with the image; a public debug server otherwise.
- **Deliberate:** the behaviour is intended. test_production_guards.py:110-116 pins it: a file that says `local` is
  applied when the real environment is silent. So this is a trade-off to confirm, not an oversight.
- **Fix (trade-off):** apply the file only when the real environment says `SALLIMHA_ENV=local`. The Makefile and
  run-local-backend.sh already export it, so developers lose nothing. Alternatively, keep the current behaviour and
  refuse when the file selects `local` while `TRUSTED_PROXY_COUNT` or hosts look deployed. Read with
  `encoding="utf-8-sig"` and treat `UnicodeDecodeError` like `OSError`.
- **Test gap:** no test covers a non-UTF-8 `.env` or a BOM.
- **Confidence:** 70. Uncertain: it depends on deployment practice.

### B12-08: `scripts/run-local-backend.sh`, run directly, flushes whatever database `.env` names, and IS_DEV connections may truncate the audit table (low, developer safety)
- **Evidence:**
  - `scripts/run-local-backend.sh:6-11` runs `seed_demo --reset` (a full `flush`) as `SALLIMHA_ENV=local`.
  - The settings loader (`settings.py:43-45`) now supplies `DATABASE_URL` from `.env` unless the shell already sets
    it. The removed lines and comment said that only the two Maps names were read.
  - `make demo` and `make demo-clean` are not affected. `scripts/demo.sh:11` exports a local `DATABASE_URL` first.
    Playwright also passes its own (playwright.config.ts:27). The exposure is a direct run of the script, or any
    caller that does not set `DATABASE_URL`.
  - Since `b1c2add`, every IS_DEV connection sets `sallimha.allow_truncate=on` (`settings.py:188-190`). So the audit
    TRUNCATE trigger (core/migrations/0008_audit_no_truncate.py:13-22) does not protect a remote database reached
    from a local process.
  - `seed_demo` guards only on `IS_DEV` (`seed_demo.py:49-50`), never on the database host.
- **Scenario:** a developer puts a shared or staging `DATABASE_URL` into `.env` to run a one-off command, then runs
  `scripts/run-local-backend.sh` directly. Every table in that database is emptied, the audit trail included.
- **Cost:** data loss on a non-local database. This needs a developer mistake, but the guard that would have caught
  it is switched off by the same environment flag.
- **Fix:** have `seed_demo --reset` refuse unless the database host is loopback, or require an explicit
  `--i-know-this-is-not-local`. Optionally, set `allow_truncate` only for loopback hosts.
- **Test gap:** none of the tests cover the reset target.
- **Confidence:** 50. Uncertain: it depends on developer behaviour; the code path is certain.

### B12-09: The gunicorn error log can still carry a query string (low, logging)
- **Evidence:**
  - `gunicorn.conf.py:10` `errorlog = "-"` bypasses Django's masking filter, as the access log does.
  - In gunicorn 23, `workers/base.py:262-263` logs `"Error handling request %s", req.uri`, the full URI with query,
    for any exception that escapes the WSGI application.
  - `:259-260` logs `str(exc)` for `InvalidRequestLine` and similar errors. That text includes the raw request line.
- **Scenario:** an exception escaping Django's handler while it serves `GET /webhooks/whatsapp?hub.verify_token=…`
  (for example, an error in a `request_started` receiver or while iterating the response) writes the token to
  stderr unmasked.
- **Cost:** low. Django turns view and middleware exceptions into 500 responses before gunicorn sees them, so this
  path is rare.
- **Fix:** the same custom `logger_class` as B12-01 can override `exception()`/`error()` to strip `?…` from
  messages. Alternatively, document the residual risk next to B06-13.
- **Test gap:** test_gunicorn_config.py covers the access format only, not error-log messages.
- **Confidence:** 60. Uncertain: how often this path occurs.

### B12-10: `graceful_timeout = 30` is gunicorn 23's default; the effective bound is the platform's stop grace period (low, ops)
- **Evidence:**
  - gunicorn `config.py:801-808` sets the `GracefulTimeout` default to 30, so `gunicorn.conf.py:8` changes nothing.
  - `arbiter.py:372-397` sends SIGTERM and SIGKILLs after `graceful_timeout`, as the comment at
    `gunicorn.conf.py:6-7` says.
  - The platform kills earlier if its own grace period is shorter. Docker's default `stop` timeout is 10 s.
- **Scenario:** on a deploy, a request running longer than the platform's grace period is SIGKILLed despite the
  comment's "up to this long". Each command is one transaction (ATOMIC per service call), so nothing is
  half-applied. This was B06-12 "acceptable".
- **Cost:** low. A cut-off request is rolled back. The cost is a misleading comment and progress entry ("sets
  graceful_timeout") that suggests a behaviour change.
- **Fix:** record the platform's stop or termination grace period (≥ 35 s) in the deployment runbook, or lower
  `graceful_timeout` to match it.
- **Test gap:** `test_shutdown_lets_requests_finish_and_the_server_logs_to_stdout` passes with gunicorn's defaults
  (B12-06). The platform's grace period cannot be tested in this repository.
- **Confidence:** 80.

## 3. Verified correct

**Bootstrap**
- **No usable credential:**
  - The password is unusable (`_ensure_user`, `staffdir.py:61`).
  - No `mfa_secret_enc` and no `AccountSetup` are created.
  - `admin_access --first-admin` is the only way in. It refuses while another enabled admin exists
    (`staffdir.py:278-282`), and refuses a non-interactive terminal unless overridden.
- **No second unapproved admin:**
  - `Organization.objects.exists()` is checked after the lock, so a second run is refused, dry run included.
  - Only one Staff row is created.
- **No partial site:**
  - Everything is in one transaction.
  - `make_plan` checks every input (time zone, hooks 1..5000, phone through `parse_phone`, zone syntax and
    uniqueness, lengths that match the model's `max_length`: org and venue 120, admin name 120, key board 80, zone
    labels 80) before anything is written.
- **Advisory lock:**
  - `(4244, 0)` uses the two-int key space. It is distinct from events `(4242, event_id)` (`core/locks.py:3,11`) and
    the inbox `(4243, 0)` (`messaging/inbound.py:16`). Key-space overlap with one-bigint locks is impossible by
    PostgreSQL design.
  - It is held until the outer transaction ends: savepoint rollback does not release xact locks.
  - The isolation level is PostgreSQL's default READ COMMITTED (no isolation option in settings), so the waiting run
    sees the winner's committed organisation.
- **Dry run:**
  - It writes no rows: the outer `atomic` is rolled back by `_DryRun`, and the audit row is in the same transaction
    (`core/audit.py`, a plain `create`).
  - It has no external side effects: there are no signals, `on_commit` hooks or outbox writes on these models (grep
    found none).
  - Sequences are consumed (organisation, venue, staff, auth_user and audit ids skip numbers). Nothing in the code
    needs gapless ids. Ticket numbers use `Event.display_seq`, not sequences, and no code assumes organisation id 1.
- **Audit summary:** operator name, venue id, admin staff id, hooks and zone codes. No phone or name; the test
  asserts the phone is absent.
- **Zone rule** matches Settings (`console/views_admin.py:280-285`): uppercase, `[A-Z0-9]{1,6}`, both labels
  required.
- **Car catalogue on a fresh database:** loaded by migration 0013 (`ops/migrations/0013_vehicle_catalogue.py:74`).
  `seed_demo` calls `ensure_catalogue()` only because `flush` empties it. A bootstrapped site can register cars.
- **Operating configuration:** created lazily (`ops/services/config.py:22`, `get_or_create`).
- **Time-zone validation** relies on the system tz database, as runtime `ZoneInfo` use already does
  (`ops/services/localtime.py:11`, `reports.py:108`). It was not verified inside the image (no build).

**Demo data**
- **Detection:**
  - The demo organisation is matched by exact name.
  - Accounts are matched only for the published usernames, and only when the published password or factor still
    works.
  - A real person signing in as "admin" with their own password is not reported. Auth users without Staff cannot
    sign in (`auth_flow.py:142`), so excluding them is correct.
- **Read-only:**
  - `find_demo_records` uses `hashers.check_password` without a setter. Django 6.1 `hashers.py:75-86` calls the
    setter only when one is passed. `User.check_password` (`base_user.py:97-109`) would save a re-hash.
  - `decrypt_text` has no side effects.
- **Disabling:**
  - It runs in one transaction with row locks (`of=("self",)`).
  - It ends sessions: `session_staff` checks `enabled` and the epoch.
  - Each account gets an audit row, with only the operator in the summary.
  - It touches only accounts that detection returned.
- **`deploy_check` demo-data line:** an exception is reported as FAIL. The detail gives counts only.

**Settings (fail-closed checks and the `.env` loader)**
- **Outside local/test:** DEBUG is refused. Hosts and origins are required, and origins must be https.
  `DATABASE_URL` is required. Fernet keys are format-checked. `HASH_KEY` must be ≥ 32. An unknown transport is
  refused. `STAFF_CHANNEL=whatsapp` is refused (decision V1). An empty proxy count is refused. Production requires
  the sender.
- **Empty values:** an empty value means the default (`_env`, `_whole`, `_directory`). Relative directories resolve
  against `REPO_ROOT`. `MEDIA_S3_SSE` is the documented exception (empty means no header), and .env.example:70
  ships `AES256`.
- **`.env` loader parsing:**
  - Handles comments, blank lines, `export`, spaces around `=`, matching quotes, CRLF (`splitlines` + `strip`) and
    `=` inside values.
  - Precedence is `setdefault`, so real variables win, an empty real variable included.
  - It is never applied under pytest. Every test subprocess sets `SALLIMHA_ENV` to `test` or `staging`, or points
    `SALLIMHA_ENV_FILE` at `/dev/null`.
  - Playwright runs with `SALLIMHA_ENV=test` (playwright.config.ts:27), so it is unaffected.
  - Inline `# comments` after a value are not supported (full-line comments only). The example has none.
- **`b1c2add`:** `?sslmode=require` (.env.example:40) now reaches psycopg. At `1cc9da2` the query string was
  silently dropped; that was found here and fixed in `b1c2add` during the review. An unknown query key should be
  refused by libpq at connect ("invalid connection option"), which would FAIL `deploy_check`'s database line. That
  is libpq behaviour; it was not exercised here.
- **Every name the code reads** is listed in .env.example, checked by grep. AWS_* (boto3), SALLIMHA_API_ORIGIN and
  VITE_SALLIMHA_DEV_TOOLS (Vite) are documented as such.

**Gunicorn**
- The access log no longer contains the query string, `RAW_URI`, the referrer or any request header.
- `%(h)s` is `REMOTE_ADDR`, which is the proxy's address behind a proxy; `X-Forwarded-For` is not logged, so
  nothing leaks.
- The user-agent cannot carry CR/LF: gunicorn rejects header values containing NUL, CR or LF
  (`http/message.py:30,129-130`).
- SIGTERM is graceful in gunicorn 23 (`arbiter.py:372-397`; sync workers finish the current request).
- The image's working directory holds `gunicorn.conf.py`, and gunicorn's default `config` is `./gunicorn.conf.py`
  (`config.py:550-556`). So the image keeps the safe format even if `--config` were dropped from the `CMD`.

**`init_local_env.py`**
- It never overwrites:
  - Creation is `O_CREAT|O_EXCL` with mode 0600.
  - An existing file is only appended to, with names it lacks; a set or commented name counts as present.
  - Running it again is a no-op.
  - Symlinks, dangling ones included, are refused.
  - `--check` writes nothing.
- It prints names and counts only.
- The parse of the current .env.example was checked line by line:
  - Explanatory comments (`# [required] …`, the legend, lowercase prose) never match the name pattern.
  - Section rules reset the comment buffer.
  - Commented-out names (`# SALLIMHA_ENV_FILE=`, `# VITE_SALLIMHA_DEV_TOOLS=`) are carried over as comments.

**Development tools out of production**
- The `__SALLIMHA_DEV_TOOLS__` define is true only for `vite serve` or `VITE_SALLIMHA_DEV_TOOLS=1` in the shell.
- The config reads `process.env` before Vite loads any `.env`, and the root `.env` lies outside `apps/web`, so a
  file cannot turn it on.
- The image build has no ARG or ENV for it, and its build context excludes `apps/web/dist`.
- The Simulator page is the only importer of `dev/api.ts`. The page sits behind the constant and lazy-loads, and
  `/dev/simulator` falls through to OpsHome.
- The server refuses `/api/dev/sim/*` outside local/test anyway (SIMULATOR_ENABLED guard).
- `check-bundle` markers include ASCII strings (`/api/dev/sim`, `/dev/simulator`, `simOutage`, "WhatsApp
  simulator"), so they still match if the minifier escaped the Arabic marker.
- **Not independently verified:** that a production build actually omits the Simulator chunk. Builds were out of
  scope, and the `apps/web/dist` on disk is a development build (it contains `Simulator-*.js`). The claim rests on
  progress.md and CI (`ci.yml` web job: `npm run build` then `npm run check-bundle`).

**Unchanged in substance**
- `seed_demo.py`: only `DEMO_ORG_NAME` changed.
- `Dockerfile`: `check-bundle` and gunicorn `--config`; non-root; no secrets.
- `Console.tsx`, `SettingsTabs.tsx`: copy moved to `dev/strings.ts`; labels now resolved strings (type-safe).
