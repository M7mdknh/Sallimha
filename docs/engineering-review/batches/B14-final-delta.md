# B14: final delta review of the production changes made after B13

- **Revision reviewed:** `3d101ef` (HEAD on `review/engineering-2026-11-19`, from `git rev-parse --short HEAD`).
- **Diff range:** `git diff ba4f80b..3d101ef -- services/api apps/web/src scripts infra Dockerfile`. Excluded:
  - tests (`services/api/tests`, `tests/e2e`);
  - the generated `contracts/openapi.yaml` and `apps/web/src/api/schema.ts`.

  Eight production files changed, and no `Dockerfile` change is in the range.
- **Commits in the range:** `9ef4c6d` (AT-38 isolation), `6c099e7` (roles.sql, B13-01), `36f8fb8` (B13-02, B13-04),
  `018d98e` (B13-05, B13-07), and `3d101ef` (B13-03, B13-06). `a7295da`, `212f03e` and `3add4f7` change no file in the
  reviewed production paths; `git show --stat` limited to those paths shows only tests.
- **Working tree:** `git status --short` is empty for the reviewed paths, so the files read are the `3d101ef` text,
  and every line number below refers to it.
- **Reviewer:** fresh final delta reviewer. Read-only: no tests, builds, servers or installs were run, and only
  read-only git was used. The only file written is this report.
- **Method:**
  - Read each diff, then each touched file in full.
  - Read the callers and collaborators each change depends on:
    - `messaging/transport.py` `build_cloud_request` and the simulated transport;
    - `messaging/hooks.py`, `ops/services/relevance.py` and `messaging/status.py`;
    - `replay` and `resend_ticket`, and every enqueue site of `ticket` or `code`;
    - `messaging/flows/guest.py` (select-ticket buttons) and `ops/services/handover.py` (code check);
    - `console/common.py` (`domain_response`, `idempotent_post`, the `Http404` sites);
    - `core/worker.py`;
    - `usePoll.ts`, `App.tsx`, `useWork.ts` and the `instanceof ApiError` call sites;
    - `vite.config.ts` and the installed Vite 8.3.8 default build target;
    - `core/views_console.py` and `sallimha/urls.py` (how a missing `/assets/` file is answered);
    - `core/views_health.py`;
    - `docs/PRODUCTION_SETUP.md` §4 and §8.
  - Checked the chunk crawl against the local `apps/web/dist`, which is a development-tools build.
  - Read the `threading` source of the project's interpreter (`services/api/.venv/bin/python -I`, Python 3.14.4)
    with `inspect`. This only read code; nothing of the project was run.
  - Checked PostgreSQL behaviour against the PostgreSQL 18 documentation through Context7: GRANT on roles,
    Role Attributes, `createrole_self_grant`, and psql exit status and `ON_ERROR_STOP`.
  - Checked each fix against its B13 finding (`B13-review-additions-2.md`) and `findings.md`.

## 1. Per-file table

| path | reviewed | findings | assessment |
|---|---|---|---|
| services/api/messaging/catalogue.py | yes | B14-04 | `isolate_identifiers` is correct, applied once per render, and keeps the keys, so template order is unaffected. Button titles are not isolated. |
| services/api/messaging/outbox.py | yes | B14-04 | Button titles rendered at line 115 are not isolated. Isolation is applied in `render()` to a copy of the stored params and never persisted. Every `_finish` call passes its claim. The fence cannot leave a row in SENDING, and the late-SENT path still works for the same claim. |
| services/api/console/exceptions.py | yes | — | A 404 is now `not_found`, and no other status is re-coded. |
| services/api/core/management/commands/run_worker.py | yes | — | The handler no longer touches `STOP`'s lock. Starting a thread from the handler is safe: in the project's Python 3.14.4 (`services/api/.venv`), `threading._active_limbo_lock` is an `RLock()`, and `_bootstrap_inner` sets `_started` before it takes that lock. |
| infra/postgres/roles.sql | yes | B14-02, B14-03 | Correct for a non-superuser CREATEROLE admin and for a superuser (PostgreSQL 16+, documentation-confirmed, not run here). It is idempotent. The checks evaluate correctly, but they do not fail a default psql run, and line 39 errors when the script runs as the owner. |
| infra/staging/README.md | yes | — | The `/readyz` description matches `views_health.py`: a 60 s heartbeat and `failing_steps`. |
| scripts/smoke-deployed.sh | yes | B14-01 | The crawl terminates, and a missing chunk fails. A crawl that reads no chunk still passes. |
| apps/web/src/api/client.ts | yes | — | The timeout applies to GET only. A timeout maps to `ApiError(0, "offline")`, and nothing else changed. |

## 2. Findings

Four findings, all low. Nothing is critical, high or medium.

### B14-01: the bundle check still prints PASS when the crawl reads no chunk at all (low, deployment verification)

- **Evidence:**
  - `scripts/smoke-deployed.sh:82-92`: `chunks` counts the fetched chunks, and line 92 prints
    `PASS no development tools in the bundle (entry and $chunks chunks)` whatever `chunks` is.
  - The crawl finds chunks only through the string `assets/<name>.js` (line 84). In the current build those strings
    come from Vite's preload dependency lists. In `apps/web/dist`, the entry lists `assets/Console-…js`, and Console
    lists `assets/Simulator-…js`.
  - The dynamic imports themselves are relative (`./Console-…js`) and do not match.
  - B13-03's fix asked: "Make the step fail if no lazy chunk was examined." That part was not done.
- **Scenario:** a later build setting stops the entry from naming chunks as `assets/…`, for example
  `build.modulePreload: false`, a different `base`, or a Vite change to the preload helper. The crawl then fetches
  nothing, and a development-tools image prints `PASS no development tools in the bundle (entry and 0 chunks)`. This
  is the false assurance B13-03 described. Not run.
- **Cost:** a release record that says the bundle was checked when no lazy chunk was read. The real guards remain:
  `npm run check-bundle` in CI and the image build, and the server-side 404 on `/api/dev/sim/*` (step 6).
- **Fix:** after the loop, add
  `[ "$chunks" -gt 0 ] || fail "no lazy chunk found from the entry; the bundle check read nothing"`. The app always has
  lazy chunks (`App.tsx:10-11`).

  Optionally, pre-seed `seen` with the entry's own name (`${entry#/}`). Today the entry is fetched a second time and
  counted as a chunk, because Console and PlateField name it. This is cosmetic.
- **Confidence:** 90 that the guard is missing; the likelihood of a zero-chunk crawl today is low.

### B14-02: roles.sql's closing checks print an error but do not fail the run, because psql continues and exits 0 by default (low, deployment / database roles)

- **Evidence:**
  - `infra/postgres/roles.sql:14` says the script "ends with checks that raise an error if the result is not as
    intended". The checks at `roles.sql:73-91` use `RAISE EXCEPTION`.
  - PostgreSQL 18 psql documentation: "By default, command processing continues after an error". psql returns 3 only
    "if an error occurred in a script and the variable `ON_ERROR_STOP` was set"; otherwise it returns 0.
  - Neither the script nor `docs/PRODUCTION_SETUP.md:66-79,119` sets or mentions `ON_ERROR_STOP`. The only use in the
    repository is `scripts/rehearse-restore.sh:9`. B13-01's fix asked for it to be documented.
- **Scenario:** the script runs from a release job or a wrapper script with plain `psql -f roles.sql`. A failure
  earlier in the script shows up only as ERROR lines in the log. Possible failures:
  - the admin lacks ADMIN on the roles, so line 39 fails, `SET ROLE` fails, and every grant after it fails;
  - tables are owned by another role.

  The checks then raise, and psql still exits 0, so the job continues and the deployment proceeds without the app
  privileges or with UPDATE on the audit table. Not run.
- **Cost:** the safeguard B13-01 added protects only an operator who reads the output. A missing privilege surfaces
  later as "permission denied" in web and worker. A missing audit REVOKE stays silent, because the triggers still
  refuse changes.
- **Fix:** make `\set ON_ERROR_STOP on` the script's first line (a psql meta-command, so it travels with the file).
  Also document `psql -v ON_ERROR_STOP=1 -f infra/postgres/roles.sql` in PRODUCTION_SETUP §4. Apply B14-03's guard
  together with this, or a run as the owner then stops at line 39.
- **Confidence:** 90 in the mechanism (documented psql behaviour); its effect depends on how the script is run.

### B14-03: roles.sql now errors at line 39 when run as `sallimha_owner`, which PRODUCTION_SETUP §8 step 3 invites (low, deployment / database roles)

- **Evidence:**
  - `infra/postgres/roles.sql:39`: `GRANT sallimha_owner TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;`.
  - PostgreSQL 18 GRANT documentation: "A role is not considered to hold `WITH ADMIN OPTION` on itself." Only a
    superuser or a role with ADMIN OPTION may grant membership, so the statement is refused when run as
    `sallimha_owner`. PostgreSQL also refuses membership loops, including a role in itself; that part is from
    knowledge of the source, not run.
  - `docs/PRODUCTION_SETUP.md:119` (§8 step 3): "Release job: `migrate`, then `roles.sql` again." The release job holds
    only the owner URL (`PRODUCTION_SETUP.md:71`, `infra/staging/README.md:9` "owner database role").
  - Elsewhere the docs say to run it as the provider's admin: `roles.sql:11`, `PRODUCTION_SETUP.md:66,73`.
  - By reading only, not run: before `6c099e7`, a run as the owner would have produced only warnings (no privileges
    granted on the database or schema, because the owner is neither their owner nor holds grant option), and the rest
    applied. Now it raises an ERROR.
- **Scenario:** an operator scripts §8 step 3 into the release job, which connects as `sallimha_owner`. Not run; the
  outcomes below are by reading.
  - With `ON_ERROR_STOP` (the B14-02 fix), the job stops at line 39 with a permission error on granting the role.
  - Without it, an ERROR appears in the log. The rest still applies, because `SET ROLE` to oneself is allowed, so the
    run succeeds apart from that error.
- **Cost:** either a release job that fails on a confusing grant error, or an ERROR line in every release log that
  teaches people to ignore errors from this script. No privilege is lost.
- **Fix:** make line 39 conditional, so all three callers (admin, superuser, owner) pass:

  ```sql
  DO $$ BEGIN
      IF current_user <> 'sallimha_owner' THEN
          GRANT sallimha_owner TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;
      END IF;
  END $$;
  ```

  The admin and a superuser still grant, as today, and the owner skips a grant it does not need.
  - An alternative is `IF NOT pg_has_role(current_user, 'sallimha_owner', 'SET')`, which would also skip a
    superuser's redundant grant. Its result for a superuser and for the role itself was not checked in this review.
  - Also reword §8 step 3 as "then, as the provider's admin, `roles.sql` again", to match §4 and the staging README.
  - Re-run the non-superuser verification after the change.
- **Confidence:** 85 in the mechanism, which is documentation-confirmed and was not run. Whether anyone runs it as the
  owner depends on reading §8 step 3 literally.

### B14-04: ticket numbers in the guest's "choose your ticket" button titles are not isolated (low, AT-38 completeness)

- **Evidence:**
  - `messaging/flows/guest.py:114-116` builds buttons `(payload, "select_ticket", {"ticket": "#012"})`.
  - `messaging/outbox.py:115` renders their titles with `button_title(b[1], row.language, b[2])`, and
    `catalogue.py:312-314` formats `BUTTONS["select_ticket"]` (`"تذكرة {ticket}"`, `catalogue.py:283`) with the raw
    value.
  - `isolate_identifiers` is applied only to `params` (`outbox.py:108`). The commit's claim, "Ticket numbers and codes
    in customer messages are isolated", and AT-38 ("Every guest message … identifiers isolated LTR",
    `docs/06_Test_and_Release_Plan.md:51`) therefore do not cover these titles.
  - The AT-38 test checks the body and the template parameters only.
- **Scenario:** a guest with two active tickets sends "اطلب سيارتي" and receives up to three buttons titled
  "تذكرة #012". For a plain `#NNN` the Unicode bidi algorithm already keeps `#012` together (ET next to EN resolves to
  EN), so a visible difference is unlikely today. It would matter if the ticket format ever gains letters or
  separators.
- **Cost:** a gap between the requirement and its stated coverage, with no visible effect for the current `#NNN`
  format.
- **Fix:** isolate `key_params` the same way in `render()`, keeping the guard for buttons without them:
  `button_title(b[1], row.language, isolate_identifiers(b[2]) if len(b) > 2 and b[2] else None)`.
  - An unguarded `isolate_identifiers(b[2])` would raise on every plain button, sending those rows down the pre-send
    retry path to DEAD.
  - The titles stay within the 20-character limit: 12 characters in Arabic, 13 in English.
  - Add a button case to the AT-38 test.
  - Include button titles in the staging check of how WhatsApp clients show the isolate characters.
- **Confidence:** 80; the impact is cosmetic.

## 3. Verified correct

**Identifier isolation (`catalogue.py`, `outbox.py`)**

- **Applied exactly once:**
  - `render()` builds `params` from `dict(row.params)` plus the decrypted code, then isolates a new dict. Nothing
    writes it back to `row.params`.
  - Each claim renders again from the stored raw params, so retries, operator replays (`replay` only changes status
    and timing) and `resend_ticket` (a new row built from raw values) never double the marks.
  - The simulated transport stores only the rendered text.
- **Template parameters:** `build_cloud_request` takes the variables in `TEMPLATE_PARAMS` order by name from
  `payload.params`, and `isolate_identifiers` keeps every key. Order and the missing-variable check are unchanged.
  `guest.ticket`, `guest.parked`, `guest.withdrawn` and `guest.cancelled` (`ticket`), `guest.car_ready`
  (`pickup_point`, `ticket`) and `guest.ready` (`pickup_point`, `code`) carry the marks; the other variables do not.
- **Staff and retired messages:** valet messages also get the marks around `{ticket}`. They are display text only:
  buttons carry opaque payloads, and in app mode `enqueue` queues nothing to staff.
  - Retired-flow input does not read these values back from our text. The code check (`handover.py:209`) would reject
    a pasted "⁦123456⁩" (`isdigit()` fails) and count an attempt, but codes are typed from the guest's screen, and the
    app has no code (ADR-0014). Residual only.
  - The phone and plate normalisers already strip U+2066–U+2069 (`core/phone.py:13`, `core/plate.py:19`).
- **Other parameters:** `None` and `""` are left as they are. Non-string values are stringified only for the two
  identifier keys, and no catalogue entry uses a format spec on them. Admin overrides must keep the same fields
  (`ops/services/config.py:105`).
- **Residual, as the commit says:** whether Meta keeps U+2066/U+2069 in template variables, and how WhatsApp clients
  display them in session text, is to be confirmed on staging.

**Outbox claim fence (`outbox.py:157-249`)**

- `_finish` has one caller, the `finish` closure in `_send_one`. All eleven result paths go through it with
  `claim=row.attempts`: obsolete, permanent before send, pre-send exception, window closed (both modes), transient
  (both), permanent, unknown, unexpected and sent.
- `row` is the object `_claim_one` returned. Its `attempts` is the claimed value, and neither the relevance hooks nor
  `render` changes it.
- **No row can be left in SENDING:** `attempts` changes only in `_claim_one`, which takes PENDING rows only. While a
  row is SENDING under claim n, no other claim exists, so claim n's own finish always passes the fence. A crash still
  goes to DELIVERY_UNKNOWN through lease recovery.
- **The late SENT over DELIVERY_UNKNOWN still works** for the same claim, because `recover_expired_leases` does not
  change `attempts`.
- **Between replay and re-claim,** the attempt numbers still match; the status guard is then what drops a late result
  (the row is PENDING).
- **One behaviour change, conservative:** a late SENT from claim n no longer replaces a newer claim n+1's
  DELIVERY_UNKNOWN. The row stays unknown for an operator to decide. Not a finding.
- **Cosmetic:** the continuation lines of the renamed calls (`outbox.py:206, 216-217, 234, 237, 247`) are still aligned
  to the old `_finish(` column. Ruff's stable rules do not flag it.

**Error coding (`console/exceptions.py`)**

- The 404 override runs only on bodies that are exactly `{"detail"}`. Domain refusals return their own `Response`
  through `domain_response`, so they never reach the handler, and no DRF or custom exception in the code uses 404 with
  another code.
- `PreconditionRequired` (428), DRF `PermissionDenied` (403, renamed to `not_permitted`), the CSRF case,
  authentication (401 → `not_signed_in`), throttling and method errors keep their codes.
- Django's own `PermissionDenied` would still code `generic`. The console raises only DRF's (`console/common.py:28`),
  so this is a residual, not a finding.
- The client's 404 fallback (`client.ts:91`) and `Dashboard.tsx:175` key on the status, so they are unaffected.

**Worker shutdown (`run_worker.py:28-34`)**

- The handler starts a daemon thread that calls `STOP.set()`, so the main thread never blocks on the Event's condition
  lock while interrupted inside `STOP.wait()`.
- The thread waits for the lock until `Condition.wait` releases it, then sets the flag and wakes the waiter.
- Starting the thread inside the handler cannot deadlock on `threading`'s own bookkeeping, checked in the project's
  Python 3.14.4 standard library:
  - `_active_limbo_lock = RLock()`, so it is re-entrant if the main thread was interrupted while holding it;
  - `_bootstrap_inner` calls `self._started.set()` before `with _active_limbo_lock:`, so `start()` returns even then.
- A stop during `notifies(timeout=poll)` or `run_once` behaves as before.
- **Remote residual:** if `Thread.start()` itself raised (thread exhaustion) while the main thread is inside the loop's
  `try`, the `except Exception` would log the error, and that stop would be lost until the next signal.

**Read timeout (`client.ts:64, 83`)**

- `AbortSignal.timeout(15 s)` is passed for GET only. Commands, `callForm` and `ensureCsrf` keep no limit, as stated.
  A timeout rejects `fetch` and maps to `ApiError(0, "offline")`. Server responses are mapped as before.
- **Consumers:**
  - `usePoll` marks the page stale, then recovers on the next tick.
  - `App.tsx` shows a load failure with a retry for `me()`. The session check no longer stays "checking" forever on a
    stalled request.
  - `useWork.ts` treats status 0 as offline.
- No GET view makes an outbound call that could take 15 s. Photos load as image URLs, not through `call()`.
- **Browser support:** no new floor. `AbortSignal.timeout` needs about Chrome 103 / Safari 16.0 / Firefox 100, and the
  build already targets Vite 8's `baseline-widely-available` (Chrome 111, Safari and iOS 16.4, Firefox 114;
  `node_modules/vite/dist/node/chunks/node.js:722-728`).
- **Pre-existing residual:** `response.json()` (line 88) is outside the `try`. A timeout or network failure while the
  body is read surfaces as a DOMException, not an `ApiError`. Callers already treat that as `generic` or offline, and
  the new timeout makes it only slightly more likely.

**Smoke crawl termination (`smoke-deployed.sh:82-90`)**

- **It terminates:** each pass adds at least one unseen name to `seen` or breaks. Names come from a finite set of
  deployed files, each fetched at most once (the entry at most twice), and each `curl` has `--max-time 15`.
- **A missing chunk is reported:** `/assets/` is excluded from the SPA fallback (`sallimha/urls.py:12`), so WhiteNoise
  answers 404. `curl -f` writes nothing and `fail "chunk … missing"` runs, and the name is already in `seen`, so it is
  not retried.
- GNU `grep -vxF -f` with an empty `seen` outputs every name, which is correct.
- Names are `[A-Za-z0-9_.-]`, so word splitting and globbing in `for chunk in $new` are safe.
- On the local development-tools build the crawl reaches Console → Simulator and would FAIL as intended.
- `simOutage` occurs only under `src/dev/`, so it is not a false positive for production chunks.

**roles.sql (PostgreSQL 16+), by reading and the PostgreSQL 18 documentation (not run here)**

- **Non-superuser CREATEROLE admin:** the automatic grant is "ADMIN TRUE, SET FALSE, INHERIT FALSE", and the
  documentation states that the creator "can gain access to the created role by simply granting that role back to
  themselves with the INHERIT and/or SET options". Line 39 does exactly that.
- **Superuser:** the documentation says "Database superusers can grant or revoke membership in any role to anyone".
  Line 39 adds a harmless membership, and `SET ROLE` works.
- **Idempotent:** re-granting an existing membership with the same options changes nothing ("To modify the options of
  an existing membership, simply specify the membership with updated option values"). Every other statement was
  already idempotent.
- **Order:** the owner's schema USAGE (line 42) is granted before `SET ROLE` (line 46), which `GRANT … ON ALL TABLES IN
  SCHEMA` needs. `RESET ROLE` precedes the checks.
- **Checks:** `has_table_privilege` includes inherited and PUBLIC privileges, and an app role that owned the audit
  table would fail the first check.
  - **By design,** the whole block is skipped before the first `migrate`, when `core_auditevent` does not exist, so
    only the post-migrate run verifies anything.
  - `has_table_privilege` ignores column-level grants. None are created anywhere.
- **Version:** the `WITH INHERIT TRUE, SET TRUE` syntax needs PostgreSQL 16+. The documented target is PostgreSQL 18
  (`PRODUCTION_SETUP.md:65`).

**Staging README (`infra/staging/README.md:13-16`)**

- The `/readyz` description matches `views_health.py`: 503 when the database is down, the heartbeat is older than
  `WORKER_HEARTBEAT_STALE_SECONDS = 60`, or `failing_steps` is non-empty.
- It now names `/healthz` for liveness and the load balancer, which closes B13-07.
