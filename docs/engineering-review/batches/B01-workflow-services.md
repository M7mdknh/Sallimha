# B01: workflow services (custody, dispatch, handover, holds, intake, relocation, retrieval, shifts, tokens)

- **Revision reviewed:** working tree of `review/engineering-2026-11-19` at `6914146`. None of the nine files had
  changed since that commit when they were read.
- **Read first:** CLAUDE.md, docs/SYSTEM_OVERVIEW.md, docs/03, ADR-0014 in full, and the headers of ADR-0011 to
  ADR-0015.
- **Read to verify claims:**
  - `ops/models/work.py`, plus `Shift` and the constraints in `ops/models`.
  - `console/views.py`, `console/views_valet.py`, `console/live.py`, `console/valet.py` and `console/common.py`
    (`session_staff`, `IsValet`, `idempotent_post`).
  - `core/idempotency.py`, `core/locks.py` and `core/context.py`.
  - `messaging/outbox.py` and `messaging/hooks.py`.
  - `ops/services/outage.py` (relay guard), `alerts.py`, `relevance.py`, `events.close_event` and
    `media.store_private`.
- **Method:** each of the nine files was read in full with the Read tool, function by function. No project file was
  modified, and no tests, servers, migrations or state-changing git commands were run.
- **Approved decisions, not reported as defects:**
  - The open request list.
  - No collection code in the app.
  - Valet corrections and Start over.
  - One live job plus one live registration per valet.
  - The retired `STAFF_CHANNEL=whatsapp` flow kept as-is (V1).
- **Context that bounds several findings:**
  - Every console and valet command runs inside `transaction.atomic()` through `core.idempotency.idempotent`, so a
    refused command rolls back everything it did.
  - `session_staff` rejects disabled staff on every request.
  - A shift starts `UNAVAILABLE`, and only the valet app (or the retired flow) can make it available.

## 1. Per-file table

| Path (services/api/) | Reviewed | Findings | Assessment |
|---|---|---|---|
| ops/services/custody.py | yes | B01-01, B01-06, B01-10, B01-12 | Lock order and the custody records are sound. A transfer the receiver never acknowledges has no alert and cannot be redirected (B01-01). |
| ops/services/dispatch.py | yes | B01-01, B01-03, B01-04, B01-06, B01-07, B01-11, B01-12, B01-13 | The take, the hand-over and acceptance are correctly serialised (ticket → request, DB constraint as the last guard). The alert sweep has a gap, `_offer_still_valid` can raise, the audit attribution is wrong in places, and the module docstring is stale. |
| ops/services/handover.py | yes | B01-01, B01-07, B01-08, B01-10, B01-12 | `deliver` and `assisted_handover` lock correctly and honour holds. The assisted-handover audit has no method or reason; a large retired-only section (listed in §3). |
| ops/services/holds.py | yes | B01-02, B01-05, B01-08, B01-11 | `place_hold` takes no lock and does not check the ticket's state; `clear_hold` leaves the critical alert open; `on_delivered` does nothing. |
| ops/services/intake.py | yes | B01-03, B01-06, B01-07, B01-08 | The registration, correction and parking paths lock the ticket and are atomic. `vehicle_entry(missing_reason)` is ignored, `media_limits` is dead, and `transfer_intake` relies on the UI for one of its preconditions. |
| ops/services/relocation.py | yes | B01-03, B01-06, B01-10, B01-12 | The custody rules of ADR-0007 hold (nothing is recorded before acceptance; an accepted cancel needs `car_returned`). The hook-move code is duplicated; the module docstring still says WhatsApp. |
| ops/services/retrieval.py | yes | none | Correct: lock order ticket → request → task; a duplicate tap returns the existing request; revoke-and-reissue is atomic and re-points open requests to the new binding. |
| ops/services/shifts.py | yes | B01-03, B01-12 | The derived availability matches ADR-0014. The shift is read unlocked when work is reserved, so it races `end_shift` (B01-03). One comment is stale. |
| ops/services/tokens.py | yes | B01-09 | Small and correct. `revoke()` with no scope filter would revoke every live token in the database. |

Severity totals: **critical 0, high 0, medium 2, low 11.**

## 2. Findings

### B01-01: An unacknowledged custody transfer is a silent dead end (medium, bug)
- **Evidence:**
  - `custody.py:46-48`: `transfer_custody` gives the receiver a new RETRIEVAL task in status `RESERVED`, with no
    deadline. The request stays `ACCEPTED`.
  - `dispatch.py:501-502`: `raise_alerts` watches requests only in `QUEUED/OFFERED/WAITING_FOR_PARKING`.
  - `dispatch.py:511-519`: it watches tasks only in `OFFERED` (send pending) and `ACCEPTED` (accepted overdue).
    Nothing covers a `RESERVED` task or an `ACCEPTED` request whose task is `RESERVED`.
  - `custody.py:38` and `console/views.py:285`: a second transfer needs an `ACCEPTED` task, so it is refused. Yet
    `console/live.py:143-144` offers `custody_transfer` whenever the request is `ACCEPTED`.
  - `handover.py:323-326` (`assisted_handover`) and `handover.py:186` (`mark_ready_relayed`) also need `ACCEPTED`.
- **Scenario:**
  1. A valet's phone dies mid-retrieval. The `accepted_overdue` alert fires, and the supervisor acknowledges it and
     transfers custody to valet B.
  2. B never taps "custody received" (busy, phone locked, misunderstood).
  3. From then on nothing alerts: no wait, overdue or offer alert covers this state.
  4. The console still shows **Custody transfer**, which always fails with `invalid_state`.
  5. If the car is already READY, assisted handover also fails.
  6. The ways out:
     - Mark B's device as not working, then use relay-ack.
     - Withdraw with custody resolution. This tells the customer their request was withdrawn, and its
       `CustodyTransfer.from_staff` records B (`custody.py:139`), who never held the car.
- **Cost:** the customer waits with no alert anywhere, and the supervisor's obvious control does not work.
- **Fix:**
  - In `raise_alerts`, add an alert (for example `custody_ack_overdue`, deduplicated per transfer) for
    `RETRIEVAL` tasks in `RESERVED` with an unacknowledged `RETRIEVAL_TRANSFER` older than `accepted_warning_s`.
  - Record in an ADR whether a pending transfer may be redirected: release the RESERVED task and create a new
    transfer whose from-location comes from the pending record.
  - Until that decision, stop `allowed_actions` from offering `custody_transfer` while the current task is
    `RESERVED`.
- **Test gap:** no test covers an unacknowledged transfer, its alert or the actions offered.
- **Confidence:** 85.

### B01-02: `place_hold` takes no lock and does not check the ticket's state, so a hold can "succeed" on a car being handed over (medium, concurrency)
- **Evidence:** `holds.py:17-30` creates the `SafetyHold`, raises the critical alert and audits. It runs no
  transaction of its own, never locks the ticket and never checks `ticket.state`. `allowed_actions`
  (`holds.py:67-70`) shows the action only for active states, but that is a UI hint. `deliver`
  (`handover.py:145-153`) locks the ticket and then checks `handover_blocked`.
- **Scenario:**
  1. A supervisor places a handover-blocking hold while the valet taps Delivered.
  2. `deliver` holds the ticket lock, sees no hold and commits DELIVERED.
  3. `place_hold` never waits for that lock, so it also commits. The supervisor sees "hold placed" and a new
     critical `hold_active` alert, for a car that has already left.
  4. The same happens from a stale Operations screen after delivery or cancellation.
- **Cost:** false assurance on the one safety control that is meant to stop a handover.
- **Fix:**
  1. Wrap `place_hold` in `transaction.atomic()` and lock the ticket first (`select_for_update(no_key=True)`), as the
     movement and handover paths do.
  2. Refuse with `invalid_state` unless the ticket is in the active states `allowed_actions` already lists (share one
     constant).
  3. Then insert the hold.
- **Test gap:** no test places a hold on a delivered or cancelled ticket.
- **Confidence:** 85.

### B01-03: The shift is read unlocked when work is reserved, so `end_shift` can close a shift that has just been given work (low, concurrency)
- **Evidence:**
  - `end_shift` (`shifts.py:80-84`) locks the shift row, then refuses if `live_task(...)` exists.
  - None of the reserving paths lock the shift:
    - `take_request` (`dispatch.py:200-212`), via `on_duty`, `holds_job`, then the task insert.
    - `offer_request_to` (`dispatch.py:240-255`), which checks `is_available` outside the transaction.
    - `transfer_custody` (`custody.py:33`), `start_relocation` (`relocation.py:63`) and `transfer_intake`
      (`intake.py:442`).
    - `register_vehicle` (`intake.py:69,80`).
- **Scenario:**
  1. A supervisor ends a valet's shift at the moment the valet taps "I'll bring it".
  2. `end_shift` sees no live task (the insert has not committed), and both transactions commit.
  3. The valet now holds an accepted job with no open shift.
     - `on_task_released` later returns early (`shifts.py:154-156`), so idle time and a pending break are skipped.
     - The CLAUDE.md rule "recheck shift on every mutation" is met only in a non-atomic way.
- **Why it is only low:**
  - The valet app still shows the task (`console/valet.py:163`).
  - Ready and deliver need no shift.
  - `close_event` blocks on live tasks.
- **Fix:** in each reserving path, lock the receiver's shift (`open_shift_for(staff, event, lock=True)`) and re-check
  availability under that lock just before inserting the task. The order ticket → request → shift → task-insert is
  consistent: `end_shift`, `set_availability` and `set_assisted` never lock a ticket or task after the shift.
- **Test gap:** none of the existing race tests combines `end_shift` with take or register.
- **Confidence:** 80 (the interleaving is certain by inspection).

### B01-04: `_offer_still_valid` raises `ValueError` for a task that has no deadline (low, bug)
- **Evidence:**
  - `dispatch.py:325` computes `min(d for d in (task.offer_deadline, task.hard_deadline) if d)` before the status
    test at `dispatch.py:327`.
  - Two kinds of RETRIEVAL task have neither deadline:
    - tasks created by `take_request` (`dispatch.py:212-214`);
    - the RESERVED task created by `transfer_custody` (`custody.py:46-48`).
  - `accept_offer` reaches `_offer_still_valid` for any such task that is not ACCEPTED (`dispatch.py:361-363`).
  - The `Accept` view deliberately resolves finished tasks too (`console/views_valet.py:42-47, 254-256`).
- **Scenario:** a POST to `/accept` for a pending custody-ack task, or for a completed or released task the valet
  had taken from the list (a stale screen or a hand-made call), returns HTTP 500 instead of `stale`.
  `accept_relayed` already guards this case (`dispatch.py:449`).
- **Fix:** return `False` early when `task.status != OFFERED`, or compute the deadline as
  `min((d for d in ... if d), default=None)` and treat `None` as not valid.
- **Confidence:** 90.

### B01-05: `clear_hold` leaves the critical `hold_active` alert open (low, bug)
- **Evidence:**
  - `holds.py:26` raises `hold_active` (critical, `dedupe_key=f"hold:{hold.id}"`).
  - `clear_hold` (`holds.py:33-46`) never closes it.
  - Alerts close only when acknowledged (`ops/services/alerts.py`), and Problems lists every unacknowledged alert
    (`console/live.py:59-61`).
- **Scenario:** after a hold is cleared, a critical "hold active" problem stays at the top of Operations until
  someone dismisses it by hand. That trains supervisors to ignore critical items.
- **Fix:** in `clear_hold`, set `acknowledged_at` and `acknowledged_by` on the `hold:{id}` alert in the same
  transaction.
- **Confidence:** 85.

### B01-06: Transfer preconditions are enforced only by the UI (low, security, defence in depth)
- **Evidence and scenarios:**
  - **Receiver role not checked:**
    - `offer_request_to` checks `valet.role == Role.VALET` (`dispatch.py:240`).
    - `transfer_custody` (`custody.py:33`), `start_relocation` (`relocation.py:63`) and `transfer_intake`
      (`intake.py:435,442`) do not.
    - Their views filter the receiver by `org_id` only (`console/views.py:286, 297, 413`).
    - A supervisor holding a shift could be named the receiver, and then could not act, because `IsValet` blocks
      them. Today this cannot happen in the app: shifts start `UNAVAILABLE` and only the valet app sets them
      available. It can happen in the retired flow, where `notify.shift_started` gives any shift holder a "ready"
      button.
  - **Intake transfer after Start parking:**
    - The console offers `intake_transfer` only before Start parking (`console/live.py:129-130`).
    - `transfer_intake` checks only `ticket.state == RECEIVED` (`intake.py:446`).
    - A direct call after Start parking therefore writes a custody record with the hard-coded
      `vehicle_location="intake area"` (`intake.py:458`), while the car is actually being driven to a spot.
- **Fix:**
  - Check `role == VALET` in the three services, as `offer_request_to` does.
  - In `transfer_intake`, either refuse when `parking_started_at` is set, or take the actual location as an input.
- **Confidence:** 80.

### B01-07: Several audit rows misattribute the actor or channel, or leave out the reason (low, bug, audit accuracy)
- **Evidence:**
  - `dispatch.py:118-121`: `_offer` always audits `dispatch.offer` with `actor_label="dispatcher"`,
    `channel="worker"`. It is also the body of the supervisor's `offer_request_to`, so every hand-over writes a row
    claiming an automatic dispatch, in the staff app where nothing is automatic (ADR-0014).
  - `dispatch.py:286`: `_release_offer` audits a valet's in-app decline with `channel="worker"`, and records an
    expiry or send failure with the valet as the actor.
  - `intake.py:290`: a supervisor's `confirm_guest_receipt` is audited with `staff_channel()` (`app`) instead of
    `console`.
  - `intake.py:460`: `ticket.intake_transfer` has no `reason` in its summary.
  - `handover.py:333` → `275-277`: the assisted handover's audit records `verification: "assisted"` without the
    method or the reason. They live only in the mutable `AssistedVerification` table.
- **Fix:**
  - Give `_offer` and `_release_offer` `actor`/`channel` (or `by_worker`) parameters.
  - Pass `channel="console"` for supervisor callers.
  - Add `reason` (and `method`) to those summaries.
- **Confidence:** 90.

### B01-08: Dead code in the app path (low, dead-code)
- **Evidence:**
  - `intake.py:162-180`: `vehicle_entry(..., missing_reason=...)` takes the argument but never passes it to
    `VehicleEntry`. As a result:
    - `VehicleEntry.missing_reason` is always `""`;
    - the `apply_vehicle` branch at `intake.py:205-206` can never run;
    - the request field `plate_missing_reason` (`console/serializers.py:350`, read at
      `console/views_valet.py:72`) is accepted and silently dropped. It is meaningless since ADR-0015 refuses
      `plate_kind=NONE`.
  - `intake.py:535-536`: `media_limits()` has no caller anywhere, and Vulture's high-confidence setting misses it.
  - `holds.py:57-58`: `on_delivered` is a docstring-only no-op called from `handover.py:266` and `outage.py:421`. It
    suggests behaviour that does not exist.
- **Fix:**
  - Remove `missing_reason` from `vehicle_entry` and `VehicleEntry`, and drop the dead branch. `correct_vehicle` can
    keep the explicit `vehicle_exception_reason = ""` at `intake.py:228`.
  - Delete `media_limits`.
  - Delete `on_delivered` and its two calls, moving its sentence to `finalize_delivery`.
  - The request-contract field is outside this batch (serializers, OpenAPI, `Register.tsx`).
- **Confidence:** 95.

### B01-09: `tokens.revoke()` with no scope revokes every live token (low, security, latent)
- **Evidence:** `tokens.py:51-63`. Each filter applies only when its argument is not `None`, so a call such as
  `revoke(purposes=[...])`, or `revoke(ticket=x)` where `x` happens to be `None`, revokes every unused token in the
  database: every customer's request button and rating button.
- **Status:** every current call site passes a non-null scope, so this is a footgun, not a live bug.
- **Fix:** raise `ValueError` when `ticket`, `task`, `binding` and `staff` are all `None`.
- **Confidence:** 90.

### B01-10: Custody-critical key-hook move logic is duplicated, along with smaller helpers (low, simplify)
- **Evidence:**
  - `custody.py:125-137` and `relocation.py:269-280` repeat the same steps: lock the live occupancy, choose the
    station, validate the hook, release it as `relocated`, create the new occupancy.
  - Both use `ticket.event.venue.key_stations.order_by("id").first()` with no `None` handling (`custody.py:128`,
    `relocation.py:271`). `intake.default_key_station` raises `no_key_station` instead. That path is unreachable for
    a parked car, since `complete_parking` always creates an occupancy, but the copies have already drifted.
  - Smaller copies:
    - `_t()` is defined in five of these modules, and `intake.py` writes the same f-string four times.
    - The vehicle label `" ".join(plate, description) or "—"` is built at `dispatch.py:111`, `handover.py:218` and
      `relocation.py:80`.
    - `_resolve` is identical in `handover.py:79-83` and `relocation.py:112-116` (retired only).
- **Fix:** one `move_key(ticket, hook_number, *, by, now)` in `intake` or `location`, built on `default_key_station`,
  plus shared `ticket_label` and `vehicle_label` helpers.
- **Confidence:** 85.

### B01-11: Small dispatch inefficiencies and lists that can drift (low, simplify / perf)
- **Evidence:**
  - `ticket.id in dispatch_blocked_ticket_ids(event)` appears at nine call sites (`dispatch.py:205, 249, 366, 403,
    453`; `relocation.py:71, 135, 158, 201`). Each one loads every dispatch-blocking hold of the event to test a
    single ticket.
  - `eligible_requests` and `candidate_pool` hard-code `["RESERVED", "OFFERED", "ACCEPTED"]` (`dispatch.py:72, 80`)
    instead of `LIVE_TASK_STATUSES`.
  - `expire_offers` (`dispatch.py:307-308`) selects OFFERED RELOCATION tasks too. It skips them only because
    `_lock_chain` returns `None` for a task with no request.
- **Fix:**
  - Add `holds.dispatch_blocked(ticket)`, an `exists()` query.
  - Use `LIVE_TASK_STATUSES`.
  - Add `type=Task.Type.RETRIEVAL` to the `expire_offers` query.
- **Confidence:** 90.

### B01-12: Comments contradict the code: dispatch model, channel, roles and lock order (low, docs)
- **Evidence:**
  - `dispatch.py:1-5` says dispatch is automatic and that "there is deliberately no manual 'assign this request to
    that valet' command". ADR-0014 made the app's dispatch an open list, and `offer_request_to` (`dispatch.py:231`)
    is exactly that command.
  - `dispatch.py:439-440`: in `accept_relayed`, "the valet the dispatcher chose … the supervisor never chooses the
    valet". In the app the supervisor chose them.
  - `relocation.py:3-9`: "the valet accepts in WhatsApp", "by the mover in WhatsApp".
  - `handover.py:308`: "Guest cannot use the code". The app has no code.
  - `shifts.py:59`: "manager+ only". The MANAGER role was migrated to ADMIN, and the code checks ADMIN.
  - The lock order is stated as ticket → request → task → shift → key → tokens (`dispatch.py:291`,
    `relocation.py:46`), but the code takes key → tokens → shift (`handover.py:262-265`, `relocation.py:269-290`,
    `custody.py:125-159`). `acknowledge_custody` locks `CustodyTransfer` before the ticket (`custody.py:79-82`).
    - None of this can deadlock today: every transaction that locks a shift first never locks a ticket, key or
      transfer afterwards, and the ticket lock serialises the rest.
    - It still matters: the documented order is what reviewers and new code check against.
- **Fix:**
  - Correct the docstrings.
  - Either state the real order (ticket → request → task → key → tokens → shift; a transfer row only after its
    ticket) or reorder `acknowledge_custody` to lock the ticket first. That order is cheap: read `transfer.task_id`
    unlocked first.
- **Confidence:** 90.

### B01-13: Retired flow only: `dispatch_event` drops a candidate on any IntegrityError (low, bug, retired `STAFF_CHANNEL=whatsapp`)
- **Evidence:**
  - `dispatch.py:148-154` runs `pool.remove(choice)` for every `IntegrityError`, including
    `one_live_task_per_ticket`. That error fires when the car gained a move, through `start_relocation` (ticket lock
    only), between `eligible_requests` and the insert.
  - `dispatch_event` locks requests without their tickets (`dispatch.py:139`).
- **Scenario:** one contended ticket makes the loop remove every candidate in turn, so no other request is offered
  in that cycle. The next cycle recovers.
- **Fix (keep the flow, per V1):** use `_violated(exc)`. On `one_live_job_per_staff`, drop the candidate; otherwise
  skip this request (`break`).
- **Confidence:** 80.

## 3. Reachable only from the retired WhatsApp staff flow (recorded, not proposed for deletion)
In the staff app (`STAFF_CHANNEL=app`) these run only in tests or not at all:
- **`dispatch.py`:**
  - `candidate_pool`, `_cooling` and `_lock_token`.
  - `dispatch_event` and `dispatch_all` (return immediately in the app).
  - `accept_task` and `decline_task`.
  - The `valet.offer` hooks `_offer_sent` and `_offer_failed`: no staff message is queued in the app
    (`outbox.enqueue` returns `None`).
- **`handover.py`:**
  - `MAX_CODE_ATTEMPTS`, `_verifier`, `issue_code`, `_wipe_code` (hook) and `_lock_retrieval`.
  - `_resolve`, `_current`, `mark_ready`, `verify_collection`, `_handover_verified` and `complete_handover`.
  - The non-app branch of `deliver` (`handover.py:157-160`).
- **`relocation.py`:** `_resolve`, `accept_relocation`, `decline_relocation` and `mover_task`.
- **`intake.py`:**
  - `set_guest_phone`.
  - `record_vehicle` and `_PLATE`. `record_vehicle` is also used by `seed_demo`, so it is not retired-only.
- **`tokens.py`:** `issue` for staff returns `""` in the app. `resolve`, `state` and `mark_used` serve guest buttons
  (live) and the retired staff buttons.

## 4. Noted, below the reporting bar or needing a product answer
- **Intake hand-over acknowledgement:**
  - `transfer_intake` gives the receiver an `ACCEPTED` task immediately (`intake.py:453-454`).
  - The acknowledgement is recorded (`acknowledge_intake_transfer`) but gates nothing. A retrieval transfer, by
    contrast, waits in `RESERVED` until acknowledged.
  - docs/02 does not say whether an intake hand-off must be acknowledged before the receiver acts, so this is a
    question, not a defect.
- **`acknowledge_intake_transfer` does not check `transfer.kind`** (`intake.py:469-480`). Every caller already selects
  the INTAKE_HANDOFF kind (the view filters by kind; the retired button carries a server-issued id). Adding the check
  would be defence in depth.
- **Valet-side mutations do not recheck the shift:** `mark_ready_by`, `deliver`, `acknowledge_custody`, the mover's
  `complete_relocation` and the intake steps. They rely on `end_shift` refusing while custody is open (see B01-03),
  and `enabled` is rechecked by `session_staff`.
- **`attach_intake_media` reads `parking_started_at` without a ticket lock** (`intake.py:314-317`). A photo sent at the
  same moment as Start parking can therefore land after it. It writes storage outside any lock, which is
  deliberate, and the impact is evidence timing only.
- **`raise_alerts` performs one `raise_alert` insert per overdue item on every worker cycle**, deduplicated by a
  unique key. That is fine at pilot scale.

## 5. Verified correct (no finding)
- **`take_request`:**
  - A double take serialises on the ticket lock, and the loser sees `gone`.
  - One valet taking two cars hits `one_live_job_per_staff`, and the error maps to `busy`.
  - Shift, scope (`on_duty` on the request's event), hold, live task and binding are all checked under the lock.
- **The offer window:** `offer_request_to` and `offer_seen` honour ADR-0012. The window starts only on an explicit
  acknowledgement, is never restarted, and is capped by the hard limit. The read model (`work`) has no side effects.
- **`deliver`:** honours handover holds and audits `verification: ticket_shown`. A repeated tap returns `duplicate`.
- **`withdraw_accepted_with_custody_resolution`:** records location and hook, releases the task, revokes tokens and
  codes, returns the car to PARKED and tells the customer, all in one transaction.
- **`withdraw_request`:** refuses after acceptance with `custody_resolution_required`.
- **`_reissue`:** revokes the old binding, its tokens and any codes; issues a new revision; re-points open requests;
  and sends a fresh `guest.car_ready` if the car is READY. The valet path is limited to their own live registration
  before Start parking (ADR-0014).
- **`cancel_ticket`:** the valet's Start over is limited to their own intake before Start parking; the supervisor's
  path is scoped to the event.
- **`register_with_guest`:** a refused number, plate or duplicate leaves nothing behind (one transaction). The event
  row lock makes `display_seq` safe.
- **`relocation`:** nothing physical is recorded before acceptance; the supervisor's completion needs
  `in_person`/`radio`; cancelling an accepted move needs `car_returned`.
- **`shifts.on_task_released`:** keeps a pending break and idle time waiting while the other job is live (ADR-0014).
- **The outage relay functions** (`dispatch.accept_relayed`, `relocation.accept_relayed`,
  `handover.mark_ready_relayed`, `custody.acknowledge_custody(relayed_by=…)`) have no permission check of their own.
  Their only caller, `outage._relay_guard`, enforces the supervisor role and scope, the assisted or outage state, and
  `confirmed_via`.
- **Outbox interaction:** there is no deadlock between `_finish` → `_offer_failed` and `_release_offer` →
  `outbox.supersede`. A claimed row is committed as SENDING, so the supersede filter `status IN (PENDING, DEAD)`
  never waits on it. Superseded offers are also stopped by the `valet.offer` relevance check.
