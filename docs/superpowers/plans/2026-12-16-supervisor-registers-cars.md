# Supervisor Registers Cars Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A supervisor registers cars on the live page without a job; valets park them from a waiting list or by the
supervisor's offer.

**Architecture:** A waiting car is a RECEIVED ticket with no live task and `parking_started_at` null, registered by a
supervisor. Taking it creates the valet's INTAKE task (ACCEPTED); assigning creates an INTAKE task OFFERED with a hard
deadline, accepted/declined in the app or released by the worker's offer expiry. Everything after taking is today's
intake (photos → start parking → park).

**Tech Stack:** Django/DRF (`services/api`), React/Vite (`apps/web`), Playwright e2e (`tests/e2e`).

**Spec:** `docs/superpowers/specs/2026-12-16-supervisor-registers-cars-design.md`

## Global Constraints
- Every Task names an assignee; per valet at most one live INTAKE (OFFERED counts); one live task per ticket.
- Scope: supervisor/admin of the event (`scoped_event`); valets only their open shift's event.
- Customer ticket (`guest.ticket`) queued at supervisor registration, as for a valet.
- Valet alert `valet.park_alert` only when `VALET_WHATSAPP_ALERTS`; template names `valet_park_alert` (en),
  `valet_park_alert_ar` (ar); params `("ticket", "venue")`; URL button to `/work`.
- `make contract` after API changes; every route 200 in `tests/test_schema.py`; bodyless POSTs listed there.

## Review Focus
- Two valets tap «سأركنها» on the same car at once → exactly one gets it, the other sees "taken".
- An offered car whose valet ignores it → back on the list after the hard limit (worker expiry handles INTAKE offers
  without a request).
- A valet already registering a car → cannot take or be offered another (database rule, clear refusal).
- The supervisor cancels or corrects a waiting car → it leaves the list / list shows the new plate.
- Closing the project with a waiting car → refused.

---

### Task 1: Supervisor registration, waiting list and alert (backend)

**Files:** Modify `ops/services/intake.py`, `ops/services/staff_whatsapp.py`, `ops/services/relevance.py`,
`messaging/catalogue.py`, `console/views.py`, `console/urls.py`, `console/serializers.py`, `console/live.py`.
Test: `tests/ops/test_supervisor_intake.py`.

**Produces:**
- `intake.register_by_supervisor(actor, event, guest_phone, entry, language="ar", *, region="SA",
  confirm_duplicate=False, card_number: int, now=None) -> Ticket` (no Task; audit `ticket.register` channel console).
- `intake.waiting_cars(event) -> QuerySet[Ticket]` oldest first.
- `staff_whatsapp.alert_park(ticket, now) -> int`.
- `POST /api/events/<id>/intake` (body = `ValetIntakeRequest`) → `ValetIntakeResponse`.
- Live snapshot key `waiting`: `[{ticket_id, ticket, vehicle, since, registered_by}]`.

- [ ] Tests: registers with no task, ticket queued, audit; refused for a valet (403) and another org's event (404);
  closed event refused; card in use refused; `waiting_cars` lists it and drops it once a task exists or it is
  cancelled; alert queued per available valet only with the setting on; close_event refused while one waits.
- [ ] Implement (shared card-number allocation extracted from `register_vehicle`); run; commit.

### Task 2: Valet takes a waiting car (backend)

**Files:** `ops/services/intake.py`, `console/valet.py`, `console/views_valet.py`, `console/urls.py`,
`console/serializers.py`, `tests/test_schema.py`. Test: `tests/ops/test_supervisor_intake.py`.

**Produces:** `intake.take_waiting(staff, ticket_id, now=None) -> str` (`taken|duplicate|gone|busy|not_available`);
`POST /api/valet/waiting/<ticket_id>/take` → `OutcomeResponse`; work payload `waiting: [{ticket_id, ticket, vehicle,
since}]`, `can_park: bool`.

- [ ] Tests: take → valet's INTAKE ACCEPTED, `parked_by` later the valet; second valet → `gone`; valet holding a
  registration → `busy`; valet of another project → 404; then photos/start parking/park work unchanged.
- [ ] Implement under ticket lock + `lock_event`; run; commit.

### Task 3: Supervisor assigns (offer) (backend)

**Files:** `ops/services/intake.py`, `ops/services/dispatch.py` (`expire_offers`), `console/valet.py` (`_intake_step`
→ `"offer"` when OFFERED), `console/views_valet.py` (Accept/Decline route INTAKE), `console/views.py`, `console/live.py`
(action `assign_parking`). Test: same file.

**Produces:** `intake.offer_parking_to(actor, ticket, valet, now=None) -> Task`;
`intake.accept_parking_offer(staff, task_id, now=None) -> str` (`accepted|duplicate|stale`);
`intake.decline_parking_offer(staff, task_id, now=None) -> str` (`declined|stale`);
`POST /api/tickets/<id>/assign-parking {staff_id}`.

- [ ] Tests: offer → OFFERED with hard_deadline; accept → ACCEPTED; decline → RELEASED and back on list; expiry →
  RELEASED; offer to a busy/other-project valet refused; offered car not takeable by others.
- [ ] Implement; run; commit.

### Task 4: Screens

**Files:** `apps/web/src/valet/Register.tsx` (CustomerStage takes `submit`), `apps/web/src/pages/Live.tsx` (register
dialog + waiting list with assign), `apps/web/src/valet/MyWork.tsx` (waiting-to-park section), `valet/TaskCard.tsx`
(INTAKE offer), `api/client.ts`, `strings.app.ts`, `styles.css`.

- [ ] `make contract`; typecheck; e2e `tests/e2e/supervisor-intake.spec.ts`: supervisor registers two cars; valet A
  takes one and parks it; supervisor assigns the other to valet B who accepts and parks; customer tickets queued.
- [ ] Commit.

### Task 5: Records
- [ ] ADR-0031, roles doc row, onboarding template row + checklist text for `valet_park_alert`, PROGRESS; full suite;
  commit.
