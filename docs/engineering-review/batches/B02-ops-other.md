# B02 — ops: models, management commands, permissions and the other services

- Revision reviewed: working tree of `review/engineering-2026-11-19` (starting revision `6914146`).
- Reviewer: batch agent B02. It ran read-only and edited no project file.
- Context read first: CLAUDE.md, docs/SYSTEM_OVERVIEW.md, docs/02, and ADR-0011 to ADR-0015.
- Each listed file was read in full with the Read tool. Its callers and callees were checked where a finding depends on
  them: console views, `messaging/*`, `intake`, `relocation`, `retrieval`, `handover`, `shifts` and DRF fields.
- Approved decisions are not reported. These include the three roles, handover without a code, the valet phone
  correction, staff phone stored as the sign-in name, manual retention with 0 as "never", and supervisor offer-to.
- Code that only serves the retired `STAFF_CHANNEL=whatsapp` flow or the old roles is marked for decision V1 in
  section 3. Nothing there is proposed for deletion.
- `sallimha/settings.py` is cited by symbol, not by line, because it is being edited at the same time.
- **Concurrent changes seen at the end of the review:**
  - `ops/management/commands/seed_demo.py` changed in the working tree. The change only extracts `DEMO_ORG_NAME`; no finding depends on it.
  - New untracked modules appeared: `ops/services/demo_data.py`, `ops/services/bootstrap.py`, and the commands `demo_data.py` and `bootstrap_site.py`. They are not in B02 and were not reviewed. Because they are demo or setup code, they need their own check that nothing demo-only can run in staging or production.

## 1. Per-file table

| Path (under services/api/) | Reviewed | Findings | Assessment |
|---|---|---|---|
| ops/__init__.py | yes (0 bytes) | — | Empty package marker. |
| ops/apps.py | yes | — | Registers hooks and worker steps. The relevance and failure hooks fill separate registries (`messaging/hooks.py`), so they do not overwrite each other. |
| ops/management/__init__.py | yes (0 bytes) | — | Empty package marker. |
| ops/management/commands/__init__.py | yes (0 bytes) | — | Empty package marker. |
| ops/management/commands/admin_access.py | yes | — | Matches ADR-0012. Refuses a non-interactive terminal unless `--allow-non-interactive` is given, so the secrets are printed only to the operator's screen. |
| ops/management/commands/demo_totp.py | yes | — | Refuses unless `settings.IS_DEV`, which comes from an explicitly required `SALLIMHA_ENV`. |
| ops/management/commands/seed_demo.py | yes | V1 note | Refuses unless `settings.IS_DEV`, and `--reset` (flush) is gated the same way. The parked demo cars use the retired-flow intake functions (section 3). |
| ops/models/__init__.py | yes | — | Re-exports only. |
| ops/models/incidents.py | yes | B02-15 | Constraints are sound. The `AssistedVerification` docstring still refers to the code. |
| ops/models/org.py | yes | B02-15 | The `Event.timings` comment says "snapshot", but the field holds per-event overrides. |
| ops/models/outage.py | yes | B02-15 | Constraints are sound. The `Kind` comments describe the pre-ADR-0011 roles. |
| ops/models/staff.py | yes | B02-15, V1 | Constraints match the docs. The `mfa_locked_at` comment is stale. `phone_hash` and `wa_user_id` serve only the retired flow. |
| ops/models/tickets.py | yes | V1 | Constraints match docs/02 and ADR-0013 (pin whole or absent, cancellation only before parking, delivered has actor and time). `CollectionCode` is used only by the retired flow. |
| ops/models/vehicles.py | yes | — | Sized for the catalogue: names reach at most 14 and 25 characters against limits of 60 and 80. |
| ops/models/work.py | yes | B02-04 | The constraints match ADR-0014: one live job and one live intake per valet, one live task per ticket, one open request per ticket. `Alert.dedupe_key` is unique, which is where B02-04 bites. |
| ops/permissions.py | yes | — | Role rank and event scope are correct. Every caller in this batch that passes no event adds its own organisation check. |
| ops/services/__init__.py | yes (0 bytes) | — | Empty package marker. |
| ops/services/alerts.py | yes | B02-04 | An idempotent insert inside a savepoint. A colliding key is dropped silently. |
| ops/services/carryover.py | yes | B02-16, B02-01, B02-03, B02-15 | Release skips the safety-hold check and never moves the ticket out of UNCLAIMED. Propose and approve ignore a live move. |
| ops/services/config.py | yes | B02-08 | Validated, versioned and audited. One cross-field rule is missing. |
| ops/services/contact.py | yes | — | Scoped to the event, audited, and the number is returned only to supervisors and admins. The view is deliberately not replay-stored (`console/views.py` ContactView). |
| ops/services/events.py | yes | B02-13, B02-15 | Close checks are correct: live tasks, open requests, unresolved tickets, open shifts. |
| ops/services/guest_identity.py | yes | B02-13 | Phone or BSUID matching follows docs/11 #7. |
| ops/services/guest_messages.py | yes | B02-13 | Status mapping and resend follow ADR-0013. The resend runs under the ticket lock. |
| ops/services/incidents.py | yes | B02-12, V1 | `attach_photo` is reachable only from the retired flow and does no actor or scope check of its own. |
| ops/services/localtime.py | yes | B02-14 | Refuses offsets, which is correct. `venue_zone` is unused. |
| ops/services/location.py | yes | — | Pin rules match ADR-0013. DRF `FloatField` already refuses NaN and infinity before this code runs. |
| ops/services/media.py | yes | B02-10 | Private storage with no path traversal. The WebP signature check is weak. |
| ops/services/opening.py | yes | B02-07 | Dead-letter replay is scoped to the organisation and audited. The not-started count disagrees with the dashboard. |
| ops/services/outage.py | yes | B02-04, B02-05, B02-06, B02-09, B02-14, B02-15, V1 | Holds most of the batch's issues. |
| ops/services/ratings.py | yes | V1 | Deduplicated by message id and run under the ticket lock. The `valet.praise` enqueue serves only the retired flow. |
| ops/services/relevance.py | yes | B02-13, V1 | The `guest.*` checks are correct. `_offer_open` is unused, and it and the `valet.*` and `guest.ready` hooks serve only the retired flow (V1). |
| ops/services/reports.py | yes | B02-07, B02-15 | Exports are admin-only and audited with counts. The dashboard counts deactivated staff as available. |
| ops/services/retention.py | yes | B02-01, B02-02, B02-11 | The protection subqueries are correct. Coverage is incomplete, and storage deletion is not ordered against the transaction. |
| ops/services/staffdir.py | yes | B02-07, B02-15 | Setup codes, the controlled admin procedure and the role rules match ADR-0011 and ADR-0012. The setup counter commits, because the setup view is not inside an outer transaction. |
| ops/services/vehicles.py | yes | — | Validation matches ADR-0015. `ensure_catalogue` repeats migration 0013's loader, which is acceptable because it runs only in tests and the demo. |
| ops/data/README.md | yes | — | Provenance and licence match ADR-0015. |
| ops/data/LICENSE-global-car-models.txt | yes | — | MIT text with its copyright line, as the licence requires. |
| ops/data/vehicle_catalogue_2026_11.json | validated (not read line by line) | — | A read-only `python3 -I` one-liner checked it. Top-level keys are makes, sources and version (`2026-11`). There are 101 makes and 1,950 models, which matches ADR-0015. Every make has the same four keys with the right types. There are no duplicate makes (exact, case-folded or Arabic) and no duplicate models within a make. Nothing is empty, has stray whitespace, or contains control or format characters. The longest names are 14 (English make), 11 (Arabic make) and 25 (model), against limits of 60, 60 and 80. 41 makes have Arabic names. Aliases exist for Chevrolet, GMC, Hyundai and Mercedes-Benz, and the Turkey-only brands are absent. |

39 rows: 38 files plus the JSON.

## 2. Findings

Severity counts: critical 0, high 1, medium 4, low 11.

The ids are not in severity order: B02-16 was added last and is listed first.

### B02-16 — high — Safety hold: releasing a carryover car to its owner ignores an active hold
- **Evidence**
  - `ops/services/carryover.py:57-76`: `release_carryover` never calls `holds.handover_blocked` or any other hold check. The view adds none (`console/views.py` ReleaseCarryover).
  - Holds can be placed on unclaimed cars: `holds.allowed_actions` offers `place_hold` for UNCLAIMED (`ops/services/holds.py:69-70`), and `place_hold` has no state check (`:17-30`).
  - The normal handover refuses while a hold is active (`handover`), and so does the reconciled one (`outage.py:390-391`).
- **Scenario**
  1. A car is held overnight as unclaimed, and a supervisor places a handover-blocking hold (for example an identity dispute, or police interest).
  2. Next day someone claims the car, and an admin records the release as `collected_verified`.
  3. The car and key leave with the hold still active and never cleared or reviewed.
- **Why it matters**
  - The README lists "holds block [handover]" as protected behaviour.
  - SYSTEM_OVERVIEW §4 says a safety hold "is never bypassed".
  - The admin could clear the hold first, with a reason. The point is that the release skips that explicit, audited step.
- **Fix**
  - Under the ticket lock in `release_carryover`, refuse with `handover_blocked` while `holds.handover_blocked(ticket)` is true.
  - Also refuse a `moved_to_storage` release while a dispatch-blocking hold is active.
  - Add a test: a hold on an unclaimed car, then release, then refusal.
- **Confidence:** 85

### B02-01 — medium — State model / retention: a released carryover ticket stays UNCLAIMED, so retention never reaches it
- **Evidence**
  - `ops/services/carryover.py:57-76`: `release_carryover` releases the key hook and marks the case RELEASED. It never changes `ticket.state`, which stays `UNCLAIMED`, and it does not bump `version`.
  - `ops/services/retention.py:18` and `:30-33`: tickets become eligible for retention only in `CLOSED = [DELIVERED, CANCELLED]`, by `delivered_at` or `cancelled_at`.
  - No code path anywhere moves a ticket out of UNCLAIMED (`grep UNCLAIMED`).
  - The documents disagree:
    - `docs/SYSTEM_OVERVIEW.md:107` draws `UNCLAIMED --> DELIVERED: key and car released to the owner`.
    - docs/02 lists UNCLAIMED with "Separate carryover case" as its exit.
    - The code follows neither as a terminal state.
- **Scenario**
  1. A car is left overnight. An admin approves the carryover, and the next day releases it with "collected_verified".
  2. Whatever `guest_contact` and `intake_photos` retention is set, that ticket's encrypted number, its masked number and any stored customer messages are never redacted. Its intake photos are never deleted.
  3. The number stays revealable through Contact customer (`contact.py:14`) and exportable through `guest_phone_rows`.
  4. The ticket also counts as "unclaimed" in every report forever.
- **Fix**
  - This needs an owner decision (CLAUDE.md: do not reinterpret a state). Record it in an ADR. The two options are:
    - (a) Retention treats a ticket whose carryover case is RELEASED as closed at `released_at`. This adds `Q(state=UNCLAIMED, carryover_cases__status="RELEASED", carryover_cases__released_at__lt=cutoff)` to `_closed_before` and needs no new state.
    - (b) A collected release moves the ticket to a terminal state.
  - Fix the SYSTEM_OVERVIEW diagram to match whichever is chosen.
  - Add a regression test: release, then run retention, and expect redaction.
- **Confidence:** 85

### B02-02 — medium — Sensitive data / retention: guest-contact retention misses the webhook inbox and unbound replies
- **Evidence**
  - `ops/services/retention.py:36-53` and `:61-81` redact only `GuestBinding` and delete `GuestMessage`.
  - The inbox keeps the raw number:
    - `messaging/webhook.py:46-49` stores `asdict(Inbound)` as `WebhookInbox.payload`.
    - That includes `from_phone`, the raw E.164 number (`messaging/parse.py:30-33`, `:55`), and the customer's free `text`.
    - Nothing ever deletes or minimises inbox rows (the only references are in `webhook.py` and `inbound.py`).
  - `MessageOutbox.to_phone_enc` holds replies to unbound senders (`messaging/flows/guest.py:23`) and is never purged either.
- **Scenario**
  1. An admin sets guest-contact retention to 30 days and applies it.
  2. Bindings are redacted, but every customer number that ever wrote or tapped a button stays in `messaging_webhookinbox.payload`.
  3. Those numbers are in plaintext, which contradicts SYSTEM_OVERVIEW §6 ("Customer phones … are encrypted").
  4. So does every help message the customer typed.
  5. A backup or database read exposes them indefinitely.
  6. The retention preview reports the job as done.
- **Fix**
  - Extend `retention.apply` with an inbox step: for PROCESSED or DEAD rows older than the guest-contact period, blank `from_phone`, `from_user_id` and `text` in `payload`, or delete the rows past a short operational window.
  - Clear `to_phone_enc` and `to_phone_hash` on terminal outbox rows past the same period.
  - Count both in the audit summary.
  - Cross-batch: whoever reviews `messaging/webhook.py` should also decide whether the payload should hold the number at all, for example a keyed hash plus an encrypted copy.
- **Confidence:** 85

### B02-03 — medium — Custody: carryover can be proposed, approved and released while a valet holds the car on an accepted move
- **Evidence**
  - `ops/services/carryover.py:24` (propose) and `:42-44` (approve, under the ticket lock) check only `state == PARKED` and the absence of an open retrieval request. Neither checks for a live `Task`.
  - `release_carryover` (`:63-68`) releases the key occupancy without checking either.
  - The UI offers the action: `console/live.py:150-151` adds `propose_unclaimed` to the actions while a move is live (only `relocate_start` is suppressed).
  - A move keeps the ticket PARKED (`relocation.py:69`).
  - `complete_relocation` (`relocation.py:248-275`) checks only the task's status, not the ticket's state, so it later writes a new place and hook onto an UNCLAIMED or released ticket.
- **Scenario**
  1. At the end of the night, a supervisor moves a car to the storage zone, and valet V accepts, so V now holds the car and key.
  2. The supervisor also proposes it as unclaimed, and an admin approves "custodian: venue security".
  3. The records now name venue security as the custodian while V is physically driving the car under a live task.
  4. If the admin releases the carryover before V records the new place, the hook is freed. V's completion then finds no occupied hook and creates a new `KeyOccupancy` (`relocation.py:275-280`). That re-occupies a hook for a car the record says is gone.
  5. This conflicts with "an accepted job cannot be handed to another person without resolving custody".
- **Fix**
  - In `propose_unclaimed` and `approve_unclaimed` (under the ticket lock), refuse with `invalid_state` while `ticket.tasks.filter(status__in=LIVE_TASK_STATUSES).exists()`.
  - Hide `propose_unclaimed` in `live.allowed_actions` while `move` is set.
  - Add a test: an accepted move, then propose or approve, then refusal.
- **Confidence:** 80

### B02-04 — medium — Correctness: a declared WhatsApp outage alerts only the first open event
- **Evidence**
  - `ops/services/outage.py:92-94` raises one alert per open event, but every alert uses the same `dedupe_key=f"whatsapp_outage:{window.id}"`.
  - `Alert.dedupe_key` is unique (`ops/models/work.py:165`).
  - `raise_alert` swallows the `IntegrityError` and returns None (`ops/services/alerts.py:9-14`).
- **Scenario**
  1. An organisation runs two operations at once, and an admin declares the customer WhatsApp outage.
  2. Only the first event returned by `Event.objects.filter(...)` gets the critical "Customer WhatsApp outage declared" problem.
  3. The other event's Problems list shows nothing. Its banner still appears, because it comes from `active_whatsapp_outage` (`console/live.py:43-45`).
  4. The function's intent of one alert per event is silently defeated.
- **Fix**
  - Use `dedupe_key=f"whatsapp_outage:{window.id}:{event.id}"`.
  - Add a test with two open events.
- **Confidence:** 95

### B02-05 — low — Data consistency: reconciled handover leaves the released offer's attempt PENDING
- **Evidence**
  - `ops/services/outage.py:400-407` sets a live OFFERED retrieval task to RELEASED, but does not touch its `AssignmentAttempt`.
  - The other release paths close it: `retrieval.supersede_offer` sets SUPERSEDED (`ops/services/retrieval.py:86`), and `dispatch._release_offer` sets an outcome (`dispatch.py:273`).
- **Scenario:** after a reconciliation, the attempt history shows an offer that is "pending" forever. Offer-outcome analysis (`failed_offers`, reports) then disagrees with the task table.
- **Fix:** mark PENDING attempts of the released tasks as SUPERSEDED with `responded_at=now`, as `supersede_offer` does.
- **Confidence:** 75

### B02-06 — low — Consistency: reconciled intake bypasses the plate entry path and fixes the customer language to Arabic
- **Evidence**
  - `ops/services/outage.py:196-197` and `:221-223`: `record_intake` refuses an empty plate, and its search key is normalised (`core/plate.search_key` folds digits and Saudi letters). But it stores the typed text as `vehicle_plate` with `plate_kind=""`, unlike every other path, which sets the kind through `intake.vehicle_entry`:
    - Saudi plates are kept as entered;
    - other plates have their spaces collapsed and are upper-cased (ADR-0013).
  - It runs no duplicate check (`intake.possible_duplicate`), although ADR-0013 says a duplicate is shown before registering.
  - `:233` and `:273` (start_intake): the binding and registration language are hard-coded `"ar"`.
- **Scenario**
  1. A reconciled car appears with no plate kind, so it is shown as neither "Saudi" nor "other".
  2. It may duplicate an active ticket for the same plate without the confirmation the other paths require.
  3. An English-speaking customer receives the queued ticket in Arabic.
- **Fix**
  - Build the vehicle with `intake.vehicle_entry` and `apply_vehicle`, as `start_intake` does through `vehicle_from`, using `plate_kind` from the form (or OTHER).
  - Apply the duplicate check, with `confirm_duplicate`.
  - Accept a `language` argument in both functions.
- **Confidence:** 70

### B02-07 — low — Reporting: team counts disagree between screens, and a deactivated person shows as available
- **Evidence**
  - `ops/services/reports.py:153-161` iterates every open shift without filtering on `staff__enabled`.
  - `staffdir.deactivate` (`ops/services/staffdir.py:196-219`) does not end the shift, which is by design ("never a silent release"). A valet deactivated mid-shift with no live task is therefore tallied "available" on the dashboard.
  - `ops/services/opening.py:22-23` counts every assigned person without a shift, supervisors and admins included.
  - The dashboard counts valets only (`reports.py:167-168`).
- **Scenario**
  - With the demo seed (the supervisor is assigned and has no shift), the opening check reports one "assigned, not started" person while the dashboard reports 0.
  - A deactivated valet keeps raising the "available" count, although dispatch would never use them (`shifts.on_duty` checks `enabled`).
- **Fix**
  - Show disabled staff as `unavailable` (or "deactivated") in `dashboard`.
  - Share one "assigned valets not started" helper, filtered to `role=VALET`, between both screens.
- **Confidence:** 75

### B02-08 — low — Validation: the wait warning may be set later than the critical wait
- **Evidence**
  - `ops/services/config.py:65-66` checks only `offer_window_s <= hard_limit_s`.
  - The bounds (`:13-17`) allow `wait_warning_s=7200` together with `wait_critical_s=60`.
  - `dispatch.py:505-508` then raises "very late" before "late".
- **Fix:** also refuse `after["wait_warning_s"] > after["wait_critical_s"]`.
- **Confidence:** 80

### B02-09 — low — Concurrency: the "windows never overlap" rule for system outages is not race-safe
- **Evidence**
  - `ops/services/outage.py:331-335` locks only the existing overlapping rows (`select_for_update().filter(...).exists()`).
  - Two concurrent recordings of overlapping new windows both see none and both insert.
  - `console/views_outage.py:174-179` `_window_at` then picks `.first()` arbitrarily.
- **Fix:** lock the organisation row (`Organization.objects.select_for_update().get(pk=org.pk)`) before the check, or add an exclusion constraint.
- **Confidence:** 70

### B02-10 — low — Upload validation: the WebP check accepts any RIFF file
- **Evidence:** `ops/services/media.py:90` and `:98`. The WebP signature is just `b"RIFF"`, so a WAV or AVI labelled `image/webp` is stored as an intake photo.
- **Fix:** also require `data[8:12] == b"WEBP"`.
- **Confidence:** 85

### B02-11 — low — Retention: object deletion is not ordered against the transaction
- **Evidence**
  - `ops/services/retention.py:73-78` deletes every storage object inside `transaction.atomic()` and only then marks the rows.
  - If the store fails on object N (for example an S3 network error), the database rolls back but objects 1 to N-1 are already gone. Their `Media` rows stay live, and the media view returns `not_found`.
- **Fix**
  - Mark rows first and delete objects after commit (`transaction.on_commit`, which tolerates a missing object on retry).
  - Alternatively, delete per row in its own small transaction.
- **Confidence:** 70

### B02-12 — low — Audit accuracy: a complaint opened from a guest rating is audited as a console action
- **Evidence**
  - `ops/services/incidents.py:12-14` always uses `channel="console"`.
  - `:64` (`open_complaint_from_rating`, called from `ratings.record_rating`, whose source is WhatsApp) therefore records `system` on `console`.
  - The rating's own audit uses `channel="whatsapp"` (`ratings.py:39`).
- **Fix:** give `_audit` a `channel` parameter and pass `"whatsapp"` from `open_complaint_from_rating`.
- **Confidence:** 80

### B02-13 — low — Duplication: the "active ticket" state set is defined four times
- **Evidence**
  - `events.py:11` `UNRESOLVED_TICKET_STATES`
  - `guest_identity.py:13` `ACTIVE_TICKET_STATES`
  - `guest_messages.py:23` `OPEN_STATES`
  - `relevance.py:9` `ACTIVE`
  - All four are the same RECEIVED/PARKED/RETRIEVING/READY set.
- **Cost:** a future state change (for example any outcome of B02-01) must be applied in four places. Missing one silently changes who may message or contact a customer.
- **Fix:** define one `Ticket.ACTIVE_STATES` (or put it in `ops.models`) and import it.
- **Confidence:** 85

### B02-14 — low — Dead code and small inconsistencies (mostly outage.py)
- **Unused helper:** `localtime.venue_zone` (`ops/services/localtime.py:10-11`).
- `relevance._offer_open` (`ops/services/relevance.py:16-20`) is also unused, but it belongs to the retired `valet.offer` hook, so it is marked V1 in section 3 and not proposed for deletion.
- **`record_intake`:**
  - `outage` is now mandatory (`:181-183` raises), so these branches are dead: `if … else:` at `:183`, `if outage is not None` at `:238`, and `outage.id if outage else None` with `confirmed_via or "reconciliation"` at `:243`.
  - The `confirmed_via` parameter is never passed by its only caller (`console/views_outage.py:191`).
- **Unused `now` parameters:** `report_whatsapp_outage` (`:60`) and `relay_intake_photo` (`:290`).
- **Wrong refusal code:** `reconcile_handover` answers an invalid `method` with `reason_required` (`:369-370`).
- **Optional reason:** `end_whatsapp_outage` accepts an empty reason (`:112`), while declaring requires one.
- **Fix**
  - Delete `venue_zone` and the dead branches, and drop the parameters.
  - Return `method_invalid`.
  - Require the end reason, or document why it is optional.
- **Confidence:** 90

### B02-15 — low — Comments that no longer match the code (old roles, old channel, removed code)

| Location | What is stale |
|---|---|
| carryover.py:1-2 | "manager approves", "a manager's … release" |
| events.py:26 | "Managers close" |
| incidents.py:1 | "manager+" |
| reports.py:4-5 and :65 | "Manager exports", "(manager+)" |
| outage.py:3-11 | Module docstring: "a supervisor declares the outage. While it is open — and only then — a supervisor may record…", which is not true in app mode, and "a manager records" |
| outage.py:61-62 | "tells managers" |
| outage.py:79 | "only managers and above" |
| outage.py:177-179 | "a manager records", "During a WhatsApp outage use start_intake…" |
| models/outage.py:10-11 | "declared live by a supervisor; enables relayed actions", "recorded … by a manager" |
| models/org.py:55 | `Event.timings` is described as a "snapshot of OperatingConfig timings at creation", but it holds per-event overrides that are merged over the live configuration (`dispatch.timings`, `dispatch.py:50-54`). `create_event` never fills it. |
| models/staff.py:35 | "locked until an admin re-issues enrolment". Since ADR-0012 only `grant_admin_access` clears it. |
| staffdir.py:190 | "admin must issue". Since ADR-0012 the controlled procedure issues it. |
| models/incidents.py:71 | "when the guest cannot use the code". Since ADR-0014 there is no code in the app. |

- **Fix:** reword each to ADMIN, the app channel and the controlled procedure. Keep the retired-flow wording only where marked V1.
- **Confidence:** 90

## 3. Retired flow and old roles (decision V1: marked, not proposed for deletion)
- **`incidents.attach_photo`** (`ops/services/incidents.py:77-90`)
  - Reachable only from `messaging/flows/valet.py:316-323`.
  - It does no actor or scope check of its own: it trusts the token the flow issued. If it is ever reused from the app, it needs `require` and an event check, because without them it is an object-scope gap.
  - It is the only creator of INCIDENT media, so the `incident_evidence` retention key does nothing in app mode.
- **`relevance.register`**
  - `relevance._offer_open` (`:16-20`) is unused. It was evidently meant as the stricter check for `valet.offer`: it also checks the assignee and the deadline. Decide under V1 whether to wire it in or retire it with the flow.
  - The `valet.offer`, `valet.relocation_offer`, `valet.assigned` and `valet.relocation_accepted` hooks serve only the retired flow, because staff messages are never queued in app mode (`messaging/outbox.py:43-44`).
  - So do `guest.ready` with `_code_still_valid`, and `guest.ready` in `guest_messages.WATCHED`.
- **`ratings.record_rating`:** the `valet.praise` enqueue is suppressed in app mode.
- **Models:** `CollectionCode`, and the code revocation in `reconcile_handover`. `Staff.phone_hash` and `Staff.wa_user_id` are read only by `messaging/flows/valet.py:39-46`.
- **`outage.relay_allowed`:** the WhatsApp-outage branch, and the `no_active_outage` refusal in `_relay_guard`.
- **`seed_demo._activity.park`**
  - It parks the two demo cars through `intake.register_vehicle`, `confirm_guest_phone` and `record_vehicle`, the retired free-text path.
  - Those functions are therefore not retired-only; deleting the retired flow needs the seed rewritten to `register_with_guest` and `park`.
  - The demo's parked tickets also lack `plate_kind`, make, model and colour, unlike every ticket the app creates.

## 4. Checked, no finding
- **Demo commands:** `seed_demo` and `demo_totp` refuse outside `settings.IS_DEV`. `SALLIMHA_ENV` must be named explicitly (settings `ENVIRONMENT`), so a misconfigured server cannot fall back to local. `admin_access` refuses a non-interactive terminal.
- **Secrets in the idempotency table:** the setup-code and contact-reveal views are deliberately not replay-stored (`console/views_admin.py` StaffSetupCode; `console/views.py` contact view), so neither code nor number is kept in `IdempotencyRecord`.
- **Setup attempt limit:** `setup_step` (`console/auth_flow.py:164-186`) is not inside an outer transaction, so the failed-attempt increment commits as the comment at `staffdir.py:164` claims.
- **Atomicity:** these services' create-and-audit pairs open no transaction of their own (`ATOMIC_REQUESTS` is False), but each POST caller was checked and runs under `idempotent_post`, which wraps it in `transaction.atomic`:
  - `propose_unclaimed`, `approve_unclaimed`, `release_carryover` and `open_incident`, through `TicketCommand.post` (`console/views.py:231-237`);
  - `annotate` and `reactivate`, through `IncidentNote` and `StaffReactivate` (`console/views_admin.py`);
  - `create_event` (CreateEvent);
  - `report_whatsapp_outage` and `relay_intake_photo` (`console/views_outage.py`).

  The two deliberate exceptions are the setup-code and contact-reveal views. They are not replay-stored, so they are not wrapped, and their services do one transaction or a single write.
- **Admin access procedure:** `grant_admin_access` follows ADR-0012:
  - the session epoch is bumped before `mfa.issue_secret`, which itself uses `update()` and `refresh_from_db()`, so the bump is not overwritten;
  - the two-person rules and the `first_admin` gate are as approved.
- **Relayed parking:** `relay_parked` calling `start_parking` again is safe, because `start_parking` returns early when parking has already started (`intake.py:350-351`).
- **Pin coordinates:** DRF 3.18 `FloatField` refuses non-finite values, so `location._coordinate` never sees NaN.
- **Sensitive data:** no file in this batch logs a phone number, code or token, and no audit summary contains one. Summaries do hold ids, counts, free-text reasons, custodian and operator names, and template wording. `guest_phone_rows` is admin-only and audited with a row count. Staff phones are kept in plain form as the sign-in name (ADR-0011), which is not a defect.
- **Indexes:** no index problem was demonstrated for the queries in this batch, given pilot volumes. The per-shift queries in `dashboard` and `event_report` are N+1 but bounded by team size.
