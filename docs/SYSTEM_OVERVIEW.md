# Sallimha — system overview

How the built system fits together: who uses what, every screen, the main flows and the backend behind them.
Reflects the code after ADR-0011 to ADR-0015 (staff web app, customer-only WhatsApp, three roles, open list, no collection code; November 2026).
Detailed rules live in docs/01–07 and the ADRs referenced below; where they still describe valets working in
WhatsApp or five roles, ADR-0011 takes precedence.

## 1. Who uses what
| Person | Uses | Never uses |
|---|---|---|
| **Customer** | WhatsApp only: receives a ticket, taps "Request my car", gets status updates and a "car ready" message naming the ticket, rates the service, can write for help | An app, an account, a QR code |
| **Valet** | The staff app on a phone: My work (current task) and Register car | WhatsApp for work; any supervisor or admin screen |
| **Supervisor** | The staff app on a phone or tablet: Operations and Team | Routine dispatch (valets take waiting requests from the open list; a supervisor only hands over a request nobody took); admin screens |
| **Admin** | Everything a supervisor has, plus Dashboard and Settings, and sets everyone's passwords | — |

```mermaid
flowchart TB
  G[Customer phone] <-->|WhatsApp| WA[WhatsApp Cloud API]
  WA -->|signed webhook| API[Web process<br/>Django API]
  V[Staff app on phones and tablets<br/>valets, supervisors, admins] -->|HTTPS| API
  API --> DB[(PostgreSQL<br/>incl. message outbox)]
  API --> B[(Private photo storage)]
  DB <--> W[Worker process<br/>timers, alerts, messages]
  W -->|sends queued customer messages| WA
```
Locally, a **simulator** stands in for the customer's phone (all results labelled SIMULATED). Nothing is sent to
staff on WhatsApp: no staff message is queued and no staff button token is issued (`STAFF_CHANNEL=app`).

## 2. Screens
Navigation is by role; the server re-checks every permission, so an out-of-role page shows "not permitted".

### Valet (phone; bottom tab bar)
| Screen | What it does |
|---|---|
| **My work** `/work` | Up to two cards driven by the server's next step (ADR-0014): the car to bring back or move (bring the car, car ready, delivered after comparing the ticket number and plate with the customer's WhatsApp ticket — no code; a supervisor's offer or move with a countdown; custody acknowledgement) and the car being registered (continue registration). **Cars waiting**: the open list of every waiting request, longest wait first, *late* in words, the valet's own parked cars marked; **I'll bring it** takes one, the first tap wins. Availability (available / break), the operation's name, recent work. Connection indicator; a banner if the connection is lost or customer messages are delayed |
| **Register car** `/register` | Three stages (ADR-0013): 1 customer number (country selector, Saudi Arabia default; server-validated) and the car (Saudi plate as entered or other plate as written; make, model and colour from searchable lists, a missing car typed — ADR-0015) — the number as it will be read sits beside **Send ticket**, and a still-active duplicate plate is flagged first; 2 four camera photos, the ticket message's real status, then **Start parking**; 3 zone (the project's zones: its place's, minus those it hides, plus its own — ADR-0019), spot, a short description, an optional confirmed pin (browser location with accuracy, or placed on the map when configured) and the key hook, then **Parked**. No receipt question |

### Supervisor and admin
| Screen (route) | Who | What it is for |
|---|---|---|
| **Sign in** `/login` | Everyone | Mobile number (or username) and password, for every role (ADR-0018). An admin gives each person their password |
| **Operations** `/operations` → `/events/:id` | Supervisor, admin | Opens the active operation. Search at the top; problems first (alerts, customer help, failed customer messages); one queue of active requests ordered by the longest wait — elapsed time with *late* in words, ticket and plate, stage, valet, place and hook — with waiting / on the way / ready filters; team availability in the header; counts in one line; the opening check only when something needs attention. Tablet: the car opens beside the list; phone: stacked |
| **Ticket detail** `/events/:id/tickets/:tid` | Supervisor, admin | Beside the lists on tablets, full screen on phones. Facts, status, holds, incidents, the customer's stored messages, **Contact customer**, **one primary action** and the rest under **More actions** |
| **Incidents** `/events/:id/incidents` | Supervisor (resolve: admin) | Incident list and detail with notes |
| **Carryover** `/carryover` | Admin | Cars and keys kept past their operation; approve and release |
| **Outages** `/outages` | Supervisor reports; admin declares/ends; admin records past outages | Customer WhatsApp outage status, whole-system outage windows and reconciliation |
| **Requests** `/requests` | Supervisor, admin | The WhatsApp front desk (ADR-0020): **customer service** conversations (reply inside WhatsApp's 24-hour window, close, show number to call), **phone-died car help** (the matching ticket; **Move ticket to this number** after checking the person, or reject) and, for admins, **booking requests** (contacted, declined, or **Create project** in an existing or new place). The nav badge counts new and open items |
| **Team** `/team` | Supervisor, admin | Tonight's shifts (start/end, available/busy/break, tasks done), **device not working** and **register a car for that valet**. Admins also: add people with a password, change anyone's password, team membership, roles, deactivate/reactivate (ADR-0018) |
| **Dashboard** `/dashboard` | Admin | The selected operation and its period; one band of four counts (parked, waiting with the oldest wait, delivered, request-to-ready median with its definition); activity by hour from recorded times (empty state until two hours exist); unresolved problems; team availability and workload; **Add staff**; link to the full report and exports |
| **Settings** `/settings…` | Admin | **Places and projects** (ADR-0019): each place's key board, pickup point, zones (add, rename, turn off), timings and wording; its projects, each with its own team, extra or hidden zones, pickup point, timings and wording (`/events/<id>/settings`). Company timings and wording; retention. **Advanced**: message delivery (dead letters, replay), WhatsApp status, simulator (development builds only) |

### Ticket actions (shown only when valid; primary first)
| Situation | Actions |
|---|---|
| Car being received | Cancel (before parking; customer has car and keys), intake exception (photos/vehicle), intake transfer |
| Contact problems | Correct the customer's number (revokes the old link); resend the ticket after a failed or unknown message (ADR-0013); confirm receipt only after a correction; Contact customer |
| Parked, no request | Assisted request, relocate (offer to a valet), propose unclaimed |
| Retrieval in progress | Withdraw; after acceptance: withdraw with custody resolution, custody transfer |
| Ready at the stand | Assisted handover (customer without their phone or ticket message) |
| Any active ticket | Safety hold / clear hold, open incident |
| Move in progress | Record the new location (after the valet accepted), cancel move |
| Carryover | Approve unclaimed, release key and car (admin) |
| Valet's device not working | Record for that valet: acceptance, car ready, custody received, intake photo, parked |
| After a recorded system outage | Reconcile a handover (admin, second-person verifier) |

## 3. The main flow
```mermaid
sequenceDiagram
  participant V as Valet (app)
  participant S as Sallimha
  participant G as Customer (WhatsApp)
  V->>S: Customer number + plate, number confirmed
  S->>G: Ticket number + "Request my car" button
  V->>S: at least 1 photo, start parking (corrections or start over until here)
  V->>S: Zone, spot, key hook (parked)
  S->>G: Your car is parked
  G->>S: Request my car
  S->>V: On every free valet's open list (the parker's marked)
  V->>S: I'll bring it (first tap wins; custody of key and car)
  V->>S: Car ready (at the pickup point)
  S->>G: Your car is ready at the pickup point, show ticket #NNN
  G-->>V: Shows the WhatsApp ticket
  V->>S: Delivered (ticket and plate compared; physical handover)
  S->>G: Thank you + rating buttons
```
Rules that hold throughout: one open request per ticket; per valet one live car to bring back or move (offers count) plus one registration; an accepted task
is never reassigned without a custody record; a queued message is not a delivered one; nothing is shown as done
before the server confirms; every console action that needs accountability asks for a reason and is audited.

**Offers in the app.** Since ADR-0014 nothing is offered automatically; an offer is a supervisor's hand-over of a request nobody took, or a move. It reserves the valet from the moment it is made. Its 30-second response
window starts when the valet's app acknowledges that the card is on screen (an explicit, idempotent command;
reading My work changes nothing — ADR-0012); the 60-second hard limit from reservation still applies, so an
offer to a closed or locked phone is released and the request goes back on the open list ("offer not yet shown" appears in
Problems after 15 seconds). The app polls every 3 seconds while in front and refreshes on return and reconnection;
an optional alert sound is never the only way an offer is seen.

### Ticket states
```mermaid
stateDiagram-v2
  [*] --> RECEIVED: valet registers
  RECEIVED --> CANCELLED: before parking, customer has car and keys
  RECEIVED --> PARKED: location + key hook
  PARKED --> RETRIEVING: valet takes it from the open list (or accepts a supervisor's hand-over)
  RETRIEVING --> READY: car at the stand
  READY --> DELIVERED: ticket and plate compared + handover (or supervisor-assisted)
  RETRIEVING --> PARKED: withdrawn with custody resolution
  PARKED --> UNCLAIMED: admin approves carryover
  UNCLAIMED --> DELIVERED: key and car released to the owner
```
Retrieval requests: WAITING_FOR_PARKING → QUEUED → OFFERED → ACCEPTED → COMPLETED (or WITHDRAWN).
Tasks (intake, retrieval, relocation): OFFERED/RESERVED → ACCEPTED → COMPLETED, or RELEASED (expired, declined,
superseded, custody resolved). Customer contact (no routine receipt question since ADR-0013; the ticket message shows its provider status): UNCONFIRMED → CONFIRMED_IN_PERSON, CORRECTION_REQUIRED or
ASSISTED_FALLBACK. Message delivery (customer messages only) is tracked separately in the outbox.

## 4. Exceptions and recovery
- **Incidents and safety holds:** an incident is a record, separate from the car's state; only a safety hold can
  block retrieval or handover, and it is never bypassed.
- **Relocation (ADR-0007):** a move is an offer to a named valet, shown in their app; the car's location changes only
  when that valet records the new place (or a supervisor does after the valet accepted).
- **Unclaimed cars:** supervisor proposes, admin approves; the key stays on its hook until an admin releases it.
- **Customer help:** a customer's free-text WhatsApp message is stored on the ticket and raises "a customer is asking
  for help" for that operation's team. **Contact customer** opens the number (audited) for a call or WhatsApp from the
  supervisor's own phone; that conversation is outside Sallimha.
- **Staff device not working:** a supervisor marks the valet (with a reason) and records what the valet reports in
  person or by radio. For a waiting request the supervisor first hands it to that valet (ADR-0014). Cleared when the
  device works again.
- **Customer WhatsApp outage (ADR-0010, ADR-0011):** staff keep working in the app; Operations and the valets' screens
  say customer messages are delayed; supervisors use assisted request and assisted handover. Supervisors report,
  admins declare and end. On recovery only messages that are still true are delivered.
- **Whole-system outage:** staff keep an offline log → an admin records the window → each handover/intake is
  reconciled with its actual time, the responsible valet, a second-person verifier and evidence.

## 5. Backend structure (services/api)
| App | Responsibility | Key modules |
|---|---|---|
| `core` | Cross-cutting | `audit` (append-only, DB trigger), `crypto` (Fernet field encryption, keyed hashes, key rotation), `idempotency`, `locks`, `worker`, `middleware` (503 on DB outage), `context.staff_channel`, health, `deploy_check`, `rotate_keys` |
| `ops` | The operation | Models incl. account setup codes and customer messages. Services: `intake` (incl. `register_with_guest`, `park`), `dispatch` (incl. `offer_seen` for the app's acknowledgement, `accept_offer`, `decline_offer`), `handover` (incl. `mark_ready_by`, `deliver`), `custody`, `retrieval`, `relocation` (incl. `accept_move`), `holds`, `incidents`, `carryover`, `outage`, `shifts` (incl. `set_assisted`), `staffdir` (passwords, assignments, roles), `contact`, `reports` (incl. `dashboard`), `config`, `retention`, `opening`, `media`, `tokens`, `localtime` |
| `messaging` | Customer WhatsApp | Signed `webhook` → `inbound` inbox → `flows.guest` (request, rating, help) → `outbox` (retries, dead letters, relevance check) → `transport` (Cloud API or the simulator). The valet conversation (`flows.valet*`) is retired behind `STAFF_CHANNEL=whatsapp` |
| `console` | Staff app API | `views_valet` + `valet` (the valet's work read model), console views for every screen above, serializers that define the API contract (`contracts/openapi.yaml`), permissions (`IsValet`, `IsConsoleStaff`), sign-in throttling |

Worker loop (one process, PostgreSQL-backed): inbox → expire offers → expire move offers → dispatch → alerts → send
outbox, plus a heartbeat Operations shows.

## 6. Data and security essentials
- PostgreSQL is the source of truth; constraints enforce one open request per ticket, one live car and one live registration per valet,
  one open shift per person, one key per hook, append-only audit.
- Three roles: VALET, SUPERVISOR, ADMIN. MANAGER and SUPER_ADMIN were migrated to ADMIN with an audit record each.
  The framework superuser flag is not used by the product.
- Customer phones are encrypted; lookups use keyed hashes. Valets see masked numbers only;
  supervisors and admins open a full number on request (audited); the number export is admin-only.
- Passwords are set by an admin (ADR-0018): valets 8+ characters, supervisors and admins 12+, common passwords
  refused, never logged or audited. A new password signs out every session of that person.
- Photos live in private storage (local disk in the demo, a private S3-compatible bucket on staging) and are
  streamed only through an authorised view.
- Sessions, CSRF, idempotency keys on every command, sign-in throttling, scope checks on
  every object (valets reach their own shift, jobs and tickets, plus their operation's open list: plate, description,
  place, key hook and wait, never the customer's number).

## 7. Running it
| Where | How |
|---|---|
| Local demo | `make demo-clean` (empty operation) or `make demo` (mid-event); app at http://127.0.0.1:5180; accounts in README |
| Tests | `make test` (backend, both channels); `make e2e` (Playwright: valet app, supervisor, admin; phone/tablet screenshots) |
| Deployable image | `Dockerfile`: web (gunicorn), worker (`run_worker`), release job (`migrate`; `deploy_check` once the worker runs) |
| Staging (proposed, not provisioned) | docs/staging/hosting-options.md, infra/staging/, docs/staging/whatsapp-onboarding.md |
