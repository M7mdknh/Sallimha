# Supervisor registers cars; valets park them from a waiting list (design)

Date: 2026-12-16. Status: approved by the owner 2026-12-16; built (ADR-0031). As built: the offer route is `offer-parking` (AT-59), the
alert has its own switch `VALET_PARK_ALERTS`, and only an accepted job counts as holding the car. Decision record to write: ADR-0031.

## Why
At a busy entrance many cars arrive together while the valets are still out parking. Today only a valet can register
a car, one at a time, so the entrance queues. The owner wants the supervisor to take in several cars quickly (the car's
details only), and the valets to park them as jobs from the app.

## Goals
- A supervisor registers a car on the live project page with the same details a valet enters: the customer's number
  and language, the plate, and the paired card number (ADR-0022). Several in a row, without waiting for any valet.
- The customer gets their WhatsApp ticket at that moment (unchanged message, `guest_ticket`).
- The car appears to the project's valets as a job, «سيارات بانتظار الركن», beside the car requests.
- A valet takes one («سأركنها») and continues exactly as today: photos, start parking, spot and key hook.
- The supervisor can assign a waiting car to a named valet.
- Valets on shift get a WhatsApp alert that a car is waiting to be parked (new template, owner submits it).

## Non-goals
- No change to how a valet registers a car themselves.
- No automatic assignment: valets choose, or the supervisor assigns (ADR-0014 spirit).
- Supervisors do not take photos or park.

## Anti-goals (a failure even if it works)
- A car with nobody accountable for it: between the entrance and a valet taking it, the registering supervisor holds it.
- Custody passing to a valet without their action: an assigned car is an offer the valet accepts (as a car request
  handed by the supervisor today); a lapsed or declined offer returns it to the list.
- A waiting car silently forgotten: it blocks closing the project like any car not parked, and the live page shows how
  long each has waited.

## Approaches considered
- **A, chosen by the owner:** a "waiting to be parked" list. The supervisor registers; any valet takes or the supervisor
  assigns; parking continues as today.
- B: the supervisor registers and hands each car to a valet. Dropped: valets cannot pick, the supervisor becomes the
  bottleneck at the busy moment.
- C: a quick note now, full registration by the parking valet. Dropped: the customer would get the ticket later and may
  leave without it.

## How it works (decided)
1. **Registering (supervisor).** Live page → «تسجيل سيارة»: number, language, plate, card number; the duplicate-plate
   check and card-in-use check as for valets. One transaction creates the ticket (state RECEIVED, `registered_by` = the
   supervisor), records the car, binds the customer and queues `guest.ticket`. **No job is created.** Audited
   (`ticket.register`, channel console). Only a supervisor or admin of that project, project open.
2. **Waiting list.** A waiting car = a RECEIVED ticket with no live job and parking not started. Valets of the project
   see them oldest first, with number, plate and car, and how long it has waited; the supervisor sees the same list on
   the live page.
3. **Taking (valet).** «سأركنها» creates the valet's registration job for that car (INTAKE, accepted), under the same
   locks and rules as today: valet in this project and available, at most one registration job at a time (database
   rule), first tap wins. The valet then does photos → start parking → spot and hook as today. Audited.
4. **Assigning (supervisor).** On a waiting car, «إسناد إلى» a named valet who is available: an offer (INTAKE,
   offered) the valet accepts or declines in the app, with the usual offer time limit; lapsed or declined → back to the
   list. Audited.
5. **Alert.** On registration, valets on shift and not on a break get `valet.park_alert` (WhatsApp template
   `valet_park_alert` / `valet_park_alert_ar`, Utility, ticket and place, button to `/work`), only when
   `VALET_WHATSAPP_ALERTS` is on, as the request alert.
6. **Corrections and cancelling** while waiting: the supervisor uses the existing car panel (correct number or car;
   cancel with the customer-has-car-and-keys confirmation).
7. **Closing a project** is refused while a car waits (it is RECEIVED), as today.

## Constraints
- Every job names its holder (database). Hence: no job until taken or assigned.
- One registration job per valet; one live job per car (database rules unchanged).
- Scope checked server-side on every lookup; supervisors only in their projects.
- The new alert template must be approved before `VALET_WHATSAPP_ALERTS` sends it; until then it is skipped like the
  request alert.

## Left to the builder
- Exact screen layout of the supervisor's form (reuse the valet's registration form component if practical).
- How an offered registration job expires (reuse the worker's offer expiry for this job type).
- Wording of the new strings and the alert template text (owner submits the template).
- Tests: the registration, the take race (two valets, one wins), assign/accept/decline/lapse, the alert, scope, closing
  refused; e2e: supervisor registers two cars, two valets park them.
