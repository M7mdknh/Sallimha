# B13: files added during the review (2), and a re-review of every changed production file

- **Revision reviewed:** `ba4f80b` (HEAD on `review/engineering-2026-11-19`). The review started at `88408c3`. The
  delta `88408c3..ba4f80b` was read in full: `apps/web/src/valet/MyWork.tsx`,
  `services/api/tests/console/test_scope_every_route.py`, `services/api/tests/messaging/test_outbox.py` (AT-25..28),
  `tests/e2e/console.spec.ts`, `tests/e2e/operations.spec.ts` and `tests/e2e/open-list-race.spec.ts`. The only
  production change in it is `MyWork.tsx`.
- **Not reviewed:** uncommitted edits in the working tree at the time of writing, which are someone else's work in
  progress:
  - `messaging/outbox.py` `render()` and `messaging/catalogue.py` `isolate_identifiers` (AT-38);
  - four test files.
  
  Heads-up for that change: `render()` builds the `params` that `build_cloud_request` sends as **template
  parameters**, so the isolate characters (U+2066, U+2069) would also reach Meta's template variables, not only the
  session text. Confirm on staging that approved templates accept and display them.
- **Baseline for Part B:** `6914146` (starting revision).
- **Reviewer:** fresh final reviewer. Read-only: no tests, builds, servers or installs were run; only read-only git was
  used. The only file written is this report.
- **Method:**
  - Part A: every file was read in full.
  - Part B: `git diff 6914146..HEAD` for each production file. The whole current file was read where the change touches
    shared logic: `outbox.py`, `transport.py`, `inbound.py`, `idempotency.py`, `worker.py`, `run_worker.py`,
    `context.py`, `views_health.py`, `console/common.py`, `exceptions.py`, `bootstrap.py`, `demo_data.py`, both
    commands, `client.ts` `call()`, `router.ts`, and the relevant parts of `carryover.py`, `holds.py`, `dispatch.py`,
    `retention.py` and `settings.py`.
  - Each fix was checked against its reason in `progress.md` and `findings.md`.
  - Library behaviour was checked at the source:
    - The installed DRF 3.18.3: `rest_framework/views.py` `exception_handler`, `check_permissions` and
      `permission_denied`.
    - PostgreSQL 18 documentation, via Context7: role attributes, `createrole_self_grant` and
      `ALTER DEFAULT PRIVILEGES`.
  - The local `apps/web/dist` (a dev-tools build left by the browser suite) was inspected to see which chunk carries
    the simulator.
- **Severity scale:** high = protected behaviour or customer-visible correctness at risk; medium = a deployment or
  operation step that does not do what is documented; low = narrow, unlikely, or affects only tests or docs. Findings
  are numbered only at confidence of 80 or more. Lower-confidence notes are listed in §5.

## 1. Per-file table (Part A)

| path | reviewed | findings | assessment |
|---|---|---|---|
| infra/postgres/roles.sql | yes | B13-01 | Correct on a superuser connection (as verified locally). On a managed provider whose admin only has CREATEROLE, the default-privilege and table-privilege statements do not take effect. |
| scripts/smoke-deployed.sh | yes | B13-03 | Release, readiness, redirect, headers, refusals and webhook checks are sound and read-only. The "no development tools in the bundle" check can never fail. |
| services/api/console/exceptions.py | yes | B13-02 | DRF refusal codes are correct (`not_signed_in`, `session_ended`, `not_permitted`, `csrf_failed`, 428). A 404 now carries `generic`. |
| services/api/core/migrations/0008_audit_no_truncate.py | yes | — | Statement-level `BEFORE TRUNCATE` trigger. `current_setting(..., true)` is safe when the setting is unset. The reverse is clean. |
| services/api/core/migrations/0009_worker_heartbeat_failing_steps.py | yes | — | Plain `AddField` with an empty default. |
| services/api/core/migrations/0010_worker_heartbeat_failing_steps_db_default.py | yes | — | `db_default=''` lets a rolled-back worker insert its heartbeat. Covered by `test_the_previous_release_can_still_write_its_heartbeat…`. |
| services/api/messaging/management/__init__.py | yes | — | Empty package marker. |
| services/api/messaging/management/commands/__init__.py | yes | — | Empty package marker. |
| services/api/messaging/management/commands/inbox_dead.py | yes | — | Lists dead rows without phone numbers or text. Replay locks the row, refuses rows that are not DEAD and rows redacted by retention, requires `--operator`, is audited, and notifies inside the transaction. |
| services/api/ops/migrations/0014_same_event_holds_incidents_alerts.py | yes | — | Composite foreign keys onto `uniq_ticket_event_id`, `DEFERRABLE INITIALLY IMMEDIATE`, `MATCH SIMPLE` for a null ticket. All 23 creation sites pass `ticket.event` or an event-scoped query (§4). |
| services/api/tests/app/test_protected_paths.py | yes | B13-08 | Good app-mode coverage of AT-13, AT-22, AT-54, AT-57, holds and repeated taps. The AT-49 log test does not check the flow's own customer number. |
| services/api/tests/console/test_error_codes.py | yes | — | Covers signed out, session ended, not permitted, missing key and CSRF. Not covered: 404 (see B13-02). |
| services/api/tests/messaging/test_transport_errors.py | yes | — | Classes transient, configuration, closed window and permanent errors; no provider text is recorded; a closed window is resent as a template. |
| services/api/tests/test_isolation.py | yes | — | The subprocess test proves the autouse override. It assumes it is started from `services/api`, as CI does (§5). |
| tests/e2e/holds-keyboard.spec.ts | yes | B13-09 | Hold blocks then unblocks the valet's Delivered button; keyboard-only sign-in and search with a focus ring. One click is not awaited. |
| tests/e2e/resilience.spec.ts | yes | — | Each test can fail on the bug it names. The slow-poll test covers the 15–17 s window in which the old 10 s rule showed the banner. |
| tests/e2e/tablet.spec.ts | yes | — | Taps with real touch, checks the handover shows the ticket number and plate, and checks for no horizontal overflow on both tablets. |
| tests/e2e/open-list-race.spec.ts | yes | — | Two valets tap at once; asserts exactly one won and one lost. Depends on the two clicks landing before the next poll removes the row (§5). |
| services/api/tests/console/test_scope_every_route.py | yes | — | Every `tickets/<id>/<command>` route from `urls.py` returns 404 for another organisation and for a supervisor not on the operation; no audit row is written. |

## 2. Re-review of changed files (Part B)

Production files changed in `6914146..ba4f80b`, excluding the generated `contracts/openapi.yaml` and
`apps/web/src/api/schema.ts`: **69**.

| path | verdict | findings |
|---|---|---|
| .github/workflows/ci.yml | ok | — |
| Dockerfile | ok | — |
| apps/web/scripts/check-production-bundle.mjs | ok | — |
| apps/web/src/App.tsx | ok | — |
| apps/web/src/Console.tsx | ok | — |
| apps/web/src/api/client.ts | ok | — (B13-02 changes what `call()` receives for 404) |
| apps/web/src/dev/Simulator.tsx | ok | — |
| apps/web/src/dev/api.ts | ok | — |
| apps/web/src/dev/strings.ts | ok | — |
| apps/web/src/dev/tools.d.ts | ok | — |
| apps/web/src/pages/Live.tsx | ok | — |
| apps/web/src/pages/Manage.tsx | ok | — |
| apps/web/src/pages/Outages.tsx | ok | — |
| apps/web/src/pages/Settings.tsx | ok | — |
| apps/web/src/pages/SettingsTabs.tsx | ok | — |
| apps/web/src/strings.app.ts | ok | — |
| apps/web/src/strings.ts | ok | — |
| apps/web/src/usePoll.ts | finding | B13-06 |
| apps/web/src/valet/MyWork.tsx | ok | — |
| apps/web/src/valet/Register.tsx | ok | — |
| apps/web/src/valet/photo.ts | ok | — |
| apps/web/src/valet/sound.ts | ok | — |
| apps/web/vite.config.ts | ok | — |
| infra/postgres/init.sql | ok | — |
| infra/postgres/roles.sql | finding | B13-01 |
| infra/staging/README.md | finding | B13-07 |
| infra/staging/oci-riyadh-plan.md | ok | — |
| scripts/demo.sh | ok | — |
| scripts/init_local_env.py | ok | — |
| scripts/rehearse-restore.sh | ok | — |
| scripts/run-local-backend.sh | ok | — |
| scripts/smoke-deployed.sh | finding | B13-03 |
| services/api/console/common.py | ok | — |
| services/api/console/exceptions.py | finding | B13-02 |
| services/api/console/live.py | ok | — |
| services/api/console/serializers.py | ok | — |
| services/api/console/views.py | ok | — |
| services/api/console/views_admin.py | ok | — |
| services/api/core/context.py | ok | — |
| services/api/core/idempotency.py | ok | — |
| services/api/core/management/commands/deploy_check.py | ok | — |
| services/api/core/management/commands/rotate_keys.py | ok | — |
| services/api/core/management/commands/run_worker.py | finding | B13-05 |
| services/api/core/migrations/0008_audit_no_truncate.py | ok | — |
| services/api/core/migrations/0009_worker_heartbeat_failing_steps.py | ok | — |
| services/api/core/migrations/0010_worker_heartbeat_failing_steps_db_default.py | ok | — |
| services/api/core/models.py | ok | — |
| services/api/core/views_health.py | ok | — (see B13-07 for how `/readyz` is documented) |
| services/api/core/worker.py | ok | — (the hazard for its `STOP` event is in B13-05) |
| services/api/gunicorn.conf.py | ok | — |
| services/api/messaging/catalogue.py | ok | — |
| services/api/messaging/inbound.py | ok | — (sub-threshold note in §5) |
| services/api/messaging/management/__init__.py | ok | — |
| services/api/messaging/management/commands/__init__.py | ok | — |
| services/api/messaging/management/commands/inbox_dead.py | ok | — |
| services/api/messaging/outbox.py | finding | B13-04 |
| services/api/messaging/transport.py | ok | — (131047 timing to confirm on staging, §5) |
| services/api/ops/management/commands/bootstrap_site.py | ok | — |
| services/api/ops/management/commands/demo_data.py | ok | — |
| services/api/ops/management/commands/seed_demo.py | ok | — |
| services/api/ops/migrations/0014_same_event_holds_incidents_alerts.py | ok | — |
| services/api/ops/services/bootstrap.py | ok | — |
| services/api/ops/services/carryover.py | ok | — |
| services/api/ops/services/demo_data.py | ok | — |
| services/api/ops/services/dispatch.py | ok | — |
| services/api/ops/services/holds.py | ok | — |
| services/api/ops/services/outage.py | ok | — |
| services/api/ops/services/retention.py | ok | — (sub-threshold note in §5) |
| services/api/sallimha/settings.py | ok | — |

The diff command also covers changed test files (**40**, including the Part A tests above). Each diff was read; the
new files `test_bootstrap.py`, `test_demo_data.py` and `test_gunicorn_config.py` were read in full. For
the tests named as red first, the check was whether they would fail without their fix. They would for
`test_idempotency` (the retry runs `would_fail` without the advisory lock), `test_worker` (isolation, backoff, alert,
replay, correlation ids), `test_outbox` (stop, budget, late SENT, AT-25..28), `test_concurrency` (three app races),
`test_carryover`, `test_incidents_holds`, `test_constraints`, `test_config_retention`, `test_key_rotation`,
`test_audit` (TRUNCATE), `test_catalogue_contract` (jsonb order), `test_production_guards`, `test_health`,
`test_worker_process` (SIGTERM in the failure loop), `test_dispatch` and `test_outage`.

| path | verdict | findings |
|---|---|---|
| services/api/tests/app/test_protected_paths.py | finding | B13-08 |
| tests/e2e/holds-keyboard.spec.ts | finding | B13-09 |
| the other 38 changed test files | ok | — |

## 3. Findings

### B13-01: roles.sql does not set up the database privileges when run by a managed provider's admin user (medium, deployment / database roles)

- **Evidence:**
  - `infra/postgres/roles.sql:11` says to run it "as a user allowed to create roles (the provider's admin user)".
    `docs/PRODUCTION_SETUP.md:66-74` says the same.
  - The script then runs three kinds of statements that only the owner, or a role holding the owner's privileges, may
    run:
    - `ALTER DEFAULT PRIVILEGES FOR ROLE sallimha_owner …` (`roles.sql:41-47`);
    - `GRANT … ON ALL TABLES/SEQUENCES IN SCHEMA public TO sallimha_app` on tables that `sallimha_owner` owns after
      `migrate` (`roles.sql:50-52`);
    - `REVOKE UPDATE, DELETE, TRUNCATE ON core_auditevent FROM sallimha_app` (`roles.sql:58`).
  - PostgreSQL 18 docs (Role Attributes): when a non-superuser with CREATEROLE creates a role, the role is granted back
    "WITH ADMIN TRUE, SET FALSE, INHERIT FALSE … the CREATEROLE user doesn't inherit the privileges of the created
    role, nor can it access the privileges of that role using SET ROLE". The default `createrole_self_grant` is empty.
  - `ALTER DEFAULT PRIVILEGES` docs: you may change "the defaults of roles that you are a member of".
  - The local verification (`progress.md`, `PRODUCTION_SETUP.md:77-78`) ran as `POSTGRES_USER: sallimha` from
    `docker-compose`. That is a superuser, which bypasses every one of these checks.
- **Scenario:** an operator follows §4 on OCI Database with PostgreSQL, or any managed PostgreSQL whose admin is not a
  superuser. **Not run: the exact error was not observed.** Two outcomes are possible:
  - (a) The `ALTER DEFAULT PRIVILEGES FOR ROLE sallimha_owner` statements are refused. After `migrate`, the
    second-run `GRANT … ON ALL TABLES` is refused or grants nothing. The app role then has no table privileges, and web
    and worker fail with "permission denied".
  - (b) The provider lets the default privileges through, so new tables give `sallimha_app` SELECT, INSERT, UPDATE and
    DELETE, including on `core_auditevent`. The `REVOKE` on the audit table, run by a role that neither owns it nor
    holds the owner's privileges, then takes no effect. The documented "app role refused UPDATE/DELETE on the audit
    table" control is missing; only the row triggers remain.
- **Cost:**
  - (a) The first deployment fails, and someone is left debugging role grants under time pressure. The quick fix
    usually taken is "run everything as one role", which removes the separation ADR-0003 asks for.
  - (b) A defence-in-depth layer of the append-only audit is silently absent, while the runbook says it was verified.
- **Fix:**
  - After creating the roles, have the script add itself to the owner role:
    `GRANT sallimha_owner TO CURRENT_USER WITH INHERIT TRUE, SET TRUE;` (allowed, because the creator holds ADMIN
    OPTION). Alternatively, run the privilege section as `sallimha_owner`, with
    `ALTER DEFAULT PRIVILEGES IN SCHEMA public …` without `FOR ROLE`.
  - Document running it with `psql -v ON_ERROR_STOP=1`.
  - End the script with assertions that raise on failure:
    - `has_table_privilege('sallimha_app','core_auditevent','UPDATE')` is false;
    - `has_table_privilege('sallimha_app','ops_ticket','INSERT')` is true, after migrate;
    - the read-only role has no table privileges.
  - Re-verify as a non-superuser CREATEROLE admin. The second step can be done locally with
    `CREATE ROLE admin CREATEROLE LOGIN`.
- **Confidence:** 80 that the script does not establish the documented privileges when run by a non-superuser
  CREATEROLE admin (documented PostgreSQL 16+ semantics). Which of (a) and (b) happens depends on the provider, and
  was not run.

### B13-02: a 404 from the console API now carries `code: "generic"`, so the app shows "could not be completed" instead of "not found or outside your scope" (low, contract / UX)

- **Evidence:**
  - `services/api/console/exceptions.py:14` reads `exc.get_codes()` from the original exception.
  - DRF 3.18.3's `exception_handler` (`rest_framework/views.py:82-85`) turns Django's `Http404` into `NotFound` only in
    a local variable, so the `exc` seen here is still `Http404`. It has no `get_codes`, so the code becomes `generic`.
  - Scope refusals raise `Http404` (`scoped_event` and `scoped_ticket` at `console/common.py:100,107`, and the other
    `raise Http404` sites in `console/`).
    `test_scope_every_route.py` asserts the status only.
  - The client used to derive `not_found` from a 404 without a code: `apps/web/src/api/client.ts:86`
    `data?.code ?? (response.status === 404 ? "not_found" : "generic")`. Every 404 now has a code, so that fallback
    never applies, and `error_not_found` (`strings.ts:409,830`) is never shown.
  - Django's own `PermissionDenied` takes the same path, giving `generic` instead of `not_permitted`.
- **Scenario:** a supervisor opens an old link, or a ticket from an operation they are no longer on. The page and any
  command answer "The action could not be completed." instead of "Not found or outside your scope."
- **Cost:** a less precise message for a scope refusal. There is no data or security impact; the refusal still holds.
- **Fix:** in the handler, classify the converted exception: `if isinstance(exc, Http404): code = "not_found"`, and
  for Django's `PermissionDenied`, `not_permitted`. Alternatively, mirror DRF's conversion before calling
  `get_codes()`. Add a 404 case to `test_error_codes.py`.
- **Confidence:** 95.

### B13-03: the deployed smoke test's "no development tools in the bundle" check cannot fail (low, deployment verification)

- **Evidence:**
  - `scripts/smoke-deployed.sh:78-82` fetches only the first `/assets/*.js` named in the HTML (the entry chunk) and
    looks for `/api/dev/sim` or `Simulator-` in it.
  - The console is lazy-loaded (`apps/web/src/App.tsx:11`), and the simulator is a lazy import inside it
    (`Console.tsx`).
  - In the local dev-tools build (`apps/web/dist`), the markers appear in `Console-*.js` and `Simulator-*.js`, not in
    the entry `index-*.js`, which `dist/index.html` references.
- **Scenario:** an image built with `VITE_SALLIMHA_DEV_TOOLS=1` by mistake still prints
  `PASS no development tools in the bundle`.
- **Cost:** a false assurance in the release record. The real guards remain:
  - `npm run check-bundle` in CI and in the image build;
  - the server-side 404 on `/api/dev/sim/*` (smoke step 6).
- **Fix:** follow the entry's chunk references, for example grep the entry for `[A-Za-z0-9_-]+-[A-Za-z0-9_-]{8}\.js`,
  fetch each, and check all of them. Or fetch `/assets/` names from the build manifest. Make the step fail if no lazy
  chunk was examined.
- **Confidence:** 95.

### B13-04: `_finish` checks the row's status but not that it is the same claim, so a late result from an expired claim can overwrite a newer claim (low, outbox semantics)

- **Evidence:**
  - `services/api/messaging/outbox.py:157-172`: `_finish` applies the change whenever the row is SENDING, or when it
    is DELIVERY_UNKNOWN and the change is a SENT with a provider id. It does not check which claim it is finishing.
  - `attempts` is incremented on every claim (`outbox.py:152`) and would serve as a fencing token.
- **Scenario:**
  1. Worker A's send outlives the 60 s lease (a black-holed connection, or a paused container).
  2. Another worker's `recover_expired_leases` marks the row DELIVERY_UNKNOWN.
  3. An operator chooses Send again, so the row is PENDING.
  4. Worker B claims it (SENDING, attempts + 1) and sends.
  5. A's late `TransientSendError` now sets the row PENDING, because it is SENDING again.
  6. B's success is then ignored, since the row is no longer SENDING, and the row is sent a third time.
  
  With a late success from A, B's result is dropped instead.
- **Cost:** a duplicate customer message, or a record that does not match what was sent. It needs a lease expiry and
  an operator replay inside that window, so it is very unlikely at pilot scale. The weakness existed before this
  review, but `_finish` was changed in it.
- **Fix:** pass the claim's `attempts` to `_finish` and refuse unless `row.attempts == claimed_attempts`. That still
  allows the late-proof SENT, because recovery does not change `attempts`. Add a test.
- **Confidence:** 85 in the mechanism; the likelihood is very low.

### B13-05: the SIGTERM handler calls `threading.Event.set()`, which can deadlock with `STOP.wait()` in the failure loop (low, worker shutdown)

- **Evidence:**
  - `services/api/core/management/commands/run_worker.py:27-28`: the handler runs `worker.STOP.set()`.
  - The error path waits with `worker.STOP.wait(backoff)` (`run_worker.py:54`).
  - `Event` is `Condition(Lock())`: both `set()` and `wait()` take the same non-reentrant lock. A signal handler runs
    in the main thread between bytecodes. If SIGTERM arrives in the few bytecodes where `wait()` holds the lock, before
    `Condition.wait` releases it or after it reacquires it, `set()` blocks on a lock its own thread holds.
- **Scenario:** a worker in its database-down backoff loop receives SIGTERM at that instant during a deploy, hangs, and
  is SIGKILLed when the grace period ends. That is the B05-18 symptom, in a far narrower window.
- **Cost:** a slower shutdown in rare cases. State is durable, so nothing is lost.
- **Fix:** keep the handler lock-free. Options:
  - set a plain flag and wait in short `time.sleep` slices;
  - use `signal.set_wakeup_fd`;
  - start `threading.Thread(target=worker.STOP.set)` from the handler.
- **Confidence:** 80 in the mechanism; the likelihood is very low.

### B13-06: `usePoll` skips every tick while one request is pending, and requests have no timeout, so a single stalled request freezes the page in "connection lost" (low, frontend resilience)

- **Evidence:**
  - `apps/web/src/usePoll.ts:49-51` skips a tick while `tickWaiting` is set.
  - `call()` in `apps/web/src/api/client.ts` uses `fetch` with no `AbortController` or timeout.
  - The Live page disables every action while `stale` (`pages/Live.tsx:180`).
  - `StaleBanner` (`components/States.tsx:7-15`) offers no retry.
- **Scenario:** on a venue network, a poll request is black-holed: the connection is silently dropped, with no
  response and no reset. The page shows "connection lost" and disables actions, and it does not poll again until the
  browser gives up on that request, which can take minutes. Before B07-02, the next tick opened a new request (on
  HTTP/1.1, a new connection) and recovered as soon as the network did.
- **Cost:** a supervisor's console stays stale after connectivity has returned, until the stalled request fails or the
  page is reloaded. Server-side slowness is bounded, because gunicorn's 30 s timeout produces a 502 that settles the
  request. The valet app does not use `usePoll`.
- **Fix:** give poll requests an `AbortSignal.timeout(max(intervalMs * 2, 10_000))`, or let a tick proceed once the
  waiting one is older than `staleAfter`.
- **Confidence:** 85 in the mechanism. How often it happens depends on the network and protocol (HTTP/2 multiplexing
  behaves the same before and after the change).

### B13-07: `infra/staging/README.md` still calls `/readyz` the readiness check, and `/readyz` now also returns 503 when one worker step is failing (low, docs / operations)

- **Evidence:**
  - `infra/staging/README.md:13`: "`/readyz` (database + worker heartbeat) for readiness". The lines just above it
    were edited in this review.
  - `core/views_health.py:35-36,64`: `/readyz` is 503 while `failing_steps` is non-empty.
  - `docs/PRODUCTION_SETUP.md:25-27` says `/readyz` is "for monitoring". `oci-riyadh-plan.md:18` uses `/healthz` for
    the load balancer.
- **Scenario:** an operator configures the web container's readiness probe from the staging README. A bug in one worker
  step, such as retention or alerts, then takes every web replica out of rotation: the staff app and the WhatsApp
  webhook both go down.
- **Cost:** a full outage caused by a single worker-step failure, if that line is followed. Today this is a
  documentation risk only.
- **Fix:** change line 13 to "`/healthz` for liveness and the load balancer; `/readyz` for monitoring only (503 while
  the worker is stale or failing)", matching PRODUCTION_SETUP. B05-06 suggested the same.
- **Confidence:** 90.

### B13-08: the AT-49 log test does not check the customer number of the ticket it runs (low, test strength)

- **Evidence:**
  - `services/api/tests/app/test_protected_paths.py:145` builds the ticket with `parked_with_request`. Its number is
    `+96650{counter:07d}` (`tests/ops/dispatch_helpers.py:13`).
  - The only number asserted absent is `501234567` (`test_protected_paths.py:159`), which is the sender of the extra
    inbound message and of the probe line.
  - `caplog` is requested but unused (line 128).
- **Scenario:** a change that logs the binding's phone (registration, ready or delivered) in a format the masking
  filter misses leaves this test green. Its docstring says it proves the flow writes "no customer number".
- **Cost:** AT-49 coverage is weaker than claimed.
- **Fix:** also assert that the ticket's own digits (`ticket.bindings.get()` phone, decrypted) are absent. A stronger
  option is to assert that no run of 9 or more digits appears in the written log. Drop `caplog`.
- **Confidence:** 85.

### B13-09: unawaited click in the new hold test (B10-19 again) (low, test hygiene)

- **Evidence:** `tests/e2e/holds-keyboard.spec.ts:34`:
  `(await takeFromList(valet.page, ticket)).getByRole("button", { name: "السيارة جاهزة" }).click();` has no
  `await`.
- **Scenario:** if the click fails, the rejection is unhandled. The test then fails later, at
  `taskStep(valet.page, "deliver")`, with a misleading timeout, or the rejection is reported after the test.
- **Cost:** harder diagnosis of a flaky or broken run.
- **Fix:** `await` the click.
- **Confidence:** 95.

## 4. Verified correct

**Outbox (`messaging/outbox.py`)**

- One message is claimed per transaction with `SKIP LOCKED`, just before it is sent. The lease is measured from the
  claim (`timezone.now()`), not from the start of the pass.
- `STOP` is checked between messages only, and the 10 s budget is checked after each message.
- Any error before `transport.send` (relevance check, render) returns the row to PENDING with bounded attempts. It
  never becomes DELIVERY_UNKNOWN.
- After `transport.send` is called, an unexpected exception becomes DELIVERY_UNKNOWN (never resent blindly). A late
  SENT with a provider id may replace DELIVERY_UNKNOWN, and nothing else may.
- A closed window (`SessionWindowClosed`) in session mode closes our record of the window and requeues at once, so
  the next attempt goes out as a template. In template mode it is DEAD, so there is no loop.
- `PermanentSendError` raised inside `build_cloud_request` (no declared order, missing variable) is DEAD, not
  DELIVERY_UNKNOWN.
- The tests pin the lease and budget against `SEND_TIMEOUT_S` and the 60 s heartbeat threshold.

**Transport (`transport.py`)**

- Graph codes are read from a bounded body. Only the HTTP status and the code and subcode are recorded, never the
  provider's text.
- 429, 5xx and the throttling codes are transient. Token and permission codes stay queued for the retry window, and
  Operations shows the integration as degraded.
- The jsonb key order no longer reaches the Cloud request: `TEMPLATE_PARAMS` is tested against the onboarding doc and
  against the copy.

**Inbound (`inbound.py`, `inbox_dead`)**

- About 13.5 minutes of retries (2 s doubling to 300 s, 10 attempts).
- A dead row raises a critical alert on each active ticket of the sender, with the inbox id only. A failure to alert
  is logged, and the row stays DEAD and listed.
- Each item gets its own correlation id.
- Replay is audited and refuses rows that are not dead and rows redacted by retention.

**Idempotency (`core/idempotency.py`)**

- The single-key `pg_advisory_xact_lock` is in a separate key space from the two-key locks (PostgreSQL docs).
- The lock is taken before anything else in the transaction, so a waiting retry holds no other lock: there is no
  deadlock.
- A refused command (`_Refused`) rolls back and is not stored.

**Worker (`core/worker.py`, `run_worker.py`)**

- Steps are isolated. A failing step is named in the heartbeat, so `/readyz`, Operations and `deploy_check` show it.
- The error path waits on the stop event, with backoff capped at 30 s.
- There is no import cycle (`core.worker` imports only `core.context` and `core.models`).

**Settings (`sallimha/settings.py`)**

- DEBUG, hosts, origins, `DATABASE_URL`, the Fernet keys, `HASH_KEY` length and the development key values are
  refused when deployed.
- An empty value means the default. `.env` is read only when the environment is `local`, never under pytest, and
  real environment variables always win.
- URL query options reach the driver. `sallimha.allow_truncate=on` is added only when `IS_DEV`.
- `STAFF_CHANNEL=whatsapp` and `WHATSAPP_TRANSPORT=fake` are refused when deployed. Production requires the
  WhatsApp sender.

**Gunicorn (`gunicorn.conf.py`)**

- The access log records the raw, still-encoded path, without query string or referrer.

**Holds (`holds.py`)**

- `place_hold` takes the ticket lock and checks the state. Delivery, handover and release take the same lock before
  they check for holds. The race test asserts that delivery and a new hold never both succeed.
- `clear_hold` closes its own alert only (`dedupe_key=hold:<id>`).

**Carryover (`carryover.py`)**

- Propose is refused while the car is being moved.
- Approve and release are refused while the car is being moved, re-checked under the ticket lock.
- Release refuses any active hold.
- Relocation starts under the same ticket lock and requires PARKED, so it cannot slip in after approval.

**Dispatch (`dispatch.py`)**

- `_offer_still_valid` answers stale, not 500, for a task that has no offer deadline.
- The `custody_ack_overdue` alert is deduplicated per transfer, and alerts only: there is no automatic custody change.
- `console/live.py` no longer offers a second custody transfer while the receiver's task is RESERVED.

**Outage (`outage.py`)**

- One alert per open event.
- A report on a closed operation is refused (`event_closed`, with copy present).

**Retention (`retention.py`)**

- Inbox redaction keys match the stored `Inbound` fields (`parse.py`).
- PENDING and SENDING replies are not touched.
- Redaction runs once; a second run finds nothing.
- `RetentionResult` is used only for apply, which returns both new counts.

**Composite foreign keys (`0014`) and `raise_alert`**

- `raise_alert` treats `IntegrityError` as a duplicate, so a cross-event alert would be dropped silently.
- All 23 alert, hold and incident creation sites pass `ticket.event`, an event-scoped query, or `task.event` with
  `task.ticket` (which 0002 already ties together). `open_incident` refuses a ticket from another event first.

**Console permissions (`console/common.py`)**

- Permission instances are created per request, so `self.code` is not shared between requests.
- A missing session gives `not_signed_in` (via DRF's `NotAuthenticated`). An invalid session gives `session_ended`.
  The wrong role gives `not_permitted`.
- `open_first` puts the open operation first.

**API contract (`console/views.py`)**

- `ticket_command` gives each command its own function, so each documents its own request and response schema.

**Commands (`rotate_keys`, `bootstrap`, `demo_data`, `seed_demo`, `deploy_check`)**

- `rotate_keys`: the conversation merge runs inside the batch transaction (`_batches` yields inside `atomic`) and
  keeps the more recent window.
- `bootstrap`: an advisory lock, then the organisation check. The sign-in name is validated, checked for a duplicate,
  and protected by a savepoint against a concurrent duplicate. A dry run rolls back.
- `demo_data`: each account is re-checked under its lock; the auth account is made inactive; pending setup codes are
  revoked; sessions end.
- `seed_demo --reset` refuses a database host that is not local. The CI host is `127.0.0.1`.
- `deploy_check` fails on demo data and on a worker that is not ok.

**Frontend**

- `App.tsx`: only 401 or 403 means signed out. A 5xx error keeps the address and offers a retry. The session check
  runs once at a time. Auth endpoints are excluded, so there is no loop. Sign-out reloads to `/login`. A return path
  remembered from another role is harmless: valets are redirected to `/work`, and the console falls back to
  Operations or shows Forbidden.
- `client.ts`: a failed CSRF fetch is no longer cached.
- `usePoll`: answers are applied in request order, and answers from the previous dependencies are dropped.
- `Register.tsx`: the draft is cleared as soon as the server shows the registration.
- `photo.ts`: a file the server would refuse (type, or over 10 MB) is explained before upload. A missing canvas
  context is a failure, not a blank image.
- `sound.ts`: the choice lives in memory, and audio unlocks on the next tap.
- `MyWork.tsx`: the shared `key="waiting"` keeps `WaitingCars` mounted when it moves between the two slots of the same
  parent, so the lost-race message survives.
- Settings and Manage refuse blank numeric fields.
- Outages ignores a remembered operation that is closed.

**Dev tools and build**

- Dev tools are a build-time `define`. `check-bundle` runs in CI and in the image build.
- `dev/strings.ts` is reachable only behind the `false` branch in production. The check passes per `progress.md`, and
  its markers include the strings' copy.

**Migrations, rehearsal and roles (superuser case)**

- 0008, 0009, 0010 and 0014 are correct.
- The restore rehearsal also checks that TRUNCATE is refused.
- `roles.sql` is correct when run by a superuser (B13-01 is about non-superusers only).

**Refusal copy**

- `strings.ts` has copy for `car_being_moved`, `hold_active`, `event_closed`, `handover_blocked`, `not_signed_in`,
  `session_ended`, `not_permitted` and `csrf_failed`.
- `strings.app.ts` has the two photo codes.

## 5. Observations below the reporting threshold (not numbered)

- **`inbound._process`** (`messaging/inbound.py:57-69`): the in-memory `row.status = PROCESSED`, set inside the
  transaction, survives into the `except` branch.
  - If `row.save()` or the commit itself failed while the connection stayed usable, the row would be saved as
    PROCESSED without being processed, and `attempts` would be incremented twice.
  - No reachable trigger was found: no deferred unique constraints, no statement or lock timeouts, and the handlers'
    foreign-key targets are never deleted concurrently.
  - Cheap hardening: set the status fields only after the `atomic` block, or reset them in `except`.
- **Retention preview** (`retention.py:80-82`) does not count the inbox items and unbound replies that apply will
  redact. The admin sees fewer changes previewed than applied.
- **Photo preview** (`valet/Register.tsx`): `URL.revokeObjectURL` is called while the "done" thumbnail still renders
  that URL. This is harmless in practice (the image is already decoded); a remount would show a broken image.
- **`usePoll` ordering:** a success from an older request that arrives after a newer request failed clears the error
  until the next tick.
- **Code 131047:** whether Meta returns it synchronously or only in the status webhook is unverified. The code itself
  says "to be confirmed on staging". If it comes only by webhook, the closed-window path never runs and the message
  ends FAILED by status.
- **`test_isolation.py`** runs a pytest subprocess with a path relative to `services/api`. It is correct for CI and the
  Makefile, and fails if pytest is started from the repository root.
- **`open-list-race.spec.ts`** relies on both clicks landing before the next 3 s poll removes the row from the loser's
  list.
- **`smoke-deployed.sh`** accepts `--release unknown`, which is what an image built without the build argument reports.
- **`test_production_guards.py`:** the first half of `deployed.stdout.split()[:2] == ["staging", ""]` can never be
  true (`split()` drops empty strings). The second disjunct carries the check.
