# B09-backend-tests: backend test suite (`services/api/tests`)

- **Revision read:**
  - All 80 files tracked under `services/api/tests` were read in full at `5955e3d`. That is the 77 files in the plan
    plus `ops/test_bootstrap.py`, `ops/test_demo_data.py` and `staging/test_gunicorn_config.py`, added after the plan.
  - HEAD moved while I worked (coordinator fixes). Every test change up to **`c7ae49a`** was read from its diff:
    - `3259b87`: `ops/test_handover.py` gained a test at line 166 (app mode, B01-01).
    - `d0a4fd0`: `ops/test_carryover.py` gained a test at line 124 (B02-03).
    - `26aeef0`: new file `console/test_error_codes.py` (40 lines, read in full).
    - `8a0135f`: `ops/test_config_retention.py` changed its retention assertions and gained a test at line 148.
    - `217c5c3`: `console/test_phase2_api.py:181` expects the two new retention counts.
    - `4863605`: `core/test_idempotency.py` gained a test at line 30 (B05-11, real concurrency).
    - `5a240f3`: `core/test_key_rotation.py` gained a test at line 132 (B05-10, app mode).
    - `d8d9ad2` and `1f1521f` change no test.
    - `1fcafce`: `messaging/test_catalogue_contract.py` gained a test at line 116 (template variable order, B11-25).
    - `c7ae49a` changes no test.
  - 81 files are tracked at `c7ae49a`, with a clean working tree under `services/api/tests`. File:line citations refer
    to `c7ae49a`; each was resolved mechanically against that tree.
  - **Path convention:** a cited test path is relative to `services/api/tests` (so `ops/test_outage.py` and
    `console/test_outage.py` are different files). A cited code path is relative to `services/api`; the bare names
    `dispatch.py`, `handover.py`, `outbox.py`, `opening.py`, `transport.py`, `webhook.py` and `settings.py` mean
    `ops/services/`, `ops/services/`, `messaging/`, `ops/services/`, `messaging/`, `messaging/` and `sallimha/`.
- **Read first:**
  - `CLAUDE.md`.
  - `docs/06_Test_and_Release_Plan.md` (AT-01 to AT-90).
  - `docs/engineering-review/README.md` (protected behaviour) and `progress.md`.
  - `batches/B10-e2e.md`: the header and section 3, including its three backend follow-ups.
  - `docs/adr/0015-intake-fields-zones-car-catalogue.md`: the floor field.
  - `docs/09_Traceability_Matrix.md` R-19: AT-38's "identifiers kept LTR".
- **Method:**
  - I read every test, fixture and helper.
  - Application code was read only to confirm or rule out a claim. That covered:
    - `dispatch.take_request`, `dispatch_event` and `offer_request_to`
    - `handover.deliver`, `finalize_delivery` and `assisted_handover`
    - `messaging/outbox.py`, `messaging/webhook.py` and `messaging/transport.py`
    - `retrieval._reissue`, `opening.dead_letters`
    - `console/common.scoped_ticket`, `console/views.TicketCommand`, `console/mfa.py`
    - `sallimha/settings.py` and `.github/workflows/ci.yml`
  - Two scripted passes, both read-only:
    - An AST count of tests and `whatsapp_staff` markers per file.
    - A scan of every route in `console/urls.py` against the test sources, split into app-mode and retired-marked test
      functions.
  - Nothing was run: no tests, servers or builds.
- **How "retired" is used here:**
  - Tests marked `whatsapp_staff` are **not skipped**. `tests/conftest.py:14-18` only switches `STAFF_CHANNEL` to
    `whatsapp` for them, and CI runs them on every push (`ci.yml`, `uv run pytest`).
  - "Retired-only" therefore means the behaviour is proven only in a configuration that settings refuse outside
    local/test (`settings.py`, `STAFF_CHANNEL=whatsapp`).
  - That proof disappears when the retired code is removed. It also usually runs a different function from the app's:
    - `complete_handover` instead of `deliver`
    - `accept_task` instead of `accept_offer`
    - `dispatch_event` offers instead of `take_request` or `offer_request_to`
- **Inventory:** 81 files, 590 test functions (before parametrisation), 87 of them retired-marked (AST count at `c7ae49a`).

## 1. Per-file table

| path | reviewed | findings | assessment |
|---|---|---|---|
| services/api/tests/__init__.py | yes | — | Empty package marker. |
| services/api/tests/conftest.py | yes | B09-04 | Channel switch per marker; `world` fixture. No guard forcing the fake transport or local media. |
| services/api/tests/factories.py | yes | — | Synthetic data only; straightforward. |
| services/api/tests/wa.py | yes | — | Simulated inbound helpers; `last()` reads outbox rows, not delivered text. |
| services/api/tests/app/__init__.py | yes | — | Empty. |
| services/api/tests/app/test_admin_access.py | yes | — | 12 tests, app. Strong ADR-0012 coverage. TOTP is safe at step boundaries (drift ±1; `mfa_last_step` reset on a new secret). |
| services/api/tests/app/test_corrections.py | yes | B09-10 | 12 tests, app. Good AT-81/82 coverage. No correction with a waiting request. |
| services/api/tests/app/test_dashboards.py | yes | — | 4 tests, app. Copes with the hour boundary (`len(hours) in (3, 4)`). |
| services/api/tests/app/test_handover_without_code.py | yes | — | 4 tests, app. AT-87 message content checked exactly. |
| services/api/tests/app/test_intake_entry.py | yes | — | 10 tests, app. AT-75/76/77. |
| services/api/tests/app/test_message_status.py | yes | B09-05 | 9 tests, app. AT-73/74. The unknown-outcome test never sends a second pass. |
| services/api/tests/app/test_offer_shown.py | yes | B09-06 | 7 tests, app. Excellent AT-62 tests (no writes on read, via `CaptureQueriesContext`). Accept versus lapse is sequential only. |
| services/api/tests/app/test_open_list.py | yes | B09-03 | 17 tests, app. Proves list order by `requested_at`, not by insertion. Line 60 is about a queued request, not an accepted one. |
| services/api/tests/app/test_operations_app.py | yes | B09-23 | 17 tests, app. Relay, custody transfer, help, outage, dashboard. `delay_threshold_s == 240` is hard-coded. |
| services/api/tests/app/test_parking_location.py | yes | — | 9 tests, app. AT-78/79. The floor is still accepted, as ADR-0015 §1 says. |
| services/api/tests/app/test_roles_and_onboarding.py | yes | B09-23 | 18 tests, app. AT-67/68. Duplicates `console/test_console_api.py:124`. |
| services/api/tests/app/test_two_jobs.py | yes | B09-28 | 10 tests, app. AT-85 plus a DB constraint. "Accept" calls hit tasks that are already accepted. |
| services/api/tests/app/test_valet_api.py | yes | B09-09, B09-23 | 15 tests, app. AT-61 journey; hold blocks the valet's delivery. Used as a helper library by 9 modules. |
| services/api/tests/app/test_vehicle_catalogue.py | yes | B09-23 | 10 tests, app. AT-90. Catalogue size 101 is hard-coded. |
| services/api/tests/app/test_zones.py | yes | — | 5 tests, app. AT-89, including cross-organisation 404. |
| services/api/tests/console/__init__.py | yes | — | Empty. |
| services/api/tests/console/conftest.py | yes | — | `login_as` forces login with `mfa_ok`; correct for API tests. |
| services/api/tests/console/test_console_api.py | yes | B09-02, B09-13, B09-20, B09-23 | 18 tests, app. Line 109 withdraws a QUEUED request only. Lines 36-41 are a route-name check. |
| services/api/tests/console/test_error_codes.py | yes | — | 5 tests, app (new in `26aeef0`). Stable refusal codes. |
| services/api/tests/console/test_login_throttle.py | yes | B09-16 | 14 tests, app. Real concurrency at line 89 (`transaction=True`); the barrier has no timeout. |
| services/api/tests/console/test_mfa.py | yes | — | 6 tests, app. AT-46. |
| services/api/tests/console/test_outage.py | yes | B09-18 | 1 test, app. AT-31 with the whole service mocked. |
| services/api/tests/console/test_outage_api.py | yes | B09-21, B09-26 | 4 tests, 3 retired. The size cap before read is proven only on the retired relay. |
| services/api/tests/console/test_phase2_api.py | yes | B09-21 | 15 tests, 3 retired. The retired round trips bundle routes that do not depend on the channel. |
| services/api/tests/console/test_review_findings.py | yes | — | 5 tests, app. Idempotency mismatch, CSRF, stale settings, query counts. |
| services/api/tests/console/test_simulator_api.py | yes | B09-27 | 9 tests, 2 retired. Simulator and seed. |
| services/api/tests/core/__init__.py | yes | — | Empty. |
| services/api/tests/core/test_audit.py | yes | B09-22 | 5 tests. Append-only through real triggers: UPDATE, DELETE, TRUNCATE. |
| services/api/tests/core/test_crypto.py | yes | — | 4 tests. |
| services/api/tests/core/test_idempotency.py | yes | — | 3 tests. The new line-30 test is a real race ordered by an Event, not by a sleep alone. |
| services/api/tests/core/test_key_rotation.py | yes | B09-20, B09-21 | 7 tests, 2 retired. The new line-132 test (conversation merge) is app mode; the full rewrite-and-remove-keys proof is still retired-only. Line 129 cannot fail. |
| services/api/tests/core/test_locks.py | yes | B09-29 | 2 tests. Unblocks the DB without the `db` fixture. |
| services/api/tests/core/test_masking.py | yes | B09-15, B09-17 | 15 tests. Unit tests of the filter only; one wall-clock assertion. |
| services/api/tests/core/test_phone.py | yes | — | 10 tests (parametrised). AT-01/75. |
| services/api/tests/core/test_plate.py | yes | — | 7 tests. AT-76. |
| services/api/tests/messaging/__init__.py | yes | — | Empty. |
| services/api/tests/messaging/test_catalogue_contract.py | yes | B09-07 | 10 tests. Placeholders, button length, template variable order. No copy rules. |
| services/api/tests/messaging/test_full_journey.py | yes | B09-21 | 1 test, retired. The only full journey that runs the worker. |
| services/api/tests/messaging/test_guest_flow.py | yes | B09-07, B09-11, B09-25 | 12 tests, 1 retired. Line 53 cannot fail. AT-04/10/16/17/18 in app mode. |
| services/api/tests/messaging/test_outbox.py | yes | B09-05 | 15 tests, 10 retired (all on staff rows). The 5 app-mode tests cover the send loop only. |
| services/api/tests/messaging/test_parse.py | yes | — | 4 tests. |
| services/api/tests/messaging/test_valet_flow.py | yes | — | 12 tests, 11 retired (by design: the retired valet conversation). |
| services/api/tests/messaging/test_webhook.py | yes | B09-24 | 7 tests, app. Signature checked before persistence; dedupe; secret rotation. |
| services/api/tests/messaging/test_worker.py | yes | — | 10 tests, 1 retired. Step isolation, inbox dead letters, replay command. |
| services/api/tests/ops/__init__.py | yes | — | Empty. |
| services/api/tests/ops/dispatch_helpers.py | yes | B09-14 | `parked_with_request` builds tickets through the retired intake path. |
| services/api/tests/ops/intake_helpers.py | yes | B09-14 | Step-by-step intake, including a valet receipt confirmation the app removed. |
| services/api/tests/ops/test_bootstrap.py | yes | — | 8 tests. Thorough; no credential printed. |
| services/api/tests/ops/test_carryover.py | yes | — | 8 tests, app (+1 in `d0a4fd0`). AT-24/43/58; holds block release. |
| services/api/tests/ops/test_concurrency.py | yes | B09-06, B09-16 | 8 tests, 4 retired. Real threads and connections (`transaction=True`); AT-84 and AT-09/10 in the app. |
| services/api/tests/ops/test_config_retention.py | yes | B09-05, B09-08 | 10 tests, 1 retired. AT-30/40/44/47. The dead-letter replay test is retired; line 141 is weak. |
| services/api/tests/ops/test_constraints.py | yes | — | 9 tests. DB invariants, bypassing services on purpose. |
| services/api/tests/ops/test_demo_data.py | yes | B09-23 | 9 tests. Account count 5 is hard-coded. |
| services/api/tests/ops/test_dispatch.py | yes | B09-08, B09-20 | 17 tests, 12 retired. Lines 48 and 218 cannot fail in app mode. |
| services/api/tests/ops/test_handover.py | yes | B09-02 | 9 tests, 8 retired (AT-15/16/57 code path). The new line-166 test is app mode. |
| services/api/tests/ops/test_incidents_holds.py | yes | B09-01, B09-08, B09-12 | 11 tests, 3 retired. AT-22/41 retired; line 52 cannot fail in app mode. |
| services/api/tests/ops/test_intake.py | yes | B09-14 | 19 tests. Service level, retired step-by-step functions. |
| services/api/tests/ops/test_outage.py | yes | — | 23 tests, 11 retired. Whole-system reconciliation is app mode and thorough. |
| services/api/tests/ops/test_relocation.py | yes | — | 9 tests, 5 retired. App-mode move coverage is in `app/test_operations_app.py`. |
| services/api/tests/ops/test_reports.py | yes | — | 7 tests. AT-29/52. |
| services/api/tests/ops/test_security_regressions.py | yes | B09-05 | 4 tests, 2 retired. Dead-letter organisation scope is tested on staff rows only. |
| services/api/tests/ops/test_shifts.py | yes | — | 19 tests, 1 retired. |
| services/api/tests/ops/test_staffdir.py | yes | B09-19 | 7 tests. A deactivated person's open session is not tested. |
| services/api/tests/recovery/__init__.py | yes | — | Empty. |
| services/api/tests/recovery/test_outbox_real_transactions.py | yes | B09-05 | 5 tests, 4 retired. The cloud parse test patches `urlopen` correctly. |
| services/api/tests/recovery/test_transport_outage.py | yes | B09-05 | 1 test, retired. The only "after recovery, still-true messages sent once" proof. |
| services/api/tests/recovery/test_worker_process.py | yes | B09-05, B09-17, B09-20 | 2 tests, 1 retired. Real process kill and restart (retired); SIGTERM test relies on a sleep. |
| services/api/tests/staging/__init__.py | yes | — | Empty. |
| services/api/tests/staging/test_console_serving.py | yes | — | 3 tests. |
| services/api/tests/staging/test_deploy_check.py | yes | B09-04 | 3 tests. Uses moto; storage reset not in `finally`. |
| services/api/tests/staging/test_deploy_settings.py | yes | — | 2 tests. Subprocess with filtered environment. |
| services/api/tests/staging/test_gunicorn_config.py | yes | — | 3 tests. Access log without query strings; encoded CR/LF regression. |
| services/api/tests/staging/test_media_storage.py | yes | B09-04 | 4 tests. Moto; line 60 builds a client for a real Oracle endpoint, and its reset is skipped if it fails. |
| services/api/tests/test_health.py | yes | — | 6 tests. |
| services/api/tests/test_production_guards.py | yes | B09-20 | 23 tests. Strong: subprocess, `SALLIMHA_ENV_FILE=/dev/null`. Line 121 has a dead first disjunct. |
| services/api/tests/test_schema.py | yes | — | 2 tests. Contract committed and complete. |

## 2. Findings

### B09-01: A safety hold blocking the supervisor's assisted handover is tested nowhere (high, coverage)
- **Evidence:**
  - `ops/services/handover.py:327-328` refuses an assisted handover under a handover hold.
  - Three tests call `assisted_handover`, all retired-marked and none with a hold: `ops/test_incidents_holds.py:68`
    (AT-41), `ops/test_outage.py:93` and `recovery/test_transport_outage.py:50`.
  - The route scan shows `POST /api/tickets/<id>/assisted-handover` is never called by any test.
  - Hold coverage that does exist covers other paths:
    - the valet's own delivery: `app/test_valet_api.py:319`
    - reconciliation: `ops/test_outage.py:302`
    - carryover release: `ops/test_carryover.py:63`
- **Scenario:**
  - Delete lines 327-328 and every test still passes. A supervisor could then hand over a car under an ownership or
    police hold with one tap.
  - Assisted handover is the app's path for a customer without a phone (AT-41) and during a customer-channel outage
    (AT-65).
  - Also untested in the app: the valet's refusal (AT-41), the reason requirement, and the endpoint's serializer and
    scope.
- **Cost:** a protected behaviour ("holds block handover") has no guard on the one handover path a supervisor can take.
- **Fix:** add an app-mode test in `tests/app/` that walks this path:
  1. Make a car READY.
  2. `holds.place_hold(..., blocks_handover=True)`.
  3. `POST /assisted-handover` returns 409 `handover_blocked`. The ticket stays READY, with no `guest.delivered` row
     and no `ticket.delivered` audit.
  4. `clear_hold`, then repeat: 200, DELIVERED.
  5. The same POST by the valet returns 403. By a supervisor of another event it returns 404. A blank reason returns
     `reason_required`.
- **Confidence:** 90.

### B09-02: Custody resolution (AT-57) is not tested in the app; `/withdraw-with-custody` is never called (high, coverage)
- **Evidence:**
  - `console/test_console_api.py:109-112` (`test_withdraw_and_custody_endpoints`) withdraws a **QUEUED** request
    created by `parked_with_request`. Nothing in it is accepted or custodial.
  - The only AT-57 tests are `ops/test_handover.py:125` and `:154`, and the whole file's AT-57 tests are
    retired-marked. Their `accepted()` helper (`:25`) needs a `dispatch_event` offer, which returns `[]` in the app
    (`dispatch.py:128`).
  - The route scan shows `POST /api/tickets/<id>/withdraw-with-custody` is never called by any test.
  - B10's coverage map lists AT-57 as "Covered" via `console/test_console_api.py:109`. That is not correct.
- **Scenario:**
  - In the app, an accepted job is a task created by `take_request` with no offer deadline (`dispatch.py:210-223`), or
    a handed offer that was accepted. Neither shape is ever withdrawn in a test.
  - A regression could let plain `withdraw` release such a job. Example: the `ACCEPTED` guard in
    `retrieval.withdraw_request` sees a state the app's task did not set. The ticket would then read PARKED while a
    valet holds the car and key, and no app-mode test would fail.
  - The custody endpoint's serializer, `open_request` lookup, hook validation and role check run only in production.
- **Cost:** a protected behaviour (custody) is proven only through the retired dispatcher. The app's HTTP path for it
  has zero tests.
- **Fix:** add an app-mode test:
  1. A valet takes the request (`/api/valet/requests/<id>/take`).
  2. The supervisor `POST /withdraw` returns 409 `custody_resolution_required`.
  3. `POST /withdraw-with-custody {zone_code, detail, hook_number, reason}` returns 200.
  4. Check the outcome:
     - The ticket is PARKED at the new place, holding the new hook.
     - The task is RELEASED with `custody_resolved`, and the request is WITHDRAWN.
     - The valet's `work()` shows no task and `can_take` is true.
     - The guest is told.
  5. The same POST by a valet returns 403; by a supervisor out of scope it returns 404.
- **Confidence:** 90.

### B09-03: "No automatic reassignment after acceptance" (AT-13) has no app-mode test (high, coverage)
- **Evidence:**
  - The only test is `ops/test_dispatch.py:175` (`test_accepted_not_reassigned_alert_only`), which is retired-marked.
  - `grep accepted_overdue tests/` finds nothing else.
  - B10 cites `app/test_open_list.py:60` for AT-13. That test checks that a **QUEUED** request is not offered
    automatically; it has no accepted task.
- **Scenario:**
  - App tasks differ from retired ones in exactly the fields the expiry code reads:
    - taken tasks are created without `offer_deadline` or `hard_deadline` (`dispatch.py:212-214`)
    - handed-then-accepted tasks keep the `hard_deadline` set at the offer, because `_apply_acceptance` changes only
      the status and `accepted_at` (`dispatch.py:414-418`); it passes 60 s later
  - Today `expire_offers` selects OFFERED tasks only (`dispatch.py:307`), so the code is correct; the guard is missing.
  - A change to `dispatch.expire_offers`, `relocation.expire_offers` or a worker step could start releasing ACCEPTED
    tasks whose `hard_deadline` has passed. The car would go back on the list while a valet holds it (CLAUDE.md:
    "an accepted job cannot be handed to another person automatically").
  - No app-mode test would fail.
- **Cost:** a protected behaviour is guarded only in a configuration that cannot be deployed.
- **Fix:** add an app-mode test in two variants: a taken job, and a handed offer that was accepted.
  1. Advance `now` by 10 minutes.
  2. Run `worker.run_once` (or `expire_offers`, `relocation.expire_offers` and `raise_alerts` with that `now`).
  3. Assert the task is still ACCEPTED with the same assignee, there is exactly one task for the request, and the
     request is still ACCEPTED.
  4. Assert an `accepted_overdue` alert exists and the open list stays empty for the other valets.
- **Confidence:** 85.

### B09-04: Nothing stops a test run from reaching real WhatsApp or a real bucket (medium, external side effects)
- **Evidence:**
  - Under pytest, `settings.py:41` ignores `.env`, but the process environment still decides:
    - `WHATSAPP_TRANSPORT = _env(..., "fake" if IS_DEV else "cloud")` (`settings.py:300`)
    - `MEDIA_STORAGE = _env("MEDIA_STORAGE", "local")` (`:237`)
  - `tests/conftest.py:14-18` sets only `STAFF_CHANNEL`.
  - `CloudApiTransport.send` posts to `graph.facebook.com` whenever the access token and phone number id are set
    (`transport.py:115-123`).
  - CI pins `WHATSAPP_TRANSPORT: fake` (`ci.yml`), but a local `make test` does not.
  - Dozens of tests call `outbox.send_due` with well-formed numbers such as `+966501234567` and `+447911123456`.
  - Separately, `staging/test_media_storage.py:60-69` and `staging/test_deploy_check.py:49,60` call
    `media.reset_storage()` after their assertions rather than in a `finally` or fixture finalizer.
- **Scenario:**
  - A developer rehearsing staging exports the WhatsApp sender variables in a shell and later runs the suite there.
    Real template messages then go from the business number to strangers.
  - CLAUDE.md forbids side effects "merely to test an integration". It would also damage the number's quality rating.
  - Likewise, `MEDIA_STORAGE=s3` with a bucket name in the environment sends test photos to that bucket.
  - If line 67 or 68 of `test_media_storage.py` fails, the cached client for the Oracle endpoint leaks into later
    tests, together with whatever AWS credentials are in the environment.
- **Cost:** low likelihood; high consequence for real people.
- **Fix:**
  - In `tests/conftest.py`, add a session-scoped autouse fixture that:
    - asserts `settings.ENVIRONMENT == "test"`
    - forces `WHATSAPP_TRANSPORT="fake"` and `MEDIA_STORAGE="local"`
    - patches `urllib.request.urlopen` (and optionally `socket.create_connection`) to refuse non-loopback hosts unless a
      test opts in
  - Make `media.reset_storage()` a fixture finalizer.
- **Confidence:** 80.

### B09-05: Outbox semantics for customer messages are proven on staff rows only (AT-25/26/27/28/51) (medium, coverage)
- **Evidence (answers B10's follow-up):**
  - **Proven only on staff rows (`valet.available_ok`):**
    - AT-25 restart: `messaging/test_outbox.py:29` and `recovery/test_worker_process.py:42` (a real kill and restart).
    - AT-26 lost response, never resent: `messaging/test_outbox.py:40`, `recovery/test_outbox_real_transactions.py:38`, and the
      operator replay API at `console/test_phase2_api.py:226`.
    - Crashed lease: `messaging/test_outbox.py:51`.
    - AT-27 out of order: `messaging/test_outbox.py:85` and `:100`.
    - AT-28 window: `messaging/test_outbox.py:112`.
    - AT-51 dead letter and replay once: `messaging/test_outbox.py:71`, `ops/test_config_retention.py:115`.
    - Dead-letter organisation scope: `ops/test_security_regressions.py:24,36`.
    - Long outage: `messaging/test_outbox.py:123`; recovery: `recovery/test_transport_outage.py:50`.
    - All of these are retired-marked, because `outbox.enqueue(staff=...)` returns `None` in the app (`outbox.py:50`).
  - **App mode:**
    - `app/test_message_status.py:91-100` shows "unknown" but never runs a second `send_due`, so "never resent" is
      unproven for guest rows.
    - `:43-56` applies statuses in order only.
    - `messaging/test_catalogue_contract.py:93` proves template mode for a first message only.
    - `messaging/test_outbox.py:177-232` covers the send loop on guest rows (good).
  - **Guest-only branches with no test:**
    - The `guest:<phone_hash>` party key in `choose_mode` (`outbox.py:69-72,84-89`): session mode after the guest
      writes, and no carry-over to a corrected number's new binding.
    - The `Q(ticket__event__org=org)` branch of `opening.dead_letters` (`opening.py:46`), the only branch used in the
      pilot.
    - Guest hooks on a "failed" status after "read".
- **Scenario:**
  - A regression in the guest party key would send free-form text outside the 24-hour window, and Meta rejects it.
  - Breaking the ticket branch of `dead_letters` would let an admin list and replay another organisation's customer
    message.
  - These tests also disappear with the retired code (decision V1 keeps it only for its tests).
- **Cost:** the protected "outbox delivery semantics" are proven on a message class the pilot never sends.
- **Fix:**
  - Re-point the ten `test_outbox.py` tests to `_guest_rows` (already at `messaging/test_outbox.py:152`) or to ticket-bound guest
    rows, and drop the marker. The code under test is channel-independent.
  - Add the guest-specific tests:
    - Window: no inbound → template; after `note_inbound(binding=...)` → session; after a correction → template for the
      new binding.
    - Cross-organisation `replay_dead_letter` on a ticket row → `forbidden`.
    - "read" then "failed" on `guest.ticket` → status READ, no `guest_message_failed` alert.
    - An app-mode copy of the killed-worker test with a queued `guest.ticket`.
- **Confidence:** 85.

### B09-06: No app-mode race test for accept versus lapse, hand versus take, or delivery versus a new hold (medium, concurrency)
- **Evidence:**
  - AT-11's real race is `ops/test_concurrency.py:107`, which is retired-marked and uses `accept_task` with a WhatsApp
    payload.
  - The app's `accept_offer` versus `expire_offers` is exercised only sequentially: `app/test_valet_api.py:183-198`
    and `app/test_offer_shown.py:88-107`.
  - `dispatch.offer_request_to` (`dispatch.py:231-252`) and `take_request` (`:182-228`) contend for the same
    ticket → request locks, and nothing races them.
  - `handover.deliver` versus `holds.place_hold` is not raced either. B01-02 fixed the lock order there and tested it
    sequentially (`ops/test_incidents_holds.py:133`).
- **Scenario:**
  - A lock-order change could let a handed offer be accepted after `expire_offers` released it, giving two live tasks
    (caught by a constraint, as a 500) or an accept on a released task.
  - A supervisor's hand and a valet's take could both succeed.
  - A hold could be confirmed for a car being delivered at that moment.
  - The open-list race (AT-84) is covered; these app-specific ones are not.
- **Cost:** CLAUDE.md requires a locked transaction with one winner for each of these.
- **Fix:** three unmarked `_race` tests in `ops/test_concurrency.py`:
  - `accept_offer(valet, task.id, now=hard_deadline)` versus `expire_offers(hard_deadline + 1 ms)`: exactly one of
    "accepted" or 1; the task status is consistent.
  - `take_request(b, req.id)` versus `offer_request_to(sup, ticket, c)`: exactly one live task.
  - `deliver(valet, task.id)` versus `place_hold(sup, ticket, blocks_handover=True)`: either "delivered" and the hold
    is refused with `invalid_state`, or "blocked" and the ticket stays READY.
- **Confidence:** 85.

### B09-07: AT-38's assertion cannot fail; the guest copy rules have no test (medium, assertion quality)
- **Evidence:**
  - `messaging/test_guest_flow.py:53`: `assert msg is not None and "إحضار مركبتك" not in msg.template`.
    `MessageOutbox.template` is the key `"guest.queued"` (`messaging/models.py:51`, `messaging/catalogue.py:21`), so
    Arabic text can never appear in it.
  - `messaging/test_catalogue_contract.py:13-19` checks placeholders only.
  - No test renders guest copy and checks "queued never claims retrieval", "no ETA" or "identifiers isolated LTR".
  - Nothing in `messaging/` inserts bidi isolation marks. DESIGN.md:63 states the rule for UI spans, and
    `docs/09_Traceability_Matrix.md:55` marks R-19 "mock". Whether WhatsApp text needs isolation is for B05 or the
    owner; I report only the missing test.
- **Scenario:** the queued copy could be changed to "your car is on its way" (or to include "5 minutes") with no test
  failing, while AT-38 counts as covered.
- **Cost:** a customer-facing truthfulness rule in docs/06 is unguarded.
- **Fix:**
  - Replace line 53 with assertions on `render_text("guest.queued", lang, {...})` for both languages.
  - Add a parametrised test over every `guest.*` message in `MESSAGES` that:
    - refuses ETA patterns (digits followed by دقيقة/دقائق/min, "ETA")
    - forbids retrieval-started wording in `guest.queued`, `guest.early_request` and `guest.duplicate`
  - Add an isolation check once B05 or the owner decides the rule for plain-text messages.
- **Confidence:** 95.

### B09-08: Tests written for the automatic dispatcher cannot fail in app mode (medium, assertion quality)
- **Evidence:** `dispatch_event` returns `[]` at once in the app (`dispatch.py:128`), and these tests are unmarked, so they
  reach the dispatcher only under `SALLIMHA_TEST_ALL_LEGACY=1`, which CI does not set:
  - `ops/test_dispatch.py:48-57` (AT-07): delete the `make_busy` loop (`:53-54`) and it still passes.
    `dispatch_event(...) == []` and an unchanged `requested_at` hold whether valets are free or busy.
  - `ops/test_dispatch.py:218-224`: `dispatch_event(...) == []` is true whatever the state; only the
    `WAITING_FOR_PARKING` check means anything.
  - `ops/test_incidents_holds.py:52-58` (`test_dispatch_hold_keeps_request_queued`):
    - `dispatch_event == []` and `state == "QUEUED"` hold with or without the hold.
    - The last line only proves that `place_hold` wrote a row. The dispatch-blocking effect is untested here (the app's
      equivalent is `app/test_open_list.py:114`).
  - `ops/test_config_retention.py:141-145`: the offer stays OFFERED whether or not a timing change rewrote its
    deadlines, and `hard_deadline` is never compared (contrast `:24`, which does compare).
  - `recovery/test_worker_process.py:73` (retired): `req.requested_at <= timezone.now()` is always true. "Original age
    preserved" needs an equality check against the stored value.
- **Scenario:** each test is counted as AT coverage (AT-07, hold blocks dispatch, AT-40), but would pass if the
  behaviour were removed.
- **Cost:** false confidence in the coverage map.
- **Fix:**
  - Mark the dispatcher assertions `whatsapp_staff`, or rewrite them for the app:
    - AT-07: every valet busy → each `work()` has `can_take` false, and the supervisor live queue shows the request
      with `elapsed_s` from the original `requested_at`.
    - Hold blocks dispatch: covered by `app/test_open_list.py:114`; delete the duplicate.
    - Line 141: assert `hard_deadline` and `offer_deadline` are unchanged.
    - `recovery/test_worker_process.py:73`: compare to the stored `requested_at`.
- **Confidence:** 95.

### B09-09: Repeat taps, an early delivery and resource release are untested in the app's handover (medium, coverage)
- **Evidence:**
  - `app/test_valet_api.py:157` is titled "never register or deliver twice", but it repeats only intake and take.
    `grep duplicate tests/app` finds only `take`.
  - These branches of `handover.deliver` have no app-mode test:
    - the duplicate branch (`handover.py:148-149`)
    - the stale-unless-READY branch (`:150-151`)
  - These outcomes of an app delivery are never asserted:
    - the key hook released
    - the request COMPLETED and the task COMPLETED
    - the valet free again
  - `finalize_delivery` is shared, but its release is asserted only in the retired `ops/test_handover.py:51`.
  - A repeated `ready` (`mark_ready_by`) is not tested either.
- **Scenario:**
  - A refactor of `deliver` could let a second tab's Delivered (new idempotency key) send a second rating prompt.
  - It could let Delivered be accepted from RETRIEVING (before Ready), or stop releasing the hook. A leaked hook blocks
    that hook at the venue, across events, until an admin intervenes.
- **Cost:** AT-60 lists ready and delivered explicitly; AT-15 requires "closes once and releases resources".
- **Fix:** extend the app tests:
  - `deliver` before `ready` returns 409 `stale` and the ticket stays RETRIEVING.
  - `ready` twice with new keys: the second is `duplicate`, with one `guest.car_ready`.
  - `deliver` twice: the second is `duplicate`, with one `guest.delivered` and one `ticket.delivered` audit.
  - After delivery: `KeyOccupancy` released with `delivered`, request and task COMPLETED, the valet's `can_take` true.
- **Confidence:** 90.

### B09-10: A number correction while a request is waiting is never followed by a take (medium, coverage)
- **Evidence:**
  - `retrieval._reissue` moves open requests to the new binding with
    `RetrievalRequest.objects.filter(..., state__in=OPEN_REQUEST_STATES).update(binding=binding)`.
  - `take_request` returns `gone` if the request's binding is revoked (`dispatch.py:207`).
  - No test corrects the number while a request is QUEUED or WAITING and then takes it. The corrections in
    `messaging/test_guest_flow.py:113`, `app/test_message_status.py:111` and `app/test_handover_without_code.py:42`
    have no open request, or one that is already accepted.
- **Scenario:**
  - Delete the re-binding line and every test passes.
  - In production the car stays on every valet's list, but each take answers "taken by someone else". The customer
    waits until a supervisor notices.
- **Cost:** a silent stall on a common path (wrong number fixed while the customer waits).
- **Fix:** add an app-mode test:
  1. Park, then request.
  2. The supervisor `POST /correct-phone`.
  3. A valet takes the request: `taken`.
  4. `guest.accepted` goes to the new binding, and the old binding's tokens are revoked.
  5. Cover the WAITING_FOR_PARKING variant too.
- **Confidence:** 90.

### B09-11: AT-54 in the app: withdrawing a handed (OFFERED) request is untested (medium, coverage)
- **Evidence:**
  - `messaging/test_guest_flow.py:128` and `console/test_console_api.py:109` withdraw QUEUED requests only.
  - The `supersede_offer` path of `retrieval.withdraw_request` is never reached in the app.
- **Scenario:**
  - The offer could stay on the valet's screen, or keep the valet reserved, after the supervisor withdrew it.
  - A later accept could then move a car whose request is WITHDRAWN.
- **Cost:** AT-54 requires the offer to be superseded and the reservation released.
- **Fix:** add a test:
  1. `offer-to` valet A, then `POST /withdraw`.
  2. The task is RELEASED, and A's `work()` shows no offer.
  3. `POST /accept` by A returns 409 `stale`.
  4. A can take another request, the request is WITHDRAWN, and `guest.withdrawn` is queued.
  5. A new guest request creates a fresh QUEUED request.
- **Confidence:** 90.

### B09-12: AT-22 in the app: "an incident alone does not block handover" is untested (medium, coverage)
- **Evidence:**
  - `ops/test_incidents_holds.py:34` is retired and goes through `complete_handover`.
  - The app's `handover.deliver` is a separate function. Its "hold blocks" half is tested (`app/test_valet_api.py:319`);
    its "incident does not block" half is not.
- **Scenario:** a change making `deliver` refuse when any incident is open would strand cars behind every routine
  damage note. The opposite rule is a non-negotiable in CLAUDE.md, and no app test would fail.
- **Cost:** half of an acceptance test, on the app's own code path.
- **Fix:** add an app-mode test:
  1. Make a car READY.
  2. The supervisor `POST /open-incident {category: damage}`.
  3. The ticket stays READY and `handover_blocked` is false in `work()`.
  4. `POST /deliver` returns 200.
- **Confidence:** 90.

### B09-13: Scope and permission on mutations rest on one cross-event test; 6 routes are never called and 11 only in retired-marked tests (medium, coverage)
- **Evidence:**
  - The cross-event refusal for a ticket mutation is tested once: cancel, at `console/test_console_api.py:50`.
  - Every ticket command shares `scoped_ticket` (`console/common.py:104`) through `TicketCommand.post`
    (`console/views.py:234-238`), so the current risk is structural, not present.
  - **Never called by any test:** `withdraw-with-custody`, `assisted-handover`, `confirm-receipt`, `except-intake`,
    `relay-custody-ack`, `events/<id>/reconcile-intake`.
  - **Called only inside retired-marked tests** (decorators and module constants included in the check): the POST
    routes `clear-hold`, `relocate-complete`, `release-carryover`, `staff/<id>/reactivate`,
    `ops/dead-letters/<id>/replay`, `config/retention`, `config/templates`, `retention/apply`,
    `outages/whatsapp/end` and `events/<id>/outages/report`, and the GET route `events/<id>/people`.
    `GET /api/outages` is reached in app mode only as a valet refusal (`app/test_valet_api.py:293-296`).
  - On the valet side, `custody-ack` and `moved` by a valet other than the receiver or mover are untested in the app.
- **Scenario:**
  - A new command view that looks up its ticket with `Ticket.objects.get` rather than through `TicketCommand` would
    pass every test.
  - So would a role check removed from a never-called endpoint.
- **Cost:** CLAUDE.md requires scope enforced "on every object lookup" and permissions rechecked "on every mutation".
- **Fix:**
  - Add one parametrised test over every POST route in `console/urls.py` that takes a ticket or event id (built from
    the URL resolver, so new routes are included automatically). For each:
    - a supervisor of another event gets 404 and a valet gets 403
    - neither writes an `AuditEvent` or changes ticket state
  - Add valet-side 404 checks for `custody-ack` and `moved`.
- **Confidence:** 85.

### B09-14: The shared fixtures build tickets through the retired intake, including a receipt confirmation the app removed (medium, fixture fidelity)
- **Evidence:**
  - `ops/intake_helpers.py:8-29` calls `register_vehicle`, `set_guest_phone`, `confirm_guest_phone`,
    `confirm_guest_receipt(valet, ticket, True)` (`:23`), `record_vehicle` (free text), `record_location` and
    `complete_parking`.
  - The valet app uses `intake.register_with_guest` and `intake.park` instead (`console/views_valet.py:154,243`).
  - The valet receipt endpoint is gone (`app/test_message_status.py:39`), and AT-73 says CONFIRMED_IN_PERSON is
    "never set automatically".
  - 23 test modules outside `tests/app` build their tickets with `park`, `register_and_confirm`, `through_photos` or
    `dispatch_helpers.parked_with_request`.
- **Scenario:**
  - Most ops, console and recovery tests start from tickets the app never produces:
    - contact state CONFIRMED_IN_PERSON
    - a plate parsed from free text, with `plate_kind` left blank ("kind stays unknown", `ops/services/intake.py:304`)
    - no catalogue make or model
  - Behaviour keyed on those fields can differ from production without any test noticing. Examples: the
    resend/correct actions, duplicate detection and search.
- **Cost:** results are less representative than they look.
- **Fix:**
  - Add an `app_parked()` helper (`register_with_guest` + `attach_intake_media` + `start_parking` + `intake.park`, or
    the API helpers in `app/test_valet_api.py`) and make it the default in `intake_helpers`/`dispatch_helpers`.
  - Keep the step-by-step helper only for retired-marked tests.
- **Confidence:** 75.

### B09-15: AT-49 (no phones, codes or tokens in logs) is unit-tested on the filter only (medium, coverage)
- **Evidence:**
  - `core/test_masking.py` builds `MaskingFilter()` and `MaskingFormatter()` directly.
  - No test checks that `settings.LOGGING` attaches them to the handlers that run.
  - No test captures logs over a full journey. This is the backend side of B10-11.
- **Scenario:** a logging config change that drops the filter from the root handler leaks every phone that
  `log.exception` prints (for example `outbox.py`'s exception paths), and no test fails.
- **Cost:** AT-49 is a release-gate scenario.
- **Fix:** add a test that:
  - runs `app/test_valet_api`'s journey plus one forced transport exception
  - captures through the configured handler's formatter (not `caplog`'s default)
  - asserts no E.164 number, setup code, `v1:` token or six-digit code appears
- **Confidence:** 85.

### B09-16: The race harness is single-shot, can hang, and cannot tell the lock from the constraint (low, concurrency)
- **Evidence:**
  - `ops/test_concurrency.py:19-37` and `console/test_login_throttle.py:98` use `threading.Barrier(n)` with no
    timeout and `join()` with no timeout.
  - Each race runs once, with two threads.
  - In `take_request` a lost race is also caught by the one-live-task-per-ticket constraint and mapped to `gone`
    (`dispatch.py:215-218`). So `test_two_valets_take_the_same_request_and_exactly_one_gets_it` (`:76`) proves the
    outcome but not the lock.
- **Scenario:**
  - A thread that dies before the barrier leaves the others blocked, so CI hangs instead of failing.
  - A run where the two transactions did not overlap passes whether or not the locking works.
- **Cost:** low (the outcomes are the protected behaviour); some proof value lost.
- **Fix:**
  - Use `Barrier(n, timeout=10)` and `join(timeout=30)`, and fail if a thread is still alive.
  - Repeat each race about 20 times (parametrise).
  - For the lock itself, hold `SELECT ... FOR UPDATE` on the request in a second connection and assert the other
    caller waits, then gets `gone`.
- **Confidence:** 80.

### B09-17: Tests that depend on the wall clock or a sleep (low, flakiness)
- **Evidence:**
  - `recovery/test_worker_process.py:90`: `time.sleep(3)`, then SIGTERM.
    - On a slow start the signal can arrive before the handler is installed; exit -15 ≠ 0 is a flaky failure.
    - Or it arrives before the first failed pass, which passes without proving B05-18.
  - `recovery/test_worker_process.py:32-38`: `_wait_for` uses up to 15 s of real time (retired test).
  - `core/test_masking.py:90-94`: under 1.0 s of wall clock for 100 kB.
- **Scenario:** intermittent CI failures, or a pass that proves nothing.
- **Cost:** low.
- **Fix:**
  - Wait for evidence that the worker is in its error path (a stderr line, or a heartbeat column showing `failing`)
    before sending SIGTERM.
  - Use an operation count, or a generous bound with a comment, for the masking timing.
- **Confidence:** 75.

### B09-18: The AT-31 test mocks the whole service, so a partly written failure is never exercised (low, over-mocking)
- **Evidence:** `console/test_outage.py:21` replaces `intake.cancel_ticket` with a function that raises
  `OperationalError` before any write.
- **Scenario:** a view that commits part of its work and then fails (an audit written, then the outbox insert fails)
  would still answer 503 here. The non-negotiable "acknowledged ⇒ durably committed, nothing half-done" is not proven.
- **Cost:** low; the 503 mapping and the idempotency-key behaviour are proven.
- **Fix:** raise `OperationalError` from inside the service after its first write (patch `outbox.enqueue` or `audit`).
  Then assert the ticket state is unchanged, no `ticket.cancel` audit exists, no outbox row exists, and the retry with
  the same key succeeds.
- **Confidence:** 70.

### B09-19: A deactivated valet's open session is not tested (low, coverage)
- **Evidence:**
  - `staffdir.deactivate` raises `session_epoch` and deactivates the user (`ops/services/staffdir.py:207-212`).
  - The tests check only a **new** sign-in (`ops/test_staffdir.py:71`, `app/test_roles_and_onboarding.py:224`).
  - Session ending is tested for promotion (`console/test_mfa.py:79`), resets (`app/test_roles_and_onboarding.py:203`)
    and controlled access, but not for deactivation.
- **Scenario:** dropping the epoch bump would let a dismissed valet's phone keep taking cars until the session expires.
- **Cost:** low (the code is correct today).
- **Fix:**
  1. Sign the valet in with `login_as` and confirm `work()` returns 200.
  2. Deactivate the valet.
  3. `GET /api/valet/work` and `POST take` are refused with 403 and change nothing (assert the code once it is
     confirmed: `session_staff` returns None for a stale epoch, `console/common.py:32-39`).
- **Confidence:** 85.

### B09-20: Assertions and tests that cannot fail (low, assertion quality)
- **Evidence:**
  - `core/test_key_rotation.py:129`: `assert CollectionCode is not None`.
  - `test_production_guards.py:121`: the first disjunct (`split()[:2] == ["staging", ""]`) is never true, because
    `split()` yields no empty strings. Line 122 carries the check.
  - `console/test_console_api.py:36-41` and `ops/test_dispatch.py:213-215` check that names such as
    "assign"/"dispatch" are absent. Both pass while `offer-to` exists (approved, ADR-0014), and both would pass for any
    manual-dispatch control named otherwise.
  - Also `recovery/test_worker_process.py:73` (see B09-08).
- **Scenario:** none of these can detect a regression.
- **Cost:** low.
- **Fix:**
  - Delete line 129, and drop the dead disjunct at line 121.
  - For AT-59, assert behaviour instead: a supervisor can create a RETRIEVAL task only through `offer-to`, and only for
    a QUEUED request. That is already covered in `app/test_open_list.py:148-230`, so delete the name checks.
- **Confidence:** 95.

### B09-21: Retired-marked tests also carry coverage that does not depend on the channel (low, maintainability)
- **Evidence:**
  - `console/test_phase2_api.py:47` and `:154` are marked because they make one WhatsApp tap or enqueue one staff dead
    letter. Their HTTP coverage of the following is not channel-specific:
    - `clear-hold`
    - `relocate-complete`
    - `release-carryover`
    - the empty-carryover check
    - `config/retention`
    - `config/templates`
    - `retention/apply`
    - `reactivate`
  - `core/test_key_rotation.py:66` holds the only proof that `rotate_keys --apply` rewrites the following, and that
    previous keys can then be removed. It is marked only for its final `say(valet)`. The new app-mode test at `:132`
    covers only the conversation merge:
    - the MFA secret
    - outbox `to_phone_enc`
    - `Conversation` data
    - collection-code verifiers
  - `messaging/test_full_journey.py:25` is the only journey that runs `worker.run_once`.
- **Scenario:**
  - Removing the retired flow deletes this coverage with it.
  - Meanwhile it runs only with `STAFF_CHANNEL=whatsapp`, which cannot be deployed.
- **Cost:** key-rotation loss would be data loss (secrets unreadable after old keys are removed).
- **Fix:**
  - Split each test so the retired step is the only marked part.
  - Add an app-mode journey that calls `worker.run_once` between steps.
- **Confidence:** 85.

### B09-22: The TRUNCATE test models a deployed connection as `'off'`, not unset (low, fidelity)
- **Evidence:**
  - `core/test_audit.py:40` runs `SET LOCAL sallimha.allow_truncate = 'off'`, with the comment "what a deployed
    connection has: nothing set".
  - The trigger allows only `= 'on'` (`core/migrations/0008_audit_no_truncate.py:13`).
- **Scenario:**
  - A trigger rewritten as `<> 'off'` would still pass this test.
  - On a deployed connection the setting is NULL, so TRUNCATE would then be allowed.
- **Cost:** low.
- **Fix:** use `SET LOCAL sallimha.allow_truncate = ''`, the nearest state a session that started with `on` can reach,
  and keep the `test_production_guards.py:173` check that deployed connections never set it.
- **Confidence:** 60.

### B09-23: Brittle constants, duplicates and test modules used as libraries (low, maintainability)
- **Evidence:**
  - **Hard-coded constants:**
    - catalogue size `== 101` (`app/test_vehicle_catalogue.py:116`)
    - 5 demo accounts (`ops/test_demo_data.py:40` and others)
    - `delay_threshold_s == 240` (`app/test_operations_app.py:300`)
  - **Duplicate pairs:**
    - `console/test_console_api.py:30` and `app/test_valet_api.py:297`
    - `console/test_console_api.py:124` and `app/test_roles_and_onboarding.py:97`
    - `app/test_two_jobs.py:40` and `app/test_open_list.py:104`
  - **Test modules used as libraries:**
    - `tests/app/test_valet_api.py` supplies helpers to 9 modules
    - `tests/ops/test_handover.py` and `test_relocation.py` supply helpers to others
- **Scenario:**
  - Changing seed data or a default breaks unrelated tests.
  - Moving or renaming a test file breaks its importers.
- **Cost:** low.
- **Fix:**
  - Derive counts from the source data (`len(catalogue JSON)`, the seed's account list) and defaults from
    `dispatch.timings`.
  - Move the shared helpers to `tests/app/helpers.py`, and delete the duplicates.
- **Confidence:** 90.

### B09-24: The webhook handshake and malformed signed payloads are untested (low, coverage)
- **Evidence:**
  - The GET branch of `messaging/webhook.py:62-68` is never called. Untested cases:
    - the right token returns the challenge
    - a wrong or absent token returns 403
    - an empty `WHATSAPP_VERIFY_TOKEN` always returns 403
  - The 400 branch for malformed signed JSON (`:74-76`) is never hit.
  - `test_webhook_view_accepts_signed_payload` (`messaging/test_webhook.py:67`) does not assert the row was stored
    before the 200.
  - Duplicate deliveries arriving concurrently are not raced.
- **Scenario:** a regression that answered the handshake with an empty token configured, or acknowledged malformed
  bodies, would pass.
- **Cost:** low; signature checking and deduplication are covered.
- **Fix:** three small tests for the view's GET and 400 branches, plus `WebhookInbox.objects.count() == 1` after the
  200.
- **Confidence:** 90.

### B09-25: AT-23 in the app: only POOR, through a direct service call on a ticket marked delivered by hand (low, coverage)
- **Evidence:**
  - `ops/test_incidents_holds.py:113` calls `record_rating` directly after `Ticket.objects.update(state="DELIVERED")`.
  - EXCELLENT and OKAY routing is retired-only (`messaging/test_guest_flow.py:152`).
  - No app test taps the `guest.delivered` rating button. Praise is not sent in the app (`outbox.py:50`; B10-12).
- **Scenario:** a broken rating token or routing after a real app delivery would pass.
- **Cost:** low.
- **Fix:** extend the app journey (`app/test_valet_api.py:88`):
  1. Tap `rate_excellent` and `rate_poor` from the `guest.delivered` row.
  2. Assert one Rating, with the delivering valet.
  3. Poor → complaint incident and alert; excellent → no alert.
- **Confidence:** 85.

### B09-26: The upload size cap is untested on the app's routes (low, coverage)
- **Evidence:**
  - The cap before read is proven only on the retired relay (`console/test_outage_api.py:121`).
  - The service-level cap is tested at `ops/test_intake.py:95-101`.
  - The valet's `POST /api/valet/tickets/<id>/photo` refuses on the declared size before reading
    (`console/views_valet.py:219-220`), and no test sends it an oversize file.
  - The relay route's check is proven only in the retired configuration (outage declared rather than assist mode).
- **Scenario:** removing lines 219-220 of `console/views_valet.py` (reading the whole upload into memory first) would pass every test.
- **Cost:** low.
- **Fix:** an app test with `settings.MEDIA_MAX_BYTES = 1024` and a 5 kB file that expects 409 `media_too_large` and
  no Media row.
- **Confidence:** 85.

### B09-27: The `demo_totp` refusal and access to the simulator endpoints are untested (low, coverage)
- **Evidence:**
  - `ops/management/commands/demo_totp.py:17` refuses outside local/test, and no test calls it.
  - `/api/dev/sim/*` is tested with a supervisor only (`console/test_simulator_api.py`). There is no test of an
    anonymous user or a valet calling it in a development build.
- **Scenario:** dropping the `demo_totp` guard would print a demo admin code on a deployed host.
- **Cost:** low (the demo second factor is detected by `deploy_check`).
- **Fix:** `settings.IS_DEV = False`, then `call_command("demo_totp")` raises `CommandError`. A signed-out user gets 403
  on `/api/dev/sim/phones`.
- **Confidence:** 85.

### B09-28: `test_two_jobs.py` "accept" calls hit a task that is already accepted (low, test clarity)
- **Evidence:**
  - `give_job` (`app/test_two_jobs.py:33-37`) uses `take_request`, so the task is already ACCEPTED.
  - The following `POST /accept` calls exercise the duplicate path, and the variable is misleadingly named `offer`:
    `:45`, `:55`, `:94` and `:110`.
- **Scenario:** a reader takes these as acceptance tests. If `accept` on an ACCEPTED task ever returned 409, four
  unrelated tests would fail.
- **Cost:** low.
- **Fix:** drop the `accept` posts (or assert `{"outcome": "duplicate"}` once, deliberately) and rename `offer` to
  `task`.
- **Confidence:** 90.

### B09-29: `test_locks.py` opens the database without the `db` fixture (low, isolation)
- **Evidence:** `core/test_locks.py:13-15` calls `django_db_blocker.unblock()` without requesting `db`.
  `lock_event` raises before any query today (`core/locks.py:8-9`).
- **Scenario:**
  - The test could be run alone, before the test database was set up.
  - If `lock_event` ever ran SQL first, it would then reach the configured database (a developer's local data)
    instead of `test_*`.
- **Cost:** low.
- **Fix:** request `db` (or `transactional_db`) and run the call outside `atomic` with `transaction=True`. Or assert on
  `connection.in_atomic_block` without unblocking.
- **Confidence:** 60.

## 3. Coverage map

"App" means a test that runs with `STAFF_CHANNEL=app` (unmarked). "Retired" means it is marked `whatsapp_staff`: it
runs in CI, but only in the retired channel.

### Protected behaviour
| Behaviour | App-mode tests | Retired-only | Gaps |
|---|---|---|---|
| Queue fairness (oldest first) | `app/test_open_list.py:135-142` (the older request is created second, so the order is by `requested_at`); `console/test_console_api.py:62` (supervisor queue) | `ops/test_dispatch.py:61` (AT-32 automatic offers) | — |
| One winner when taking (real concurrency) | `ops/test_concurrency.py:76` (two valets, threads and separate connections, `transaction=True`); `app/test_open_list.py:67` (sequential HTTP) | `ops/test_concurrency.py:52` | Hand versus take; accept versus lapse (B09-06); lock not distinguished from constraint (B09-16) |
| One live job + one live registration per valet | `ops/test_constraints.py:24` (DB); `ops/test_concurrency.py:62,143` (real); `app/test_two_jobs.py` | `ops/test_concurrency.py:90,162` | Two concurrent registrations by one valet (DB constraint only) |
| One open request per ticket | `ops/test_constraints.py:43` (DB); `ops/test_concurrency.py:129` (4 real threads); `messaging/test_guest_flow.py:37` | — | — |
| Custody: no automatic reassignment after acceptance | `app/test_operations_app.py:71` (manual transfer needs acknowledgement); `ops/test_handover.py:166` (new: unacknowledged transfer alerts) | `ops/test_dispatch.py:175` (AT-13); `ops/test_handover.py:125,154` (AT-57) | **B09-03, B09-02** |
| Append-only audit | `core/test_audit.py:18,25,33` (triggers on UPDATE, DELETE, TRUNCATE); `test_production_guards.py:173` | — | B09-22; role grants verified manually only (progress.md) |
| Webhook signature + inbound idempotency | `messaging/test_webhook.py:15-58` (rejected before persistence; dedupe by event key; secret rotation); `messaging/test_worker.py` (inbox order, dead letters, replay) | — | Handshake and malformed bodies (B09-24) |
| Outbox delivery semantics | `messaging/test_outbox.py:177-232` (send loop); `app/test_message_status.py`; `app/test_operations_app.py:251` (OBSOLETE after outage) | `messaging/test_outbox.py:21-146`; `recovery/*` | **B09-05** |
| Handover blocked by a safety hold | `app/test_valet_api.py:319` (valet delivery); `ops/test_outage.py:302` (reconciliation); `ops/test_carryover.py:63` (release) | `ops/test_incidents_holds.py:34` (code path) | **B09-01** (assisted handover); races (B09-06) |
| Scope and permission on every mutation | `console/test_console_api.py:50`; `app/test_open_list.py:123,185,214`; `app/test_valet_api.py:277,297,306`; `app/test_zones.py:67`; `console/test_phase2_api.py:144,204` | several HTTP routes (B09-13) | **B09-13** |
| Demo/simulator never available when deployed | `test_production_guards.py:30-60,190` (subprocess: simulator, fake transport, routes, development secrets); `ops/test_demo_data.py` (`deploy_check` FAILs on demo data); `test_production_guards.py:200` (`seed_demo --reset` refuses a remote database) | — | `demo_totp` (B09-27) |

### Acceptance tests
| AT | App-mode evidence | Retired-only | Status |
|---|---|---|---|
| 01, 75 | `core/test_phone.py`; `app/test_intake_entry.py:43-57` | — | Covered |
| 02 | `app/test_valet_api.py:96-99`; `ops/test_intake.py:42` | — | Covered |
| 03 | `app/test_valet_api.py:225`; `ops/test_intake.py:70` (service) | — | Partial: `/except-intake` never called (B09-13) |
| 04 | `messaging/test_guest_flow.py:28`; `app/test_valet_api.py:245` | — | Covered |
| 05, 06, 32 | `app/test_open_list.py:41,142` (ADR-0014 wording) | `ops/test_dispatch.py:26,37,61` | Covered (app) |
| 07 | pieces: `app/test_open_list.py:89`, `console/test_console_api.py:62` | — | Partial; `ops/test_dispatch.py:48` cannot fail (B09-08) |
| 08, 84 | `ops/test_concurrency.py:76` (real) | `:52` | Covered |
| 09, 85 | `ops/test_concurrency.py:62,143`; `app/test_two_jobs.py` | `:90` | Covered |
| 10 | `ops/test_concurrency.py:129`; `messaging/test_guest_flow.py:37` | — | Covered |
| 11 | sequential only: `app/test_valet_api.py:183`, `app/test_offer_shown.py:88` | `ops/test_concurrency.py:107` | **Gap (B10 follow-up 1 confirmed): B09-06** |
| 12 | `app/test_valet_api.py:183` (lapse, age kept), **`:215` (decline of a handed request: covered, correcting B10)**, `app/test_open_list.py:165` | `ops/test_dispatch.py:113,134` | Covered; alert after repeated lapses untested in app |
| 13 | none (`app/test_open_list.py:60` is a queued request) | `ops/test_dispatch.py:175` | **Gap: B09-03 (corrects B10)** |
| 14 | `app/test_operations_app.py:71-88` (old assignee's ready refused) | `ops/test_handover.py:96` | Covered for ready; a late deliver is not tested |
| 15, 87 | `app/test_valet_api.py:88,319`; `app/test_handover_without_code.py` | `ops/test_handover.py:51` | Partial: release, duplicates (B09-09) |
| 16 | `messaging/test_guest_flow.py:56,65,85` | `ops/test_handover.py:75` | Covered |
| 17 | `messaging/test_guest_flow.py:113`; `app/test_corrections.py:74`; `app/test_message_status.py:111` | `ops/test_handover.py:144` | Covered; correction with a waiting request (B09-10) |
| 18 | `messaging/test_guest_flow.py:91` | — | Covered |
| 19 | `ops/test_shifts.py:58`; `ops/test_staffdir.py:59`; `app/test_two_jobs.py:89,140` | — | Covered; open session after deactivation (B09-19) |
| 20 | `ops/test_incidents_holds.py:18`; `console/test_phase2_api.py:30`; `ops/test_reports.py:83` | — | Covered |
| 21 | `console/test_console_api.py:50,143`; `console/test_phase2_api.py:204`; `app/test_open_list.py:123` | — | Covered; breadth (B09-13) |
| 22 | hold half: `app/test_valet_api.py:319` | `ops/test_incidents_holds.py:34` | **Gap (B10 follow-up 2 confirmed): B09-12** |
| 23 | POOR only, by service call (`ops/test_incidents_holds.py:113`) | `messaging/test_guest_flow.py:152` | Gap (B09-25, B10-12) |
| 24 | `ops/test_carryover.py:17`; `ops/test_intake.py:156-202` | — | Covered |
| 25 | guest rows sent: `app/test_message_status.py:49` | `messaging/test_outbox.py:29`; `recovery/test_worker_process.py:42` | **Restart: retired only (B10 follow-up 3): B09-05** |
| 26 | "unknown" shown: `app/test_message_status.py:91`; only a sent message can be unknown: `messaging/test_outbox.py:177` | "never resent": `messaging/test_outbox.py:40`, `recovery/test_outbox_real_transactions.py:38`, `console/test_phase2_api.py:226` | **Partial: B09-05** |
| 27 | in-order statuses only: `app/test_message_status.py:43` | `messaging/test_outbox.py:85,100` | **Gap: B09-05** |
| 28 | first message is a template: `messaging/test_catalogue_contract.py:93` | `messaging/test_outbox.py:112` (staff party) | **Partial: B09-05** |
| 29 | `ops/test_reports.py:62,70`; `console/test_phase2_api.py:104,137` | — | Covered |
| 30 | `ops/test_config_retention.py:75,82,105,148` | — | Covered |
| 31 | `console/test_outage.py:12` (mocked); `ops/test_outage.py:237-366` | — | Partial (B09-18) |
| 33 | `ops/test_intake.py:114`; `app/test_operations_app.py:38` | `ops/test_incidents_holds.py:92` | Covered |
| 34 | `console/test_console_api.py:83`; `console/test_review_findings.py:22` | — | Covered (the banner is in the browser) |
| 35 | retired by ADR-0013; `ops/test_intake.py:52` still drives the old service | — | Not applicable |
| 36 | file type: `app/test_valet_api.py:230`; size: service only | `messaging/test_valet_flow.py:138` | The app has no route for photos outside intake, so the incident-selection half has no app path; size: B09-26 |
| 37 | `ops/test_intake.py:140`; `app/test_operations_app.py:91` | — | Covered |
| 38 | `messaging/test_guest_flow.py:48` cannot fail | — | **Gap: B09-07** |
| 39 | `app/test_open_list.py:46-47` (fields); `app/test_valet_api.py:102` (intake phone masked) | `ops/test_dispatch.py:74` | Partial: the retrieval task's lack of a phone is not asserted |
| 40 | `ops/test_config_retention.py:24` (handed offer) | — | Covered |
| 41 | none (`/assisted-handover` never called) | `ops/test_incidents_holds.py:68` | **Gap: B09-01** |
| 42 | `ops/test_constraints.py:16`; `ops/test_shifts.py:21` | — | Covered |
| 43, 58 | `ops/test_carryover.py:35,63` | — | Covered |
| 44 | `ops/test_config_retention.py:130`; `test_health.py` | — | Covered |
| 45 | `ops/test_staffdir.py` | — | Covered |
| 46, 70 | `console/test_mfa.py`; `console/test_login_throttle.py`; `app/test_admin_access.py` | — | Covered |
| 47 | `ops/test_config_retention.py:48` | — | Covered |
| 48 | `core/test_audit.py` | — | Covered at the DB level |
| 49 | filter unit tests only | — | **Gap: B09-15** |
| 50 | `messaging/test_webhook.py` | — | Covered |
| 51 | guest dead letter raises an alert: `app/test_message_status.py:81` | `messaging/test_outbox.py:71`; `ops/test_config_retention.py:115`; `console/test_phase2_api.py:154` | **Gap for replay of guest rows: B09-05** |
| 52 | `ops/test_reports.py:35,47` | — | Covered |
| 54 | QUEUED only: `messaging/test_guest_flow.py:128` | — | **Partial: B09-11** |
| 55, 56, 82 | `ops/test_intake.py:156-216`; `app/test_corrections.py:108-142` | — | Covered |
| 57 | none (`console/test_console_api.py:109` is a QUEUED withdraw) | `ops/test_handover.py:125,154` | **Gap: B09-02 (corrects B10)** |
| 59 | `console/test_console_api.py:30`; `app/test_valet_api.py:297` | — | Covered; the name checks are weak (B09-20) |
| 60 | take: `app/test_open_list.py:82`, `app/test_valet_api.py:176`; intake: `app/test_valet_api.py:163` | `ops/test_dispatch.py:102` | **Partial: ready and deliver (B09-09)** |
| 61 | `app/test_valet_api.py:88` (no staff outbox rows or tokens) | — | Covered |
| 62 | `app/test_offer_shown.py` | — | Covered (strong) |
| 63 | `core/test_idempotency.py`; `console/test_outage.py` | — | Covered server-side |
| 64 | `app/test_operations_app.py:108-174` | — | Covered |
| 65 | `app/test_operations_app.py:251` | `recovery/test_transport_outage.py:50` (still-true messages sent once) | Partial: B09-05 |
| 66 | `app/test_operations_app.py:179-232` | — | Covered |
| 67, 68, 69 | `app/test_roles_and_onboarding.py`; `app/test_admin_access.py` | — | Covered |
| 73, 74 | `app/test_message_status.py` | — | Covered; out of order: B09-05 |
| 76, 77 | `core/test_plate.py`; `app/test_intake_entry.py:60-110`; `app/test_corrections.py:41` | — | Covered |
| 78, 79 | `app/test_parking_location.py` | — | Covered (server side) |
| 80 | `app/test_dashboards.py`; `app/test_operations_app.py:279` | — | Covered (data) |
| 81 | `app/test_corrections.py` | — | Covered |
| 83, 86 | `app/test_open_list.py` | — | Covered |
| 88 | `app/test_intake_entry.py:60-68` (`plate_required`); floor accepted per ADR-0015 §1 | — | Covered |
| 89 | `app/test_zones.py` | — | Covered |
| 90 | `app/test_vehicle_catalogue.py` | — | Covered |
| 53, 71, 72 | browser or manual (B10) | — | Outside the backend |

### B10's three backend follow-ups
1. **AT-11 race in app mode:** confirmed missing. No app-mode race of `accept_offer` against `expire_offers`, nor of
   hand against take (B09-06).
2. **AT-22 in app mode:** confirmed missing for "an incident alone does not block" (B09-12). The hold half is covered.
3. **AT-25 to AT-28 and AT-51 in app mode:** the outbox code does not depend on the channel, so the retired tests run
   the same functions. But every one of them uses a staff recipient, and the guest-specific branches have no test:
   the party key and window, the dead-letter scope through the ticket, and the guest hooks. The answer per AT is in
   the table above; the fix is to re-point the tests to guest rows (B09-05).

### Acceptance tests with no app-mode test (the brief's question)
- **No app-mode test at all:** AT-11 (the race), AT-13, AT-22 (the incident half), AT-27, AT-41 and AT-57.
- **No effective test in any mode:** AT-38 (the one assertion cannot fail) and AT-49 (filter unit tests only).
- **App-mode test for part only:** AT-23 (POOR only), AT-25 (no restart), AT-26 (no "never resent"), AT-28 (first
  message only), AT-51 (no guest-row replay), AT-54 (QUEUED only), AT-60 (take and intake only), AT-65 (no "still-true
  messages sent once").
- **Outside the backend:** AT-53, AT-71 and AT-72 (browser or manual, B10).

### Corrections to B10's map
- **AT-57** is not covered by `console/test_console_api.py:109` (B09-02).
- **AT-13** is not covered by `app/test_open_list.py:60` (B09-03).
- **AT-12**, decline of a handed request, *is* covered: `app/test_valet_api.py:215`.

## 4. Verified correct
- **Concurrency tests are real, not simulated:**
  - `ops/test_concurrency.py` and `console/test_login_throttle.py:89` use `transaction=True`.
  - Each thread uses its own connection and closes it (`ops/test_concurrency.py:30`, `console/test_login_throttle.py:109`).
  - The outcomes are asserted on committed rows.
- **Database invariants** are tested against PostgreSQL with services bypassed on purpose (`ops/test_constraints.py`):
  - the per-kind live-task limits (ADR-0014)
  - one live movement task per ticket
  - one open request per ticket
  - one open shift per person
  - venue-wide hook uniqueness
  - task–ticket event agreement
- **Append-only audit:** UPDATE and DELETE are refused by the trigger, and TRUNCATE on a connection without the
  setting (`core/test_audit.py`). Deployed settings never set `allow_truncate` (`test_production_guards.py:173`).
- **Webhook:**
  - A missing or invalid signature is rejected before anything is stored (`messaging/test_webhook.py:15-22`).
  - The previous secret is accepted during rotation.
  - Duplicate deliveries store one row per event key; statuses are distinct rows.
- **Fairness test design:** in `app/test_open_list.py:135-142` the older request is created second, so the order
  cannot come from ids.
- **Offer acknowledgement (AT-62):** reading My work writes nothing (`CaptureQueriesContext`); repeats return the same
  deadline; the hard limit always applies (`app/test_offer_shown.py`).
- **No staff WhatsApp in the app (AT-61):** the journey asserts no staff outbox row and no staff action token
  (`app/test_valet_api.py:142-143`).
- **Time:** offer windows, lapses and outage windows are tested with injected `now` values, not sleeps. TOTP tests
  cannot fail at a 30-second boundary: verification allows ±1 step (`console/mfa.py:52-55`), and a new secret resets
  `mfa_last_step` (`console/mfa.py:33`).
- **No real network in today's tests:**
  - The Cloud API test patches `urllib.request.urlopen`, the attribute the transport calls (`transport.py:123`).
  - S3 runs on moto.
  - Worker subprocesses set `SALLIMHA_ENV=test` and `WHATSAPP_TRANSPORT=fake` explicitly.
  - Settings subprocesses filter the environment and set `SALLIMHA_ENV_FILE=/dev/null`.
  - Under pytest a developer's `.env` is never read (`settings.py:41`).
  - B09-04 covers the remaining exposure through exported variables.
- **No real data:**
  - Factories and helpers create synthetic records only.
  - `seed_demo --reset` runs only on the test database, and refuses a remote host
    (`test_production_guards.py:200`).
  - Worker subprocesses connect to the `test_*` database named by the live connection.
- **Shared state is cleaned up:**
  - `SimulatorControl` is stored in the database and rolled back with each test.
  - `worker.STOP` is cleared in `finally` (`messaging/test_outbox.py:199-202`).
  - The customer outage is cleared in `finally` (`app/test_operations_app.py:252-271`).
  - Overrides go through the `settings` fixture.
  - pytest-django runs transactional tests last (documented behaviour; read, not run here), so their flush (which empties the vehicle catalogue loaded by a
    migration) cannot affect ordinary tests, and `toyota_camry_white()` reloads it anyway.
- **Ticket commands share one scope check:** `scoped_ticket` through `TicketCommand.post`
  (`console/views.py:234-238`). The single cross-event test is therefore representative of today's code (B09-13 asks
  for a guard against future views).
- **Production guards are thorough:** simulator, fake transport, retired channel, DEBUG, hosts and origins, key
  formats, development secrets, empty values and `sslmode` are each refused or handled in a fresh process with a
  deployment-like environment (`test_production_guards.py`).
- **Not reported:** ADR-0014 behaviour (`offer-to`, no automatic dispatch in the app) and ADR-0015's accepted floor
  field (`app/test_parking_location.py:36`) are approved decisions.
- **New tests since `5955e3d`:** `ops/test_handover.py:166`, `ops/test_carryover.py:124`,
  `console/test_error_codes.py` and `ops/test_config_retention.py:148` all run in app mode and assert real outcomes.
  The handover test calls `console.live.allowed_actions` directly, an internal helper; that is acceptable.
