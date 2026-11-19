# A01: execution paths (Feature Dev code-explorer, 19 Nov 2026)

Static reading only. The explorer did not read every service body: relocation, incidents, carryover, events, opening,
config, reports and live were partly read, and those files belong to batches B01, B02 and B04. Paths below are under
`services/api` unless marked.

## Cross-cutting boundaries
- **Commands.**
  - Every valet and console command is wrapped by `console/common.py:idempotent_post`, then `domain_response`.
  - `core/idempotency.py:idempotent` opens one outer `transaction.atomic()` around the view body and stores the
    response in `IdempotencyRecord` inside it, so service-level `atomic()` blocks are savepoints.
  - A DomainError becomes a ≥400 response and rolls the transaction back. Refusals are not stored.
  - `StaffSetupCode.post` is not idempotency-wrapped (by design).
  - `holds.place_hold` has no own atomic; the wrapper's transaction covers it.
- **Lock order:** ticket → request → task → shift → key → token (ADR-0003), in `dispatch._lock_chain`,
  `handover._lock_task` and `custody._lock`. `core/locks.py:lock_event` (`pg_advisory_xact_lock(4242, event_id)`)
  serialises registration, intake transfer and retired-flow dispatch. `take_request` does not take it.
- **Auth:**
  - `console/common.py:session_staff` checks the session epoch and the admin MFA flag.
  - Permission classes: `IsValet`, `IsConsoleStaff` (supervisor+), `IsSignedInStaff`.
  - Scoping: `scoped_ticket`, `scoped_event`, `ops/permissions.py:require`.

## 1. Valet registration
1. `Register.tsx` `CustomerStage.send` calls `api.valet.intake` (the key is reused per identical body;
   `client.ts:call` adds `X-CSRFToken` and `Idempotency-Key`). `useWork` then polls `GET /api/valet/work` every 3 s
   while the tab is visible.
2. `views_valet.Intake.post` runs `validated(ValetIntakeRequest)`, then `vehicle_from` (`vehicles.resolve` and
   `intake.vehicle_entry`).
3. `intake.register_with_guest` runs `guest_number`, then one savepoint:
   - `register_vehicle`: `lock_event`, `holds_registration`, `on_duty`, then `Event select_for_update` incrementing
     `display_seq`; it creates the Ticket and an ACCEPTED INTAKE Task (IntegrityError becomes `busy`).
   - `possible_duplicate`, `_lock_ticket`, `apply_vehicle`.
   - `confirm_guest_phone`: GuestBinding (encrypted phone plus keyed hash), then `send_ticket`, which runs
     `tokens.issue("guest_request")` and `outbox.enqueue("guest.ticket", dedupe guest.ticket:<ticket>:<rev>)` with
     `pg_notify`.
4. Worker, outbox step (`outbox.send_due`):
   - `_claim`: SKIP LOCKED, SENDING with a 30 s lease, attempts+1, in its own transaction.
   - Then `hooks.still_relevant`, then render (`choose_mode`: session or template).
   - `transport.send` runs outside any transaction.
   - `_finish` sets SENT, DEAD, DELIVERY_UNKNOWN or PENDING, then runs the hooks.
5. Photos: `Photo.post` → `_own_ticket` → `intake.attach_intake_media` (file stored before the Media row; no ticket
   lock).
6. `StartParking` → `intake.start_parking`: ticket lock, owner, contact, vehicle and photos; sets
   `parking_started_at`.
7. `Park` → `intake.park` → `record_location` + `complete_parking`:
   - KeyOccupancy (unique, `hook_occupied`).
   - The ticket becomes PARKED, the task COMPLETED, `on_task_released` runs.
   - WAITING_FOR_PARKING requests become QUEUED, and `guest.parked` is enqueued.

## 2. Customer requests the car
1. `webhooks/whatsapp` → `messaging/webhook.py:whatsapp_webhook` (csrf_exempt).
2. `ingest_webhook`:
   - `verify_signature`: HMAC-SHA256 over the raw body, current and previous secret, `compare_digest`.
   - One transaction: `parse_inbound`, then `WebhookInbox.get_or_create(event_key)`, then `pg_notify`.
   - Responses: 403 for a bad signature, 400 for a malformed payload, 200 otherwise.
3. Worker inbox step (`inbound.process_inbox`):
   - Takes the session advisory lock `pg_try_advisory_lock(4243,0)`, then up to 100 RECEIVED rows in id order.
   - Each row runs in its own `atomic()`.
   - On error: attempts+1 with backoff `2**attempts`; DEAD at 5.
4. `router.route` → `guest.handle`:
   - Button: `tokens.resolve`, `guest_identity.authorize`, `tokens.state`, then `_request` →
     `retrieval.request_retrieval`.
   - Request words: `_text` → `_request` (`guest_select` when one phone has several tickets).
   - Otherwise `_help_request`.
5. `request_retrieval`:
   - Ticket lock, state and carryover checks, then `open_request`.
   - If a request is already open, the guest gets `guest.duplicate`.
   - Otherwise it creates a RetrievalRequest (QUEUED or WAITING_FOR_PARKING), guarded by a partial unique index.
   - Then the guest message, the audit and `wake_dispatcher`.
6. Open list: `GET /api/valet/work` → `console/valet.py:work` → `_requests` → `dispatch.open_requests` (a pure read).
7. Take: `TakeRequest.post` (open shift, request in that event, else 404) → `dispatch.take_request`:
   - Locks the ticket, then the request.
   - Rechecks: on duty, holds a job, event OPEN, request QUEUED, ticket PARKED, no hold, no other live task, binding
     live.
   - Creates an OFFERED Task (`one_live_job_per_staff` → `busy`), an AssignmentAttempt, then `_apply_acceptance`.
8. Ready: `handover.mark_ready_by` → `_apply_ready` → `announce_ready` → `guest.car_ready` (dedupe binding +
   version).
9. Deliver: `handover.deliver`:
   - Locks, then `holds.handover_blocked`, then `finalize_delivery`.
   - DELIVERED; task and request complete; key released; tokens revoked; rating tokens issued; `guest.delivered`.
10. Rating: the same webhook path → `ratings.record_rating` (POOR raises an alert and opens a complaint incident).

## 3. Supervisor exception paths (`TicketCommand.post` → `scoped_ticket` → `run`)
- **Offer-to:** `dispatch.offer_request_to`.
  - Supervisor check; valet availability is checked before the lock.
  - Locks the ticket, then the request; hold and live-task checks; then `_offer`.
  - The worker's `expire_offers` → `_release_offer` requeues without resetting the request's age.
- **Custody transfer:**
  - `custody.transfer_custody`: the ACCEPTED task is released; a RESERVED task (generation+1) and a CustodyTransfer
    are created.
  - The receiver acknowledges with `CustodyAck` → `acknowledge_custody`.
  - Intake hand-over: `intake.transfer_intake` (`lock_event`).
- **Safety hold:** `holds.place_hold`. It blocks `eligible_requests`, `take_request`, `accept_offer` and
  `offer_request_to`, plus `deliver` and `assisted_handover`.
- **Withdraw:**
  - `retrieval.withdraw_request` (refused once ACCEPTED: `custody_resolution_required`).
  - After acceptance: `custody.withdraw_accepted_with_custody_resolution`.
- **Cancel:** `intake.cancel_ticket` (before `parking_started_at`; the valet's Start over goes through it too).
- **Phone correction:** `retrieval.correct_guest_phone` (supervisor) and `correct_phone_while_registering` (valet)
  both call `_reissue`.
- **Assisted handover / request:** `handover.assisted_handover`; `request_retrieval(via="assisted")`.
- **Relay actions:** `outage.relay_*`, for valets marked with `set_assisted`.

## 4. Worker loop
- `run_worker`: `LISTEN sallimha_work`, then `worker.run_once`, then `notifies(timeout=poll)`. The poll timeout is
  the guarantee; NOTIFY only wakes it early.
- Steps: inbox 10, expire_offers 20, expire_relocation_offers 21, dispatch 30 (0 in the app), alerts 40,
  outbox 90; heartbeat after every pass.
- `readyz` is 503 unless the database is up and the heartbeat is under 15 s old.
- SIGTERM/SIGINT set a flag checked at the top of the loop, so the current pass finishes.
- Outbox retries:
  - Backoff `min(2**attempts, 300)` s.
  - A TransientSendError keeps retrying until `OUTBOX_TRANSIENT_RETRY_WINDOW_S` (6 h), then DEAD.
  - A render failure retries up to MAX_ATTEMPTS=6. A PermanentSendError goes to DEAD.
  - An unknown outcome or an expired lease becomes DELIVERY_UNKNOWN, never resent automatically.
- Dead letters: `GET /api/ops/dead-letters` and replay (DEAD or DELIVERY_UNKNOWN back to PENDING). DEAD inbox rows
  have no replay path.

**Explorer's findings (to verify in B05):**
1. `run_once` has no per-step isolation. A step that raises on every pass blocks the later steps, including the
   outbox send and the heartbeat.
2. The `sigtimedwait` line in the error path is unclear.
3. The heartbeat writes on every pass (about 1/s).

## 5. Admin set-up
- **First admin.** No code outside `seed_demo` (dev only) creates an Organization, a Venue, a KeyStation or the first
  admin's Staff (confirmed by B06-05). `manage.py admin_access --first-admin` then calls `grant_admin_access`.
- **Onboarding.** `staffdir.create_staff` → `issue_setup_code` (8 digits, 72 h, keyed hash; refused for admins) →
  `/api/auth/setup` → `complete_setup`.
- **Login.** Throttle slots per IP and per user, `authenticate`, then TOTP for admins (one-time step; lock after 5).
- **Settings.** Optimistic concurrency by version. Zones: admin only, org-scoped.

## 6. Gated code
- **`STAFF_CHANNEL=whatsapp`.**
  - It is not refused outside local/test; only the simulator and the fake transport are.
  - Code reachable only in that mode:
    - `messaging/flows/valet.py` and `valet_retrieval.py` (via `router.route`);
    - `dispatch.dispatch_event`, `dispatch_all`, `candidate_pool`, `accept_task`, `decline_task`, `_offer_sent`,
      `_offer_failed`;
    - `handover.mark_ready`, `complete_handover`, `verify_collection`, `issue_code`, `_handover_verified`, and the
      code branch of `deliver`;
    - `relocation.accept_relocation`, `decline_relocation`, `mover_task`;
    - `intake.set_guest_phone` and `record_vehicle` (the latter also from `seed_demo`);
    - the else branch of `outage.relay_allowed`;
    - `shifts.holds_job` / `holds_registration` (any-kind branch);
    - the `valet.*` outbox kinds. `outbox.enqueue(staff=…)` returns None in the app, and `tokens.issue(staff=…)`
      returns "".
- **Simulator.**
  - `SIMULATOR_ENABLED` is refused outside local/test.
  - The `dev/sim/*` URLs are registered only when it is on, and `simulator_api._guard` returns 404 as a second check.
  - The FakeTransport is refused outside local/test.
  - `seed_demo` and `demo_totp` check `IS_DEV`.
- **Retired roles.** MANAGER and SUPER_ADMIN appear only in migrations 0001 and 0010 (data migration to ADMIN).
  Stale wording remains in:
  - the `mfa.py` docstring ("manager and above");
  - the `views_admin.WhatsAppIntegrationView` docstring ("Super admin only");
  - the `shifts.start_shift` comments ("manager+").
