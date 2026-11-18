# Valet choice, corrections and handover without a code — plan and ledger (2026-11-18)

Source: the user's message of 18 Nov 2026 (the stuck registration #003, mistakes need fixing, one return plus one
parking at once, valets choose their own work, no collection code). Answers given the same day:
- **Choosing work:** an open list. Every free valet sees every waiting request at once; the first tap wins; the
  parker's car is only marked "you parked it".
- **Untaken requests:** "late" then "very late" for valets and on the supervisor's queue; at "late" the supervisor
  gets an issue (the existing `wait_warning` alert) and can hand the request to a named valet.
- **Collection code:** removed. The valet compares the ticket number and plate with the customer's WhatsApp ticket
  and taps Delivered. Safety holds still block handover.
- **CLAUDE.md:** update the affected non-negotiable lines and point them to ADR-0014.

Decisions go in ADR-0014. Executed inline (no subagents); TDD per task; ledger below survives compaction.

## Global constraints
- PostgreSQL remains the authority: a claim is a locked, constrained transaction; the race has one winner.
- Exactly one open retrieval request per ticket (unchanged); at most one live task per ticket (unchanged).
- Per valet: at most one live INTAKE task and at most one live RETRIEVAL/RELOCATION task (offers count).
- Shift, enablement, event scope and availability are rechecked on every mutation, including a claim.
- Reads stay side-effect free (ADR-0012), including the open list.
- An accepted job is never handed to another person automatically (custody rule unchanged).
- Corrections revoke old guest credentials: the valet's phone correction reuses `retrieval.correct_guest_phone`.
- The retired valet WhatsApp flow (`STAFF_CHANNEL=whatsapp`, ADR-0011: kept with its tests until the pilot confirms
  deletion) keeps its previous behaviour: automatic offers, the code, one live task. The new rules apply to the app.
- Brand, three roles, stack and the ADR-0013 intake stages are unchanged. Synthetic data only; WhatsApp SIMULATED.

## Tasks
1. **Seed:** every unfinished registration the demo creates has car details (registered through
   `register_with_guest`). Red test: a seeded unfinished intake can be completed by its own valet.
2. **Corrections and start over (valet app):**
   - `POST /api/valet/tickets/<id>/vehicle`: the plate and description, while the valet owns the live INTAKE task
     (until parking is recorded). Duplicate check with `confirm_duplicate`, plate key recomputed, audited.
   - `POST /api/valet/tickets/<id>/phone`: the number and language, before Start parking, through
     `correct_guest_phone` (owning valet allowed before `parking_started_at`; supervisor rules unchanged).
   - `POST /api/valet/tickets/<id>/start-over`: `cancel_ticket` by the owning valet before Start parking, even after
     the ticket was sent; reason `mistake` or `customer_left`; the customer has the car and keys (confirmed).
   - Register stages 2–3: "Correct details" (phone and language only in stage 2) and "Start over" (stage 2).
3. **Handover without a code (app):** Ready sends `guest.car_ready` (no code); `deliver` needs no verified code;
   steps `bring` → `deliver`; the card shows the ticket number and plate large with "compare with the customer's
   WhatsApp ticket". The `code` endpoint, step and strings go from the app. Legacy flow keeps `guest.ready` + code.
4. **One return plus one registration:** constraints `one_live_intake_per_staff` and `one_live_job_per_staff`
   replace `one_live_task_per_staff`; `shifts.live_job/live_intake`; registration refused only by a live intake;
   offers and claims refused only by a live job; break and idle apply when no live task remains; the work read
   returns `task` (return or move) and `intake` separately; My work shows both; Register uses `intake`; supervisor
   team rows list both.
5. **Open list:** `dispatch_all` creates no retrieval offers in app mode; `dispatch.take_request(staff, request_id)`
   (locks ticket → request; QUEUED, PARKED, not held, binding live; valet on an open shift of that event, enabled,
   available, no live job); work read gains `requests` (eligible QUEUED requests, oldest first, `mine` when the valet
   parked it, `waited_s`, warning/critical limits) shown only to a valet who can take one; a sound when a new
   request appears; `POST /api/valet/requests/<id>/take`. Supervisor: `POST /api/tickets/<id>/offer-to` with a
   valet (an offer with the hard limit, accepted or declined in the app; on lapse back to the list); "Hand to valet"
   in the ticket panel. Race test: two valets, one request, one winner.
6. **Docs and checks:** ADR-0014; CLAUDE.md lines; docs/01–04, 06 (acceptance tests), 07, 09; README walkthrough;
   runbooks (identity dispute, stuck accepted task); contract regenerated; e2e updated (journey via the list and no
   code, corrections, two jobs); full backend, legacy and Playwright runs; demo restarted for the user.

## Ledger
Task 1: complete (301f111, tests: pytest tests/console/test_simulator_api.py → 9 passed)
Task 2: complete (0960e29, tests: pytest tests/app tests/ops/test_intake.py → pass; full backend before contract regen: only expected failures fixed; Playwright corrections + valet-app desktop → 5 passed)
Task 2: Ruling: the work read is split into task/intake now (planned for Task 4) — Register needs the intake on its own; before Task 4 a valet still holds one of them — cost if wrong: none, same data.
Task 2: Ruling: a valet's phone correction leaves contact_state UNCONFIRMED (a supervisor's sets CORRECTION_REQUIRED) — the customer is present, so it is a fresh send, not a receipt question (ADR-0013) — cost if wrong: the supervisor sees no confirm-receipt prompt after a valet's correction.
Task 3: complete (3d97a9b, tests: full backend → only schema failed before regen; legacy -m whatsapp_staff → 82 passed; Playwright desktop 14 passed)
Task 3: Ruling: the code stays for STAFF_CHANNEL=whatsapp (ADR-0011 keeps the retired flow and its tests until deletion is confirmed) — cost if wrong: dead code kept a little longer.
Task 3: Ruling (security review, MEDIUM): valet phone correction split into its own explicit function; no alert or old-number notice added — the user asked not to over-secure; the change is audited and surfaced in the report — cost if wrong: a valet could redirect a ticket before Start parking without a supervisor prompt.
Task 4: complete (a4af03a, tests: full backend 618 passed; legacy -m whatsapp_staff 84 passed; tsc ok)
Task 4: Ruling: registration takes lock_event (the dispatcher's advisory lock) so the retired flow's one-task rule survives the per-kind constraint — cost if wrong: registrations in one event wait briefly behind a dispatch pass.
Task 5: complete (225a1ad, tests: full backend 634 passed; legacy 88 passed; Playwright full 44 passed/0 failed/14 skipped + rerun 16 passed after the last My work change)
Task 5: Ruling: dispatch_event/dispatch_all return nothing in the app (no automatic offers); tests of the old dispatcher are marked whatsapp_staff — cost if wrong: none for the app; the retired flow keeps them.
Task 5: Ruling: the list shows to every valet on shift; Take buttons only when can_take (available, no break pending, no live car) — cost if wrong: a busy valet sees the queue without acting on it.
Task 5: Ruling: when cars are waiting, the list comes before the idle Register card — a waiting customer first — cost if wrong: one scroll for a new registration.
Task 6: docs — ADR-0014, CLAUDE.md (user-approved), docs 01/02/03/04/06/07/09, overview, README, runbooks, checklist, decisions V1–V3, evidence, screenshots.
Final: review (advisor, no subagent) — fixed: intake-transfer capacity (test RED→GREEN), car_ready failure issue (RED→GREEN), template inventory, screens captured; suite 637 backend / 88 legacy / Playwright 45-0-15 on HEAD; CI NOT RUN (not pushed).
