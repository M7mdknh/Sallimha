# ADR-0031: The supervisor takes cars in at the entrance; valets park them from a waiting list

Status: accepted by the owner, 2026-12-16. Design: [2026-12-16-supervisor-registers-cars-design.md](
../superpowers/specs/2026-12-16-supervisor-registers-cars-design.md).

## Context
At a busy entrance many cars arrive together while the valets are out parking. Only a valet could register a car, one
at a time (one live registration per valet, ADR-0014), so the entrance queued. The owner asked that the supervisor
take cars in (the car's details only), several in a row, and that valets park them as jobs from the app, with the
supervisor able to assign one; WhatsApp messages kept for both the customer and the valets.

## Decision
- **Registering.** On the live project page the supervisor (or an admin) of the project enters what a valet enters:
  the customer's number and language, the paired card number (ADR-0022), the plate and the car. One transaction
  creates the ticket (RECEIVED, `registered_by` the supervisor), binds the customer and queues their WhatsApp ticket.
  **No job is created**: every job names its holder (database rule), so until a valet takes the car the supervisor
  who registered it holds it (car at the entrance, keys with them). Audited `ticket.register` (channel console,
  `waiting`).
- **Waiting list.** A waiting car is a RECEIVED ticket, parking not started, with no live job. The project's valets
  see «سيارات بانتظار الركن», oldest first; the supervisor sees the same on the live page, an offered car showing to
  whom.
- **Taking.** «سأركنها» creates the valet's registration job (INTAKE, accepted) under the event lock; the first tap
  wins; at most one registration per valet still holds. The valet continues as with their own registration: photos,
  start parking, spot and key tag. `parked_by` is the valet; `registered_by` stays the supervisor. Audited
  `ticket.take_waiting`.
- **Offering.** For a waiting car nobody took, the supervisor offers it to a named valet who is on duty and not
  registering (INTAKE, offered, the project's hard limit). The valet accepts or declines in the app; declined or
  lapsed (the worker's offer expiry), the car returns to the list. Custody never moves without the valet's tap. This
  is the same exception tool as handing a request nobody took (ADR-0014), not routine dispatch: AT-59 still holds,
  and the route is `offer-parking` like `offer-to`. Audited `ticket.offer_parking*`.
- **Alert.** Valets on shift and not on a break get `valet.park_alert` (WhatsApp Utility templates
  `valet_park_alert` / `valet_park_alert_ar`, ticket and place, link to `/work`), only while its own switch
  `VALET_PARK_ALERTS` is on, dropped at send time once a valet holds the car (ADR-0028's rules).
- **An offer is not ownership.** Photos, start parking, corrections and start over need an accepted job: a valet
  holding only an offer must accept it first.
- **Unchanged.** Corrections and cancelling from the car panel; a waiting car blocks closing the project.

## Consequences
- The owner submits the two `valet_park_alert` templates and sets `VALET_PARK_ALERTS=true` only once both are Active;
  until then nothing is queued (with `VALET_WHATSAPP_ALERTS` on, each alert would otherwise fail at Meta).
- Real phones: the customer's ticket on a supervisor's registration and the valet alert are BLOCKED until seen on a
  real phone; simulated tests pass.
