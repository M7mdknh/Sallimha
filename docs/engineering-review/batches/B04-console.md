# B04: console (staff app API)

- **Revision reviewed:** working tree of `review/engineering-2026-11-19` (starting revision `6914146`).
- **Scope:** the 15 files under `services/api/console/`, every view, serializer and function, read in full.
  Services, models, settings, the generated contract and the web client were opened only to check a claim.
- **Context read first:** CLAUDE.md, docs/SYSTEM_OVERVIEW.md, ADR-0011 to ADR-0015, docs/05 (load scenario).
  Approved product decisions in those ADRs are not reported. Examples: valets see the whole open list, there is no
  collection code, a valet can correct a phone number before Start parking, and Contact customer reveals the number
  with an audit record.
- **Method:** read-only. No tests, servers, migrations or state-changing git commands were run. One local
  `python3 -c` confirmed the behaviour of `str.isdigit`.

## 1. Per-file table

| Path (services/api/) | Reviewed | Findings | Assessment |
|---|---|---|---|
| console/__init__.py | yes | — | Empty package marker. |
| console/apps.py | yes | — | Registers the OpenAPI authentication extension on `ready()`. Correct. |
| console/auth.py | yes | — | Session authentication class. DRF enforces CSRF on authenticated unsafe methods. It is the only authentication class (settings.py:179), so no CSRF-free path exists. |
| console/auth_flow.py | yes | B04-07 | Throttling is solid: atomic upsert reservation, a pair limit and an IP limit, a known-network exemption, and generic errors. The MFA gate only lets admins through with a verified TOTP code. The "mfa_required" step leaks a reserved slot. |
| console/common.py | yes | B04-03 | Scoping (`events_for`, `scoped_event`, `scoped_ticket`), the epoch and MFA session check, and the idempotency wrapper are correct. A refused command rolls back inside `idempotent()`, and no reachable service relies on committing before it refuses. 428 and permission-class 403 responses carry no stable `code`. |
| console/live.py | yes | B04-04, B04-05, B04-06, B04-08, B04-09 | The supervisor read models are read-only apart from the shared `get_or_create`. The 3-second polls run N+1 queries. Search can raise a 500 on Unicode digits. One docstring is stale. |
| console/mfa.py | yes | B04-08 | TOTP checks are sound: the row is locked, a code is accepted once (`step > last_step`), ±1 step drift is allowed, and 5 failures lock the factor. The module and function docstrings predate ADR-0011 and ADR-0012. |
| console/schema.py | yes | — | The cookie security scheme in the contract is correct. |
| console/serializers.py | yes | B04-03, B04-08, B04-09 | The response serializers match every read model key (checked for ValetWork, LiveSnapshot, TicketDetail and Dashboard). One serializer is dead and one help text is stale. ErrorResponse promises a `code` that some refusals lack. |
| console/urls.py | yes | — | Each route points to the intended view. The simulator routes are mounted only behind `SIMULATOR_ENABLED`. |
| console/valet.py | yes | B04-04, B04-05, B04-09 | The My work read model is correctly scoped to the valet's own shift, tasks and event and writes nothing itself, but the timings helper can insert a row (B04-04). The open-list loop runs one query per request. |
| console/views.py | yes | B04-01, B04-02, B04-09 | Every object lookup is scoped, CSRF is enforced on sign-in and sign-out, and media is served only after the scope check, with a validated content type and `nosniff`. The `ticket_command` decorator breaks the OpenAPI contract for 26 endpoints. |
| console/views_admin.py | yes | B04-02, B04-08, B04-09 | Admin checks are present in the view or the service for every admin action (all verified). The dashboard's default operation is the wrong one once any operation is closed. Two docstrings are stale. |
| console/views_outage.py | yes | B04-01, B04-09 | The scope and role checks live in `ops.services.outage` (verified). The relay and reconcile ticket commands are among the endpoints affected by B04-01. |
| console/views_valet.py | yes | B04-09 | Every lookup goes through the valet's own task (`_own_task`, `_own_ticket`, `_own_intake`), and the services re-check ownership. `/shown` is limited to retrieval offers. Uploads are size-checked before reading, and the content type and magic bytes are checked in `media.validate_image`. Clean apart from minor duplication. |

### Verified with no finding

- **CSRF:**
  - Every unsafe console and valet endpoint authenticates with the CSRF-enforcing session class.
  - Sign-in, setup and sign-out call `_enforce_csrf` explicitly, because DRF skips CSRF for anonymous requests.
  - The non-idempotent POSTs (`contact`, `setup-code`) are covered by the same class.
- **MFA:**
  - `session_staff` refuses an ADMIN session without `mfa_ok`.
  - A role change, deactivation, setup or reset bumps `session_epoch`, which invalidates existing sessions.
  - Admin setup codes are refused with `admin_access_procedure` (ADR-0012).
  - A newly promoted admin cannot sign in until the controlled procedure has run (`mfa_enrolment_required`).
- **IDOR:**
  - Every `*_id` in a path is resolved inside the actor's organisation, and inside their events for supervisors.
  - Shift, alert and incident are resolved through `scoped_event(…, obj.event_id)`.
  - Every staff ID in a request body is filtered by `org_id`, and the service re-checks the receiver's shift on the event.
  - Valet routes resolve through the valet's own tasks; `take` also checks that the request belongs to the valet's
    shift event.
- **Roles:**
  - Each service that an admin-only route calls was checked for `require(…, ADMIN)`: `incidents.resolve`,
    `carryover.approve/release`, `events.create/close`, `reports.*`, `retention.apply`, `config.update_*`,
    `opening.replay_dead_letter`, `staffdir.*` (via `_may_manage`), `outage.declare/end/record_system/record_intake/reconcile_handover`.
  - Supervisor actions call `require(…, SUPERVISOR, event)`.
- **Sensitive data:**
  - Valet responses carry only `phone_masked`.
  - The full number appears only in `contact` (audited, not stored for replay) and the admin-only, audited
    `guest-phones.csv` (`no-store`).
  - The setup code is not stored for replay.
  - The WhatsApp integration view shows readiness flags only.
- **Side-effect-free reads (ADR-0012):** `valet.work` writes nothing itself and never starts an offer window.
  The one exception is B04-04.

## 2. Findings

### B04-01: `ticket_command` overwrites one shared schema, so 26 ticket commands are documented with the wrong request and response

- **Severity:** medium
- **Category:** contract accuracy (drf-spectacular)
- **Confidence:** 98
- **Evidence:**
  - `console/views.py:240-249`: `cls.post = command_schema(request_serializer, response_serializer)(TicketCommand.post)`
    decorates the same function object, `TicketCommand.post`, for every subclass.
  - drf-spectacular 0.30.0 decorates a plain function in place: `f.kwargs['schema'] = ExtendedSchema`
    (`.venv/lib/python3.14/site-packages/drf_spectacular/utils.py:558-567`). The last decorated class wins for all
    of them.
  - In `contracts/openapi.yaml`, `/api/tickets/{ticket_id}/cancel` (line 2440) has requestBody
    `ReconcileHandoverRequestRequest` and response `IdResponse`. 78 references point to that schema.
  - The same applies to all 26 `/api/tickets/{ticket_id}/…` commands: cancel, withdraw, withdraw-with-custody,
    custody-transfer, intake-transfer, correct-phone, confirm-receipt, resend-ticket, except-intake, open-incident,
    place-hold, clear-hold, assisted-request, assisted-handover, offer-to, relocate-start, relocate-complete,
    relocate-cancel, propose-unclaimed, approve-unclaimed, release-carryover, relay-accept, relay-ready,
    relay-custody-ack, relay-parked and reconcile-handover.
  - These schemas do not exist in the contract at all: `CancelRequest`, `WithdrawWithCustodyRequest`,
    `CustodyTransferRequest`, `OpenIncidentRequest`, `PlaceHoldRequest`, `RelayRequest`, `ReleaseCarryoverRequest`,
    `TransferResponse`, `RequestStateResponse` and `ContactStateResponse`.
- **Scenario and cost:**
  - Runtime is unaffected, because validation uses `cls.request_serializer`.
  - The contract and the generated `apps/web/src/api/schema.ts` misdescribe every core supervisor action. A client
    generated from the contract would send reconcile-handover bodies to `/cancel` and get 400s.
  - The web app's `TicketPanel.tsx` field lists are hand-written and checked against nothing, so drift (for example,
    a 200-character `reason` limit) goes undetected.
  - The "contract: PASS" release gate only proves that the generated file matches itself.
  - The module docstring says the contract and TypeScript types are generated from these serializers. For these
    endpoints that is not true.
- **Fix:**
  1. Give each class its own function, then regenerate the contract and the TypeScript types:
     ```python
     def post(self, request, ticket_id):
         return TicketCommand.post(self, request, ticket_id)
     cls.post = command_schema(request_serializer, response_serializer)(post)
     ```
     Do not use `functools.wraps`: it copies `__dict__`, including the shared `kwargs` dict, which brings the bug back.
  2. Alternatively, decorate the class with `extend_schema_view(post=…)`.
  3. Add a contract test asserting that `/cancel` references `CancelRequest` and `TicketStateResponse`.

### B04-02: the admin dashboard opens on the most recent closed operation, not the open one

- **Severity:** medium
- **Category:** bug
- **Confidence:** 92
- **Evidence:**
  - `console/views_admin.py:215` orders by `order_by("status", "-starts_at").first()`. Event status values are
    `"OPEN"` and `"CLOSED"` (`ops/models/org.py:44-46`). "CLOSED" sorts before "OPEN", so any closed operation wins.
  - The parameter is documented as "the open one by default" (`views_admin.py:200-201`).
  - The admin's home route is `/dashboard` (`apps/web/src/App.tsx:16`). The event hint comes from `sessionStorage`
    (`session.ts:5-9`), which is empty in a new tab or after sign-in, so the server's default applies.
  - The same ordering lists closed operations first in `GET /api/events` (`console/views.py:111`). The front end
    filters by status there, so it is cosmetic in that case.
  - `tests/app/test_dashboards.py` has no case with a closed operation.
- **Scenario:** after the first operation is closed, an admin signs in during tonight's open operation and sees
  yesterday's counts, waits and team as if they were live. The only correction is the operation selector.
- **Fix:** order OPEN first explicitly, for example `Case(When(status="OPEN", then=0), default=1)`, then
  `-starts_at`, in both places. Add a regression test with a later-started closed event and an open event.

### B04-03: refusals raised by DRF (403 from permissions, authentication or CSRF, and 428) carry no stable `code`

- **Severity:** medium
- **Category:** error contract
- **Confidence:** 85
- **Evidence:**
  - `PreconditionRequired` (`console/common.py:18-21`) sets `default_code = "idempotency_key_required"`.
  - No `EXCEPTION_HANDLER` is configured (`sallimha/settings.py:178-183`). DRF's default handler emits only
    `{"detail": "..."}`, so the code never reaches the wire.
  - With `UNAUTHENTICATED_USER: None` and session authentication only, two cases end in a 403 whose body is only a
    `detail` text:
    - an expired session raises `NotAuthenticated`;
    - an invalidated session (epoch bump after a role change, deactivation or reset; or an admin without `mfa_ok`)
      raises `PermissionDenied`.
  - A CSRF failure on sign-in, setup or sign-out (`views.py:55-59`) does the same.
  - The contract declares `403` and `428` as `ErrorResponse` with a required `code` (`views.py:40-41`,
    `serializers.py:24-26`).
  - The client maps a missing code to `"generic"` (`apps/web/src/api/client.ts:66`).
- **Scenario:** a valet's session is invalidated mid-shift, or reaches the 12-hour cookie age
  (`SESSION_COOKIE_AGE`). The 3-second poll then gets 403 `generic`. The app cannot tell "signed out" from "not
  permitted" or "CSRF expired", so it cannot send the valet to sign in. `useWork` does not mark the connection as
  lost on a 403 (`valet/useWork.ts:30`).
- **Fix:** add a console exception handler that wraps DRF's handler and sets `code` from the exception:
  - `NotAuthenticated` → `not_signed_in`;
  - `PermissionDenied` raised by a permission class → `session_invalid` or `not_permitted`;
  - CSRF failure → `csrf_failed`;
  - `exc.get_codes()` for the rest.

  Keep `detail` for humans. Add tests for each shape.

### B04-04: "pure read" endpoints can INSERT, because the timings lookup uses `get_or_create`

- **Severity:** low
- **Category:** side-effect-free reads (ADR-0012)
- **Confidence:** 90
- **Evidence:**
  - `GET /api/valet/work` calls `valet._requests` → `dispatch.timings(shift.event)` (`console/valet.py:131`).
  - That calls `config.current_timings` → `config.get_config`, which is `OperatingConfig.objects.get_or_create(org=org)`
    (`ops/services/config.py:21-23`).
  - The same path runs from `live.snapshot` (`console/live.py:58`), from `GET /api/config` and from the dashboard.
  - For an organisation without a config row, the first poll writes one.
  - The docstrings make the opposite claim: `views_valet.work` ("A read only: it never changes anything"),
    `live.py:1` ("Read-only") and ADR-0012 ("`GET /api/valet/work` is a pure read").
- **Cost:** the write is benign and runs once per organisation. However:
  - the claim is not strictly true;
  - a GET fails rather than degrading when the database is read-only (failover, maintenance);
  - `test_reading_my_work_never_writes_anything` (`tests/app/test_offer_shown.py:48`) only passes because making the
    offer during set-up already created the row, before the queries are captured.
- **Fix:** read with `.filter(org=org).first()` and fall back to the defaults. Create the row when the organisation is
  created or on the first settings write (`_lock_config` already goes through `get_config`).

### B04-05: N+1 queries in the 3-second polls (My work, live snapshot) and the dashboard

- **Severity:** low
- **Category:** performance
- **Confidence:** 85 that the pattern exists. Its impact at the declared load is estimated, not measured.
- **Evidence:**
  - `console/valet.py:133-136`: one `KeyOccupancy` query per waiting request on every valet poll.
  - `console/live.py:65-77` together with `_hook` at `:37-39`: one query per open request.
  - `console/live.py:80-98`: four queries per on-shift member:
    - the live-task list;
    - `shifts.is_available` → `open_shift_for`;
    - `live_job`;
    - the `done` count.
  - `ops/services/reports.py:154-166` (dashboard, polled every 10 s): three queries per member.
  - Poll intervals:
    - the valet app polls every 3 s (`valet/useWork.ts:5`);
    - Live polls every 3 s (`pages/Live.tsx:177`);
    - Team re-polls `live` every 5 s (`pages/Team.tsx:154`).
- **Cost:**
  - At the small-team pilot (one operation, a handful of valets) this is harmless.
  - At the declared load scenario (docs/05:72: 10 events, 100 active staff, 100 requests a minute) the estimate is
    about 33 valet polls a second × (≈25 + open requests) queries, plus about 60 queries per supervisor snapshot.
    That is roughly 1–2 thousand simple queries a second from polling alone, before any command runs.
  - Not demonstrated; worth fixing before the load test.
- **Fix:**
  - Prefetch the held key with `Prefetch("ticket__key_occupancies", queryset=…released_at__isnull=True, to_attr=…)`.
    `CarryoverRegister` already does this (`views_admin.py:416-420`).
  - Compute the team's live tasks and completed counts with one grouped query per event, keyed by `assignee_id`, and
    derive `free_for_job` from rows already loaded.

### B04-06: ticket search returns 500 for Unicode digits that `isdigit()` accepts but `int()` rejects

- **Severity:** low
- **Category:** bug and input validation
- **Confidence:** 95
- **Evidence:** in `console/live.py:268-272`, `number.isdigit() and len(number) <= 6` is followed by
  `int(number)`. `"²".isdigit()` is True, but `int("²")` raises `ValueError` (checked locally).
  `normalize_digits` maps only Arabic-Indic and Persian digits.
- **Scenario:** a supervisor types `²` (or other superscript or compatibility digits) in the Operations search and
  gets a 500 instead of an empty result.
- **Fix:** use `number.isdecimal()` or `re.fullmatch(r"[0-9]{1,6}", number)` after normalisation.

### B04-07: the admin's "mfa_required" step keeps its reserved throttle slots; one shared venue IP is counted for every account

- **Severity:** low
- **Category:** authentication throttling
- **Confidence:** 75
- **Evidence:**
  - `console/auth_flow.py:146-148` returns `mfa_required` after the password was verified, without releasing the
    pair, IP or user reservations taken at `:125`.
  - On final success only one IP slot and one user slot are decremented (`:152-154`), so each admin sign-in leaves a
    net extra failure on the IP counter for the window.
  - `setup_step` shares the same IP key (`:172-174`).
  - The IP limit (`IP_MAX_FAILURES = 30` per 15 minutes) applies even to a known network.
- **Scenario:** at shift start, staff on the venue Wi-Fi or one carrier's CGNAT share one IPv4 address. Typos,
  wrong setup codes and admin two-step sign-ins together can reach 30. Everyone at the venue, including the admin, is
  then refused with `too_many_attempts` for up to 15 minutes.
- **Fix:**
  - Release the reservations on `required`: a correct password is not a guess. `setup_step` already does the same
    for `weak_password`.
  - Optionally, exempt known networks from the IP limit, as is already done for the pair limit.

### B04-08: comments and contract help text that no longer match ADR-0011, ADR-0012 or ADR-0014

- **Severity:** low
- **Category:** comment accuracy
- **Confidence:** 95
- **Evidence:**
  - `console/mfa.py:1-5`:
    - it says "for manager and above"; the MANAGER role no longer exists;
    - it says the factor is locked "until an admin re-issues enrolment", but ADR-0012 removed the in-app enrolment.
      Only `grant_admin_access` clears a lock.
  - `console/mfa.py:30`: "admin-issued enrolment" (the only caller is `staffdir.grant_admin_access`).
  - `console/live.py:125-126`: "Manager-only actions are offered only to managers and above". The gate is
    `has_role(actor, Role.ADMIN)`.
  - `console/views_admin.py:494`: "Super admin only" (the check is ADMIN).
  - `console/views_admin.py:185`: "the system still chooses who retrieves a car". Under ADR-0014, valets take
    requests and supervisors hand them over.
  - `console/serializers.py:268`: the `offered_to` help text "Valet the system offered the open task to". It is
    published in the contract, but since ADR-0014 an offer is always a supervisor's hand-over or a move.
- **Fix:** reword each to the current rule.

### B04-09: dead serializer and duplicated read-model helpers

- **Severity:** low
- **Category:** dead code and duplication
- **Confidence:** 90
- **Evidence:**
  - **Dead code:** `console/serializers.py:1049-1050` `ReceiptRequest` is referenced nowhere. The receipt step was
    retired by ADR-0013, and `ConfirmReceiptRequest` at `:373` is the one in use.
  - **Duplicated helpers:**
    - the ticket label `f"#{n:03d}"`: `live.py:25`, `valet.py:26`, `views_admin.py:31`, `views_valet.py:157`;
    - the vehicle text: `live.py:29-30`, `valet.py:103`, `valet.py:140`, `views_valet.py:171`;
    - the location text: `live.py:33-34`, `valet.py:104`, `valet.py:141`, `views_admin.py:424-425`;
    - the held-hook query: `live.py:37-39`, `valet.py:92`, `valet.py:136`.
  - **Identical base classes:** `ConsoleCommand` (`views.py:124`), `Command` (`views_admin.py:48`) and `Command`
    (`views_outage.py:48`).
- **Cost:** the B04-05 fix has to be made in three places, and the wording drifts between screens.
- **Fix:**
  - Delete `ReceiptRequest`.
  - Have `valet.py` and `views_admin.py` import `live._t`, `_vehicle`, `_location` and a prefetch-aware `_hook`.
  - Reuse `ConsoleCommand`.

## 3. Summary

- **Files reviewed:** 15 of 15.
- **Findings by severity:** critical 0, high 0, medium 3 (B04-01, B04-02, B04-03), low 6 (B04-04 to B04-09).
- **No IDOR, CSRF, MFA, role or sensitive-data defects found.** Every claim in "Verified with no finding" was traced
  into the service.
