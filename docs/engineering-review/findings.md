# Findings across the engineering review (prioritised)

Every finding in `batches/*.md`, most severe first, with what happened to it. **fixed** = committed with a test
that failed first (unless the evidence says otherwise); **partly fixed**, **documented**, **ruling** and
**decision needed** say what remains; **open** = not changed in this review (see the batch report for the
evidence and the suggested fix). Commit ids are on `review/engineering-2026-11-19`.


## Totals

| severity | total | fixed | partly / documented / ruling / decision | open |
|---|---|---|---|---|
| high | 16 | 16 | 0 | 0 |
| medium | 75 | 67 | 6 | 2 |
| low | 127 | 41 | 5 | 81 |
| info | 1 | 0 | 1 | 0 |

## All findings

| id | severity | finding | status | evidence |
|---|---|---|---|---|
| B02-16 | high | Safety hold: releasing a carryover car to its owner ignores an active hold | fixed | 89539a1 |
| B03-01 | high | The append-only audit trigger does not cover TRUNCATE | fixed | b1c2add |
| B05-01 | high | two or more workers can mark messages that are still being sent as DELIVERY_UNKNOWN; the customer gets them but the record says otherwise | fixed | f364c7b |
| B05-02 | high | dead inbox rows are invisible and cannot be replayed, so a customer's car request can be silently lost | fixed | 39462c8 |
| B05-03 | high | template parameters go out in jsonb key order, not wording order, so real template sends put the wrong values in place | fixed | 2be7723, 1fcafce |
| B06-01 | high | DEBUG not refused outside local/test | fixed | 6d1c84f |
| B06-05 | high | No way to create the organisation, venue, key board, zones and first admin outside seed_demo | fixed | 006b9d4 |
| B08-01 | high | after the session ends, the valet app keeps showing "Connected" and a frozen snapshot | fixed | b6965c7 |
| B09-01 | high | A safety hold blocking the supervisor's assisted handover is tested nowhere | fixed | 5b85292 |
| B09-02 | high | Custody resolution (AT-57) is not tested in the app; `/withdraw-with-custody` is never called | fixed | 5b85292 |
| B09-03 | high | "No automatic reassignment after acceptance" (AT-13) has no app-mode test | fixed | 5b85292 |
| B10-01 | high | A safety hold blocking handover is never exercised in the browser | fixed | 1b83ce8 |
| B10-02 | high | No keyboard or focus test anywhere in the suite | fixed | 1b83ce8 |
| B11-01 | high | The documented release order runs `deploy_check` before any worker exists, so the first deployment and a restore fail the gate | fixed | d8d9ad2 |
| B11-02 | high | The device-not-working runbook tells supervisors the system chooses the valet; in the app nothing is offered until the supervisor hands the request ov | fixed | d8d9ad2 |
| B11-03 | high | `uv run python manage.py …` is the documented way to run admin access and migrations on the server; in the production image it would try to install th | fixed | d8d9ad2 |
| B01-01 | medium | An unacknowledged custody transfer is a silent dead end | fixed | 3259b87 |
| B01-02 | medium | `place_hold` takes no lock and does not check the ticket's state, so a hold can "succeed" on a car being handed over | fixed | 880de2f |
| B02-01 | medium | State model / retention: a released carryover ticket stays UNCLAIMED, so retention never reaches it | decision needed | what a released carryover ticket becomes, and its retention (decisions-needed.md) |
| B02-02 | medium | Sensitive data / retention: guest-contact retention misses the webhook inbox and unbound replies | fixed | 8a0135f, 217c5c3 |
| B02-03 | medium | Custody: carryover can be proposed, approved and released while a valet holds the car on an accepted move | fixed | d0a4fd0 |
| B02-04 | medium | Correctness: a declared WhatsApp outage alerts only the first open event | fixed | 462659c |
| B03-02 | medium | The runtime role separation promised by ADR-0003 #13 exists nowhere in the repository | fixed | 4732293, 4715347 (roles.sql; verified locally, not on a host) |
| B03-03 | medium | 0012 is not safely reversible once valets hold a registration and a job together | documented | rollback.md and PRODUCTION_SETUP §9.4: ops 0012 is restore-only once live |
| B03-04 | medium | 0011's backfill imports live application code inside RunPython | ruling | applied migration history is not edited; future backfills vendor their helpers |
| B03-07 | medium | Same-event composite foreign keys cover only `task` and `retrievalrequest` | fixed | 6a81d56 |
| B04-01 | medium | `ticket_command` overwrites one shared schema, so 26 ticket commands are documented with the wrong request and response | fixed | 58b5e53, fd597a1 |
| B04-02 | medium | the admin dashboard opens on the most recent closed operation, not the open one | fixed | a9ba4c6 |
| B04-03 | medium | refusals raised by DRF (403 from permissions, authentication or CSRF, and 428) carry no stable `code` | fixed | 26aeef0 |
| B05-04 | medium | `run_once` does not isolate its steps, so one failing step stops all customer messages and the heartbeat | fixed | bf58b6d |
| B05-05 | medium | claimed rows that were never sent become DELIVERY_UNKNOWN after any exception or a kill during the batch | fixed | f364c7b |
| B05-06 | medium | the 15-second heartbeat threshold is shorter than a normal slow pass; the heartbeat also writes every pass | fixed | f364c7b |
| B05-07 | medium | the webhook inbox keeps customers' phone numbers and message text in clear, indefinitely | fixed | 8a0135f |
| B05-08 | medium | transport errors are classed by HTTP status only; every 4xx is permanent and the error body is never read | fixed | 2787e2c (codes to confirm on staging) |
| B05-09 | medium | worker audit rows share one correlation id for the life of the process | fixed | 0905ef6 |
| B05-10 | medium | `rotate_keys --apply` can fail on the unique conversation key and leave the rotation stuck | fixed | 5a240f3 |
| B05-11 | medium | a retry with the same Idempotency-Key while the first request is still running can return an error for an action that succeeded | fixed | 4863605 |
| B05-18 | medium | the worker's error path swallows SIGTERM, so a failing worker ignores shutdown until it is killed | fixed | bf58b6d |
| B06-02 | medium | Hosts and origins defaulted to localhost when deployed | fixed | 6d1c84f |
| B06-03 | medium | Missing DATABASE_URL became postgres://missing | fixed | 6d1c84f |
| B06-04 | medium | Fernet key and HASH_KEY not validated at start-up | fixed | 6d1c84f |
| B06-06 | medium | Simulator page shipped in the production bundle | fixed | fd1b897 |
| B06-10 | medium | Production started without the WhatsApp sender | fixed | 6d1c84f |
| B06-13 | medium | Gunicorn access log carried query strings (verify token) | fixed | 40e00e8, 0293b84 |
| B06-14 | medium | An empty setting was not the default (CONSOLE_DIST=, TRUSTED_PROXY_COUNT=, numbers) | fixed | 6d1c84f |
| B07-01 | medium | polls slower than 10 s report "connection lost" and disable actions on every tick | fixed | b6965c7 |
| B07-02 | medium | `usePoll` has no request ordering, so an old or other-operation response overwrites newer state | fixed | b6965c7 |
| B07-03 | medium | a server error or outage while loading the session shows the sign-in page and drops the URL | fixed | b6965c7 |
| B07-04 | medium | a session that ends mid-shift is shown as a lost connection, indefinitely | fixed | b6965c7 |
| B07-05 | medium | the CSRF bootstrap caches its first attempt forever, including a failure | fixed | b6965c7 |
| B07-06 | medium | the remembered operation silently scopes navigation, Team and Outages even after it is closed | partly fixed | 42f93db (outage reports); other pages still open on the remembered operation |
| B07-07 | medium | a blank numeric field is sent as 0, so an empty map-centre form puts the venue at (0, 0) | fixed | b6965c7 |
| B08-02 | medium | a lost reply is reported as "the action was not applied" | partly fixed | b6965c7 (wording); a changed body after a lost reply still gets a new key |
| B08-03 | medium | after a lost reply on Send ticket, the next registration is pre-filled with the previous customer's number and car | fixed | a7a0bcd |
| B08-04 | medium | the alert sound can show "on" while it cannot play | fixed | 3291b09 (no automated test: autoplay) |
| B08-05 | medium | photo failures — files the server refuses, a refusal with no text, a possible blank image, and unrevoked previews | fixed | 40042dc |
| B08-06 | medium | TicketPanel sends commands to the ticket in the URL while it may be showing another ticket | fixed | 5da6d45 |
| B09-04 | medium | Nothing stops a test run from reaching real WhatsApp or a real bucket | fixed | a528690 |
| B09-05 | medium | Outbox semantics for customer messages are proven on staff rows only (AT-25/26/27/28/51) | fixed | 7dc4ac7 (tests) |
| B09-06 | medium | No app-mode race test for accept versus lapse, hand versus take, or delivery versus a new hold | fixed | 6165f8c (races; stable 5/5) |
| B09-07 | medium | AT-38's assertion cannot fail; the guest copy rules have no test | fixed | 9ef4c6d (the test found AT-38 was not implemented; identifiers now isolated) |
| B09-08 | medium | Tests written for the automatic dispatcher cannot fail in app mode | fixed | a7295da (marked for the retired flow; app-mode versions added) |
| B09-09 | medium | Repeat taps, an early delivery and resource release are untested in the app's handover | fixed | 6165f8c |
| B09-10 | medium | A number correction while a request is waiting is never followed by a take | fixed | 6165f8c |
| B09-11 | medium | AT-54 in the app: withdrawing a handed (OFFERED) request is untested | fixed | 6165f8c |
| B09-12 | medium | AT-22 in the app: "an incident alone does not block handover" is untested | fixed | 6165f8c |
| B09-13 | medium | Scope and permission on mutations rest on one cross-event test; 6 routes are never called and 11 only in retired-marked tests | fixed | 4474a3e |
| B09-14 | medium | The shared fixtures build tickets through the retired intake, including a receipt confirmation the app removed | open | deferred: switching the shared helpers to the app's intake changes the starting ticket of 23 test modules at once and needs its own reviewed change; meanwhile the app's own intake is covered by tests/app and the app-mode tests added for B09-01..03, 06, 09..12 |
| B09-15 | medium | AT-49 (no phones, codes or tokens in logs) is unit-tested on the filter only | fixed | 6165f8c |
| B10-03 | medium | Browser coverage removed on 17 Nov was never replaced | partly fixed | 765cb1a: exceptions.spec.ts (unclaimed car proposed, approved and released, refused to a supervisor; incident resolved only by an admin; report refused to a supervisor; ticket export with no customer number or photo link; those pages at 360 px in both languages; fails when approval is offered to a supervisor). Still not driven in the browser: creating and closing an operation, and the operation settings page in the layout matrix (it is covered at 200 % zoom in Arabic only) |
| B10-04 | medium | The stale-console test's "actions disabled" check runs over zero buttons on the desktop run | fixed | e9fd51f |
| B10-05 | medium | The outage test's "nothing stale is sent" checks run too early and target the wrong message | fixed | e9fd51f |
| B10-06 | medium | The handover check never asserts the plate | fixed | 88408c3 |
| B10-07 | medium | The losing tap and the "already bringing a car" state are never exercised in the UI | fixed | ba4f80b (the test found a real defect: the losing valet saw nothing; fixed) |
| B10-08 | medium | Touch is switched on but never used, and no interactive flow runs at tablet size | fixed | 88408c3 |
| B10-09 | medium | Custody transfer, withdrawal with custody and registration hand-over have no browser test | fixed | 3d101ef (custody.spec.ts; written after the final independent review) |
| B10-10 | medium | The suite runs once per seed, while CI retries and local reuse run against leftovers | open | deferred, mitigated: 3add4f7 leaves every valet free and each test uses its own plates, numbers and hooks; a CI retry still runs against the first attempt's leftovers. The real fix (a fresh seed or unique data per test) is a suite-wide change |
| B10-11 | medium | AT-49 ("full flow with log capture") is not done, although the suite runs the full flow | fixed | 6165f8c |
| B10-12 | medium | The journey stops at the rating buttons, and app-mode rating outcomes have little or no test | fixed | 212f03e (rating outcomes tested; how the valet is told of an excellent rating is decision V4) |
| B11-04 | medium | Runbooks send admins to Operations to replay failed messages; the list and its Send again button are in Settings → Advanced → Message delivery | fixed | d8d9ad2 |
| B11-05 | medium | SYSTEM_OVERVIEW still describes system dispatch, code handover and valet scope from before ADR-0014 | fixed | 1f1521f |
| B11-06 | medium | docs/01's opening banner says automatic dispatch and verified handover are unchanged | fixed | 1f1521f |
| B11-07 | medium | docs/02 contradicts ADR-0014/0015 (and itself) on capacity, plate kinds, floor and who may cancel | fixed | 1f1521f |
| B11-08 | medium | The traceability matrix was not amended for ADR-0013 to ADR-0015, and one cited test no longer exists | fixed | 1f1521f |
| B11-09 | medium | docs/07's "Proposed defaults" table still lists affinity dispatch, the six-digit code and shared capacity as the defaults | fixed | 1f1521f |
| B11-10 | medium | PRODUCT.md (the Impeccable product context) describes the pre-ADR-0011 product | fixed | 1f1521f |
| B11-11 | medium | The staging journey A9 (referenced by PRODUCTION_SETUP §6.6) still runs offer → accept → code | fixed | 1f1521f |
| B12-01 | medium | Access-log path is percent-decoded, so a request can forge log lines | fixed | 0293b84 |
| B12-02 | medium | Published development key values pass the deployed start-up; the development Fernet key and app secret also pass `deploy_check` | fixed | c02911b |
| B12-03 | medium | `bootstrap_site --admin-username` is stored unvalidated; a phone-shaped name makes the first admin unreachable, with no re-run | fixed | 6547f5a |
| B13-01 | medium | roles.sql does not set up the database privileges when run by a managed provider's admin user | fixed | 6c099e7 (verified as a non-superuser admin locally) |
| B01-03 | low | The shift is read unlocked when work is reserved, so `end_shift` can close a shift that has just been given work | open | see the batch report |
| B01-04 | low | `_offer_still_valid` raises `ValueError` for a task that has no deadline | fixed | a578f32 |
| B01-05 | low | `clear_hold` leaves the critical `hold_active` alert open | fixed | 57721ed |
| B01-06 | low | Transfer preconditions are enforced only by the UI | open | see the batch report |
| B01-07 | low | Several audit rows misattribute the actor or channel, or leave out the reason | open | see the batch report |
| B01-08 | low | Dead code in the app path | open | see the batch report |
| B01-09 | low | `tokens.revoke()` with no scope revokes every live token | open | see the batch report |
| B01-10 | low | Custody-critical key-hook move logic is duplicated, along with smaller helpers | open | see the batch report |
| B01-11 | low | Small dispatch inefficiencies and lists that can drift | open | see the batch report |
| B01-12 | low | Comments contradict the code: dispatch model, channel, roles and lock order | open | see the batch report |
| B01-13 | low | Retired flow only: `dispatch_event` drops a candidate on any IntegrityError | open | see the batch report |
| B02-05 | low | Data consistency: reconciled handover leaves the released offer's attempt PENDING | open | see the batch report |
| B02-06 | low | Consistency: reconciled intake bypasses the plate entry path and fixes the customer language to Arabic | open | see the batch report |
| B02-07 | low | Reporting: team counts disagree between screens, and a deactivated person shows as available | open | see the batch report |
| B02-08 | low | Validation: the wait warning may be set later than the critical wait | open | see the batch report |
| B02-09 | low | Concurrency: the "windows never overlap" rule for system outages is not race-safe | open | see the batch report |
| B02-10 | low | Upload validation: the WebP check accepts any RIFF file | open | see the batch report |
| B02-11 | low | Retention: object deletion is not ordered against the transaction | open | see the batch report |
| B02-12 | low | Audit accuracy: a complaint opened from a guest rating is audited as a console action | open | see the batch report |
| B02-13 | low | Duplication: the "active ticket" state set is defined four times | open | see the batch report |
| B02-14 | low | Dead code and small inconsistencies (mostly outage.py) | open | see the batch report |
| B02-15 | low | Comments that no longer match the code (old roles, old channel, removed code) | open | see the batch report |
| B03-05 | low | Data backfills in 0011 and 0013 hold the ACCESS EXCLUSIVE lock on `ops_ticket` for their duration | ruling | pilot scale; future backfills in separate, batched migrations |
| B03-06 | low | 0013 reads a file at migrate time, and its reverse deletes every make | open | see the batch report |
| B03-08 | low | Enum values are not CHECK-constrained; invariant indexes key on literal status lists | open | see the batch report |
| B03-09 | low | ADR-0003 text is stale against the migrations | partly fixed | c7ae49a (ADR-0003 status line); the table rows still use the original wording |
| B04-04 | low | "pure read" endpoints can INSERT, because the timings lookup uses `get_or_create` | open | see the batch report |
| B04-05 | low | N+1 queries in the 3-second polls (My work, live snapshot) and the dashboard | open | see the batch report |
| B04-06 | low | ticket search returns 500 for Unicode digits that `isdigit()` accepts but `int()` rejects | fixed | fd06f80 |
| B04-07 | low | the admin's "mfa_required" step keeps its reserved throttle slots; one shared venue IP is counted for every account | open | see the batch report |
| B04-08 | low | comments and contract help text that no longer match ADR-0011, ADR-0012 or ADR-0014 | open | see the batch report |
| B04-09 | low | dead serializer and duplicated read-model helpers | open | see the batch report |
| B05-12 | low | non-ASCII input makes the webhook return 500 instead of 403 | open | see the batch report |
| B05-13 | low | the gunicorn access log bypasses masking | fixed | 40e00e8, 0293b84 |
| B05-14 | low | the webhook does not check which phone number an event belongs to | open | see the batch report |
| B05-15 | low | a reaction, system or unsupported message gets a help reply | open | see the batch report |
| B05-16 | low | comments and code no longer match | open | see the batch report |
| B05-17 | low | `rotate_keys --verify` can report "pending 0" while live tokens still need HASH_KEY_PREVIOUS | open | see the batch report |
| B05-19 | low | a guest with several active tickets has help routed to an arbitrary ticket | open | see the batch report |
| B05-20 | low | replies to unknown senders always go as templates | open | see the batch report |
| B05-21 | low | an admin's wording overrides do not change template messages | open | see the batch report |
| B05-22 | low | `deploy_check` cannot attest the new release's worker | open | see the batch report |
| B05-23 | low | the append-only audit trigger does not cover TRUNCATE | fixed | b1c2add |
| B05-24 | low | small duplication and an unused parameter | open | see the batch report |
| B06-07 | low | .env.example incomplete | fixed | 97b0cbc |
| B06-08 | low | Nothing read .env | fixed | 6d1c84f |
| B06-09 | low | init.sql pointed to a roles.sql that did not exist | fixed | 4732293 |
| B06-11 | low | OCI plan said PostgreSQL 16+ (tested on 18) | fixed | 3d21a63 |
| B07-08 | low | `useActiveEvent` turns a load failure into "no open operation" and never retries | open | see the batch report |
| B07-09 | low | numeric inputs do not normalise Arabic-Indic digits | open | see the batch report |
| B07-10 | low | admins are told to "ask an admin", and /operations can show two empty states | open | see the batch report |
| B07-11 | low | polled problems and queue changes are not announced | open | see the batch report |
| B07-12 | low | some console times use the browser's zone, and Outages ignores the zone the server gives | open | see the batch report |
| B07-13 | low | sign-in forms on phones | open | see the batch report |
| B07-14 | low | Settings forgets which template was being edited, and keeps a stale "Saved" | open | see the batch report |
| B07-15 | low | duplication, stale comments and indirections | open | see the batch report |
| B07-16 | low | the bundle check depends on a percent-encoded path and crashes when `dist/` is missing | open | see the batch report |
| B08-07 | low | the only error boundary turns any rendering bug into "check the connection", logs nothing and never resets | open | see the batch report |
| B08-08 | low | car entry drops typed text and loses the colours when the list fails | open | see the batch report |
| B08-09 | low | a stale duplicate warning confirms a plate it never checked | open | see the batch report |
| B08-10 | low | an earlier GPS pin is still submitted after a later failed or coarse fix that says "it will not be saved" | open | see the batch report |
| B08-11 | low | a failed maps-config fetch is cached as "not configured" for the page's life | open | see the batch report |
| B08-12 | low | after a confirmed command, the screen can keep the old step for up to one poll | open | see the batch report |
| B08-13 | low | stale, wrong or dead copy and leftovers | open | see the batch report |
| B08-14 | low | styles — weak focus ring on the plum bars, operational text below 14 px, a three-column control with two options, dead rules | open | see the batch report |
| B08-15 | low | names that assistive technology does not get | open | see the batch report |
| B08-16 | low | smaller swallowed or unrecoverable errors | open | see the batch report |
| B09-16 | low | The race harness is single-shot, can hang, and cannot tell the lock from the constraint | open | see the batch report |
| B09-17 | low | Tests that depend on the wall clock or a sleep | open | see the batch report |
| B09-18 | low | The AT-31 test mocks the whole service, so a partly written failure is never exercised | open | see the batch report |
| B09-19 | low | A deactivated valet's open session is not tested | open | see the batch report |
| B09-20 | low | Assertions and tests that cannot fail | open | see the batch report |
| B09-21 | low | Retired-marked tests also carry coverage that does not depend on the channel | open | see the batch report |
| B09-22 | low | The TRUNCATE test models a deployed connection as `'off'`, not unset | open | see the batch report |
| B09-23 | low | Brittle constants, duplicates and test modules used as libraries | open | see the batch report |
| B09-24 | low | The webhook handshake and malformed signed payloads are untested | open | see the batch report |
| B09-25 | low | AT-23 in the app: only POOR, through a direct service call on a ticket marked delivered by hand | open | see the batch report |
| B09-26 | low | The upload size cap is untested on the app's routes | open | see the batch report |
| B09-27 | low | The `demo_totp` refusal and access to the simulator endpoints are untested | open | see the batch report |
| B09-28 | low | `test_two_jobs.py` "accept" calls hit a task that is already accepted | open | see the batch report |
| B09-29 | low | `test_locks.py` opens the database without the `db` fixture | open | see the batch report |
| B10-13 | low | The layout test's registering valet is always an empty form | open | see the batch report |
| B10-14 | low | Some assertions are narrower than the test titles and comments claim | open | see the batch report |
| B10-15 | low | `noHorizontalOverflow` asserts the list of culprits, not the measurement | open | see the batch report |
| B10-16 | low | The valet connection test does not check what happens after reconnecting | open | see the batch report |
| B10-17 | low | The double-tap tests prove the button disables, not that the server is idempotent | open | see the batch report |
| B10-18 | low | The zoom tests cover admin pages only, in Arabic only | open | see the batch report |
| B10-19 | low | Five clicks are not awaited, and the suite is never type-checked | open | see the batch report |
| B10-20 | low | Some selectors depend on CSS classes or substrings | open | see the batch report |
| B10-21 | low | Nothing checks a reused server before tests run; guest numbers are real-format | open | see the batch report |
| B10-22 | low | Every run overwrites tracked evidence screenshots | open | see the batch report |
| B10-23 | low | Helper hygiene | open | see the batch report |
| B11-12 | low | The customer-outage procedure still speaks of codes and accepting offers | fixed | c7ae49a |
| B11-13 | low | PRODUCTION_SETUP links a readiness report that does not exist yet | fixed | production-readiness.md written |
| B11-14 | low | ADRs that later ADRs superseded carry no pointer, and ADR-0002 describes worker mechanics that do not exist | fixed | c7ae49a |
| B11-15 | low | README status and demo lines are stale; the production guide is not linked | fixed | c7ae49a |
| B11-16 | low | docs/04's channel banner still lists the code | fixed | c7ae49a |
| B11-17 | low | docs/05 (proposal) has no banner and names retired commands and roles | fixed | c7ae49a |
| B11-18 | low | docs/06 leaves three scenarios unannotated after ADR-0014/0015 | fixed | c7ae49a |
| B11-19 | low | DESIGN.md's console hierarchy still names Manager and Super admin | fixed | c7ae49a |
| B11-20 | low | staging-inputs has a single database URL, valet WhatsApp phones and two citation errors | fixed | c7ae49a |
| B11-21 | low | secret-rotation treats the database as one password and asks for a simulated send on staging | fixed | c7ae49a |
| B11-22 | low | Small stale facts in decisions-needed and the runbook index | fixed | c7ae49a |
| B11-23 | low | rollback.md omits the one release that cannot be rolled back and relies on a PR statement nothing enforces | fixed | c7ae49a |
| B11-24 | low | PROGRESS.md does not record the engineering review and its newest entry's status is now false | fixed | c7ae49a |
| B11-25 | low | Template variable numbers versus the order of the variables in the copy | fixed | 1fcafce |
| B11-26 | low | Since `8a0135f`, guest-contact retention also redacts webhook inbox rows and unbound replies, and a redacted dead row cannot be replayed; neither runb | fixed | c7ae49a |
| B12-04 | low | The setup document these commands send operators to does not exist; two operator documents still say the bootstrap is "to be written" | fixed | 3d21a63 |
| B12-05 | low | `disable_demo_sign_ins` is weaker than `deactivate`, and its docstring overstates reversibility | fixed | 6547f5a |
| B12-06 | low | Tests would stay green if several of the guarantees they name were removed | fixed | 6547f5a |
| B12-07 | low | The local `.env` can select `SALLIMHA_ENV=local` itself, which reopens the silent fallback the settings comment says was removed | ruling | documented: set SALLIMHA_ENV explicitly, no .env on a server (progress.md) |
| B12-08 | low | `scripts/run-local-backend.sh`, run directly, flushes whatever database `.env` names, and IS_DEV connections may truncate the audit table | fixed | 6547f5a |
| B12-09 | low | The gunicorn error log can still carry a query string | ruling | gunicorn error log can include a full URI for an exception escaping Django; rare |
| B12-10 | low | `graceful_timeout = 30` is gunicorn 23's default; the effective bound is the platform's stop grace period | fixed | 0293b84 |
| B13-02 | low | a 404 from the console API now carries `code: "generic"`, so the app shows "could not be completed" instead of "not found or outside your scope" | fixed | 36f8fb8 |
| B13-03 | low | the deployed smoke test's "no development tools in the bundle" check cannot fail | fixed | 3d101ef (smoke crawls every chunk; shown to fail on a dev-tools build); completed by B14-01 |
| B13-04 | low | `_finish` checks the row's status but not that it is the same claim, so a late result from an expired claim can overwrite a newer claim | fixed | 36f8fb8 |
| B13-05 | low | the SIGTERM handler calls `threading.Event.set()`, which can deadlock with `STOP.wait()` in the failure loop | fixed | 018d98e |
| B13-06 | low | `usePoll` skips every tick while one request is pending, and requests have no timeout, so a single stalled request freezes the page in "connection lost" | fixed | 3d101ef (15 s read timeout; browser test red on the old client) |
| B13-07 | low | `infra/staging/README.md` still calls `/readyz` the readiness check, and `/readyz` now also returns 503 when one worker step is failing | fixed | 018d98e |
| B13-08 | low | the AT-49 log test does not check the customer number of the ticket it runs | fixed | 018d98e |
| B13-09 | low | unawaited click in the new hold test (B10-19 again) | fixed | 018d98e |
| B14-01 | low | the smoke test's bundle check still passes when the crawl reads no chunk at all | fixed | 7b75cac (red on a site whose entry the crawl cannot follow; green after) |
| B14-02 | low | roles.sql's closing checks do not fail a plain `psql -f` run, which exits 0 after errors | fixed | 7b75cac (`\set ON_ERROR_STOP on`; plain psql now exits 3 on an error, was 0) |
| B14-03 | low | roles.sql errors when the release job runs it as `sallimha_owner`, as PRODUCTION_SETUP §8 says to | fixed | 7b75cac (red: "permission denied to grant role" as the owner; green after, on a scratch database as a non-superuser provider admin) |
| B14-04 | low | the "choose your ticket" button titles are not isolated, so AT-38 covers message text and template variables but not button titles | ruling | not changed: the title `تذكرة #012` is fixed-format and already reads correctly (`#` next to digits joins the number); invisible marks in a 20-character button title are unverified on WhatsApp. Check both on staging |
| B14-05 | low | the supervisor's ticket finder does not ignore the invisible isolation marks, so a ticket number pasted from a customer message finds nothing (found while checking B14's residual note on AT-38) | fixed | 765cb1a (test red first: the pasted number found nothing) |
| B06-12 | info | Gunicorn graceful shutdown (default 30 s) | no change needed | gunicorn.conf.py states it |
