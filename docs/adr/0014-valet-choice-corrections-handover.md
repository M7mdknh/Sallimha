# ADR-0014 — Valets choose their work, fix their own registrations, hold two jobs, and hand over without a code

- Status: **Accepted 2026-11-18**, from the user's message of 18 Nov 2026 after testing the demo, and their answers
  the same day:
  - **Choosing work:** an open list, everyone at once.
  - **Untaken requests:** the supervisor is alerted and can hand the request to a named valet.
  - **Collection code:** removed.
  - **CLAUDE.md:** updated to match this record.
- Supersedes:
  - **ADR-0003 #3 (one live task per valet):** now one car to bring back or move, plus one registration.
  - **Automatic dispatch (docs/03) in the staff app:** the parker-first affinity, longest-idle offers and their
    cooldown.
  - **The collection code at handover in the staff app:** docs/01 §6, docs/04 `guest.ready`, and AT-14 and AT-15 as
    applied to the app.
  - **ADR-0013's "a number changed after the ticket was sent is corrected only by a supervisor":** the registering
    valet may now correct it before Start parking.
  - **"Only a supervisor cancels after the ticket was sent":** the registering valet may now start over before Start
    parking.
- Unchanged:
  - Exactly one open retrieval request per ticket, and one live task per ticket.
  - Offers count as reservations.
  - Shift, scope and availability are rechecked on every mutation.
  - Custody: an accepted job never moves to another person automatically.
  - Safety holds block dispatch and handover.
  - Photos before movement; explicit parking completion; idempotency keys; the three roles; side-effect-free reads
    (ADR-0012).
  - The retired valet WhatsApp flow (`STAFF_CHANNEL=whatsapp`). ADR-0011 keeps it with its tests until the pilot
    confirms it can be deleted. It keeps automatic offers, the code and one live task. Everything below applies to
    the staff app.

## Context
Testing the demo, the user hit a registration they could neither finish nor fix. It was ticket #003, which the demo
seed had created with no plate or description: Start parking refused it, and the app offered no correction or way
out. They also asked for four changes:
- Valets fix their own mistakes.
- A valet may bring a car back while holding a car to park ("more efficient when there are few valets").
- Valets divide the work by choice rather than by forced offers.
- No code from the customer at handover. Supervisors are present and valets are under contract, so the code costs
  time and adds nothing.

## Decisions
1. **Demo seed.** Every unfinished registration the seed creates goes through the app's path
   (`register_with_guest`), so its valet can finish it.
2. **Corrections and Start over (the registering valet only).** Each is audited, and all three end at a fixed point:
   - **Car details:** the plate and description can be corrected until parking is recorded. The same duplicate
     check as registration applies, and the search key is recomputed. Endpoint:
     `POST /api/valet/tickets/<id>/vehicle`.
   - **The customer's number and message language:** only before Start parking, while the customer is still there.
     Endpoint: `POST /api/valet/tickets/<id>/phone`, using `retrieval.correct_phone_while_registering`, which shares
     the supervisor's revoke-and-reissue: the old binding and its tokens are revoked and a new ticket is sent. The
     contact state stays `UNCONFIRMED` (a fresh send, not a receipt question).
   - **Start over:** before Start parking, even after the ticket was sent. The valet gives a listed reason
     (`mistake` or `customer_left`) and confirms the customer has the car and key. The ticket is cancelled, the
     customer is told, and the car's details return to stage 1. Endpoint: `POST /api/valet/tickets/<id>/start-over`.
   - After Start parking, the supervisor corrects the number or cancels, as before.
3. **One car to bring back or move, plus one registration.**
   - The database constraint `one_live_task_per_staff` becomes two: `one_live_job_per_staff` (retrieval or move,
     offers count) and `one_live_intake_per_staff`.
   - A registration no longer makes a valet busy for a car to bring back, and a car to bring back no longer blocks a
     registration.
   - A pending break, and the valet's idle time, wait until both are finished.
   - Registration takes the dispatcher's per-event lock before its checks, so the retired flow's one-task rule holds
     even in a race.
   - The valet sees both cards; the supervisor's team row shows both, and whether the valet is free for a car.
4. **The open list (everyone at once).**
   - Nothing is offered automatically in the app (`dispatch_event` and `dispatch_all` do nothing there).
   - Every valet on the operation's shift sees every waiting request, longest wait first, with the plate,
     description, place, key hook and wait. "You parked it" marks the parker's car, without priority. Waits are
     marked late and very late, in words as well as colour.
   - A valet who is available, not waiting for a break, and not already bringing back or moving a car taps
     **I'll bring it** (`POST /api/valet/requests/<id>/take`). The take locks ticket → request and rechecks the
     shift, scope, hold and binding. The database allows one live car per valet. The first tap wins; others are told
     "another valet has taken it", and a repeat tap by the winner is calm.
   - The list is a read with no side effects. A new request sounds the alert (if enabled) for a valet who can take
     it.
5. **A request nobody takes.**
   - The existing `wait_warning` and `wait_critical` issues reach the supervisor, and the request shows late and
     very late on both screens.
   - The supervisor may **hand it to a valet** (`POST /api/tickets/<id>/offer-to`). That is an offer with the usual
     hard limit and the ADR-0012 acknowledgement: the valet accepts or declines in the app, and if it lapses the
     request returns to the list.
   - It is audited (`dispatch.handed`) and offered only to a valet free for a car.
   - This replaces "the supervisor never chooses the valet" for relayed acceptance: the supervisor now chooses when
     handing over.
6. **Handover without a code (staff app).**
   - Ready sends `guest.car_ready` with the pickup point and the ticket number to show, and no code. A number
     corrected while the car waits gets the same message, and it is never sent for a delivered car.
   - Delivered needs no code: the card shows the ticket number and car in large type to compare with the customer's
     WhatsApp ticket, then one tap. A safety hold still blocks it.
   - It is audited as `verification: ticket_shown`. The supervisor's assisted handover remains for a customer
     without their phone.
   - The app's code endpoint, step and copy are removed.

## Security trade-offs (surfaced to the user; their decision)
- **Handover proof.** The code stopped a stranger who had seen or copied someone's ticket from claiming the car. The
  remaining check is the valet comparing the ticket on the customer's own WhatsApp with the car's plate. The
  automated commit review rated the removal HIGH. The user chose it knowingly; a lighter alternative (the last
  digits of the customer's number) is available if they change their mind.
- **Valet phone correction.** Before Start parking, a valet could send a ticket to another number without a
  supervisor's prompt. The correction is audited (`guest.phone_corrected`, `by_valet: true`), and the old link stops
  working. The automated review rated it MEDIUM. Its structural point was applied: a separate, explicit function,
  with the supervisor's function back to its original check. An alert on every valet correction was not added,
  because the user asked not to over-secure.

## Consequences
- Acceptance tests change:
  - **AT-09:** a registration and a car to bring back no longer contend in the app.
  - **AT-14 and AT-15:** no code in the app.
  - **New:** AT-81 to AT-87.
- Templates: `guest.car_ready` is new and needs Meta approval with the others when staging starts. `guest.ready`
  stays only for the retired flow.
- Reports and the dashboard count a valet with two jobs once, as busy.
