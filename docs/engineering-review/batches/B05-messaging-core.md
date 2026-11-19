# B05: messaging and core (services/api)

- **Reviewer:** batch agent B05, 19 Nov 2026, read-only. Starting revision `6914146`.
- **Read first:** CLAUDE.md, docs/SYSTEM_OVERVIEW.md, docs/04, docs/11, ADR-0002, ADR-0004, ADR-0008, ADR-0010,
  ADR-0011, ADR-0014.
- **Also read to check behaviour across files:**
  - settings.py and console/urls.py: simulator and transport guards.
  - ops/apps.py: the worker steps.
  - ops/services/relevance.py, guest_messages.py and handover.py: the outbox hooks.
  - ops/services/retention.py, guest_identity.py, tokens.py, staffdir.py and retrieval.py.
  - console/common.py: idempotency.
  - Dockerfile and infra/staging/README.md.
  - The core audit trigger migration.
- **Not run:** no tests, servers or migrations.
- **Provider facts:** checked against the batch's own docs/11 and a third-party typed schema of the Cloud API webhooks
  (Context7 `/dogalyir/whatsapp-cloud-api-types`, which confirms the `reaction` and `system` message types). Anything
  marked "verify in staging" was not confirmed in Meta's own documentation.
- **Retired flow:** `messaging/flows/valet.py`, `valet_retrieval.py` and `notify.py` were reviewed as retired-only
  (decision V1). This report does not propose deleting them.

## 1. Per-file table

| Path | Reviewed | Findings | Assessment |
|---|---|---|---|
| core/__init__.py | yes | — | Empty package marker |
| core/apps.py | yes | — | Trivial AppConfig |
| core/audit.py | yes | B05-09, B05-23 | A thin append helper. Its correlation ids are wrong in the worker (B05-09). The trigger does not block TRUNCATE (B05-23) |
| core/context.py | yes | B05-09 | `current_correlation_id` sets one id for the whole process outside requests |
| core/crypto.py | yes | — | Sound: MultiFernet with the previous keys, HMAC-SHA256 keyed hashes with a candidate list, `compare_digest`, `secrets` |
| core/errors.py | yes | — | Fine |
| core/idempotency.py | yes | B05-11 | Correct for sequential replays and different bodies. A concurrent retry can return an error for an action that succeeded |
| core/locks.py | yes | — | Transaction-scoped advisory lock, with a guard; fine |
| core/logging.py | yes | B05-13 | Masking is sound for Python logging. The gunicorn access log bypasses it |
| core/management/__init__.py | yes | — | Empty |
| core/management/commands/__init__.py | yes | — | Empty |
| core/management/commands/deploy_check.py | yes | B05-22 | Good gate. The worker line checks whichever worker is running, not the release |
| core/management/commands/rotate_keys.py | yes | B05-10, B05-17 | Re-encrypt and re-hash are correct. The conversation re-key can violate a unique constraint. `--verify` leaves out hashes it cannot recompute |
| core/management/commands/run_worker.py | yes | B05-04, B05-05, B05-18 | LISTEN/NOTIFY plus polling is sound. The error path's `sigtimedwait` swallows SIGTERM (tested), so a failing worker ignores shutdown. Shutdown does not stop between sends |
| core/middleware.py | yes | — | Correlation-id validation and a 503 on database errors are fine |
| core/models.py | yes | — | Fine |
| core/phone.py | yes | B05-16 | Strict and well coded. The docstring of `mask_e164` overstates what it hides |
| core/plate.py | yes | — | Conservative, with documented limits; no defect found |
| core/views_console.py | yes | — | Fine (no-store index) |
| core/views_health.py | yes | B05-06, B05-16 | `/readyz` uses a 15-second worker threshold that a normal slow pass exceeds. The ADR says readiness checks storage; the code does not |
| core/worker.py | yes | B05-04, B05-06 | No per-step isolation. The heartbeat is written only at the end of a pass |
| messaging/__init__.py | yes | — | Empty |
| messaging/apps.py | yes | — | Registers the inbox (10) and outbox (90) steps; fine |
| messaging/catalogue.py | yes | B05-03, B05-21 | Copy is fine. No explicit template parameter order; see B05-03 |
| messaging/flows/__init__.py | yes | — | Empty |
| messaging/flows/guest.py | yes | B05-15, B05-19, B05-20, B05-24 | Authorisation and binding logic are sound. Non-content message types get a help reply. Help goes to an arbitrary ticket |
| messaging/flows/valet.py | yes | B05-24 | **Retired-only** (`STAFF_CHANNEL=whatsapp`). Each reply is deduplicated by the inbound id; scoped to the staff member's own tokens. Only the shared ticket-number formatter (B05-24) |
| messaging/flows/valet_retrieval.py | yes | — | **Retired-only.** Thin wrappers over the service outcomes. No finding raised |
| messaging/hooks.py | yes | — | A simple registry; fine |
| messaging/inbound.py | yes | B05-02, B05-09, B05-16 | Dead inbox rows are never surfaced. The ordering claim in the docstring is false |
| messaging/models.py | yes | B05-03, B05-07, B05-16 | `params` is jsonb, so key order is lost. The inbox keeps phone numbers in clear. Unused inbox fields |
| messaging/notify.py | yes | B05-24 | **Retired-only.** Both functions are for staff only and are no-ops in app mode: `enqueue` returns None and `tokens.issue` returns "" |
| messaging/outbox.py | yes | B05-01, B05-05, B05-20, B05-21, B05-24 | The core send loop. The lease and batch-claim design breaks with two or more workers and on crash or kill |
| messaging/parse.py | yes | B05-14, B05-15 | Defensive parsing. It ignores `metadata.phone_number_id` and does not filter non-content message types |
| messaging/router.py | yes | — | Fine. In app mode every inbound message is treated as the customer's |
| messaging/simulator.py | yes | — | Development only. It signs with the app secret, but it is reachable only through the simulator API, which settings refuse outside local and test |
| messaging/simulator_api.py | yes | — | Development only, and unreachable in production. Three guards: settings raise when `SIMULATOR_ENABLED` or the fake transport is set outside local/test (settings.py:281-284); the routes are mounted only when enabled (console/urls.py:109); and each view calls `_guard()` |
| messaging/status.py | yes | B05-01 | Monotonic rank, duplicate-safe. Statuses that arrive before the provider id is recorded stay orphaned (see B05-01) |
| messaging/transport.py | yes | B05-03, B05-08 | Template parameters come out in jsonb key order. All 4xx responses are classed as permanent. The error body is not read |
| messaging/webhook.py | yes | B05-12, B05-14 | The signature is checked over the raw body, in constant time, with the current and previous secret. Correct. A non-ASCII input gives a 500 |

Checked and found correct, with no finding:
- **Signature verification:** HMAC-SHA256 over `request.body`, before parsing, with the current and previous secret,
  using `hmac.compare_digest`.
- **Verify-token handshake:**
  - Refused when no token is configured.
  - Requires `hub.mode=subscribe` and a constant-time compare.
  - Echoes the challenge as text/plain, and nosniff is on. The Semgrep hit is a false positive.
- **Inbound deduplication:** `event_key` is unique, and `get_or_create` runs inside the transaction. Status events are
  unique on (id, status, timestamp).
- **Status order:** status rank never goes backwards, and FAILED after DELIVERED is ignored.
- **At-least-once:** the outbox and its docstrings never claim exactly-once. Crashes mid-send become DELIVERY_UNKNOWN
  and are never resent automatically.
- **Obsolete messages:** they are checked just before sending (ADR-0010).
- **Template or session:** chosen by the stored last-inbound time, taken from the provider timestamp.
- **Services roll back their own writes:** they use nested `atomic` blocks, so a `DomainError` caught in a flow does
  not commit partial writes.
- **Audit:** an UPDATE/DELETE trigger exists (core migration 0003).
- **Idempotency scope:** the scope includes the staff id and the path. The fingerprint is a canonical JSON SHA-256.
  Refused commands are not stored.
- **Phone parsing:** no truncation or guessing; country codes kept; Arabic-Indic and Persian digits accepted.
- **Plate parsing:** strict letter set; the display value is kept as entered.

## 2. Findings

### High

#### B05-01: two or more workers can mark messages that are still being sent as DELIVERY_UNKNOWN; the customer gets them but the record says otherwise

- **Severity:** high. **Category:** concurrency, outbox delivery semantics. **Confidence:** 85.
- **Evidence:**
  - outbox.py:25 sets `LEASE = 30 s`.
  - outbox.py:132-144: `_claim` leases up to `limit=20` rows at once, with `lease_until = now + LEASE`. `now` is the
    time the pass started (worker.py:27), after the inbox, dispatch and alert steps have already used part of it.
  - transport.py:112 allows up to 10 s per send, so a batch can take up to 200 s.
  - outbox.py:121-125: `recover_expired_leases` marks any SENDING row whose lease has passed as DELIVERY_UNKNOWN.
  - outbox.py:186: the send does not recheck the row's status first.
  - outbox.py:150-151: `_finish` discards the result when the row is no longer SENDING.
  - ADR-0002:21 and ADR-0004:13 declare "multiple worker replicas are safe". Old and new workers also overlap during a
    rolling deploy.
- **Scenario:** the provider is slow, and three sends in worker A's batch time out. That takes 30 s, so the rest of
  A's lease has run out. Worker B starts a pass and marks A's remaining claimed rows DELIVERY_UNKNOWN. Then:
  - A still sends them, and the customer receives the ticket or "car ready" message.
  - `_finish` refuses to record SENT and the `provider_message_id`.
  - Later status webhooks find no row (status.py:23-24 returns), so the row stays DELIVERY_UNKNOWN.
  - The supervisor sees a failed customer message. If they choose Resend, the customer gets a duplicate.
- **Second, narrower race:** worker B can process a "sent" or "failed" status for a message in the milliseconds
  before A's `_finish` commits the provider id. That status is stored with `outbox=None` and never linked, so a
  provider FAILED never raises the supervisor issue.
- **Suggested fix:**
  - Before each send, renew the lease with the database clock and check that the row is still ours:
    `UPDATE … SET lease_until = now() + lease WHERE id = %s AND status = 'SENDING' RETURNING id`. Skip the row if
    nothing is returned.
  - Make `LEASE` larger than the transport timeout plus a margin, and claim one row (or a time-boxed few) at a time.
  - Let `_finish` record SENT and the provider id when the row was flipped to DELIVERY_UNKNOWN by lease recovery: the
    provider id is proof the message was sent.
  - When a status arrives for an unknown id, keep it so it can be matched once the id is recorded. Alternatively, send
    the outbox id as `biz_opaque_callback_data` so status callbacks can be correlated even when the send response was
    lost. That field has not been verified against Meta's documentation: verify in staging.
  - Add a regression test with two workers and a slow fake transport.

#### B05-02: dead inbox rows are invisible and cannot be replayed, so a customer's car request can be silently lost

- **Severity:** high. **Category:** reliability, silent failure. **Confidence:** 90.
- **Evidence:**
  - inbound.py:15 sets `MAX_ATTEMPTS = 5`.
  - inbound.py:41-44 retries with backoff of `2**attempts` seconds (2, 4, 8, 16), then marks the row DEAD. The row
    reaches DEAD about 30 s after it first fails.
  - A repository-wide grep shows `WebhookInbox` is used only in `messaging/` and its migration. No console view, alert,
    retention job or replay command reads it.
- **Scenario:** a guest taps **Request my car**. The handler fails five times in 30 s: for example a lock timeout during
  a busy moment, or a bug in an edge case. Then:
  - Meta already received a 200, so the event will not be redelivered.
  - The row is DEAD. Nobody is alerted, Operations shows nothing, and the guest gets no reply.
  - The car is never requested. This breaks "an action acknowledged as complete must be durably committed" in spirit:
    the request is stored but abandoned.
- **Suggested fix:**
  - When a row goes DEAD, raise an alert: event-scoped when the sender's binding can be resolved, organisation-wide
    otherwise.
  - List dead inbox rows under Settings → Advanced → message delivery, with an audited replay that resets the row to
    RECEIVED.
  - Use a longer backoff, for example capped at five minutes over an hour, so a short database or lock problem does not
    use up all the attempts.

#### B05-03: template parameters go out in jsonb key order, not wording order, so real template sends put the wrong values in place

- **Severity:** high: latent, on the customer's critical path, and it appears as soon as real templates are used.
  **Category:** provider integration correctness. **Confidence:** 85.
- **Evidence:**
  - transport.py:81-82 builds the positional body parameters from `payload.params.values()`.
  - The params are stored in `MessageOutbox.params`, a `JSONField` (models.py:52), which is `jsonb` on PostgreSQL.
    jsonb does not keep key order: it sorts keys by length, then by byte.
  - outbox.py:85-95 rebuilds the params from the stored row and appends `code` last.
- **Effect on the customer messages:**
  - `guest.ticket` is enqueued with `{"ticket", "venue"}` (ops/services/guest_messages.py:90; catalogue wording "ticket
    {ticket} at {venue}"). It comes back as `venue, ticket`.
  - `guest.car_ready` is enqueued with `{"ticket", "pickup_point"}` (ops/services/handover.py:57). Both that order and
    the jsonb order (`ticket, pickup_point`) differ from the wording order ("ready at {pickup_point} … ticket
    {ticket}"). Nothing in the code defines the positional order at all.
- **Test gap:** tests/messaging/test_catalogue_contract.py builds `OutboundPayload` directly, without going through the
  database, so the test suite cannot catch this. The fake transport ignores template parameters altogether.
- **Cost:** with Meta templates numbered `{{1}}`, `{{2}}` in wording order, either:
  - customers receive "your ticket is <venue> at #012" and "ready at #012 … show ticket <pickup point>"; or
  - Meta refuses the send for a format mismatch. That returns a 4xx, which becomes PermanentSendError and then a dead
    letter (see B05-08).
- **Suggested fix:**
  - Declare the ordered parameter names for each template in the catalogue, for example
    `TEMPLATE_PARAMS = {"guest.ticket": ("ticket", "venue"), …}`, and build `components` from it. Fail loudly when a
    parameter is missing or extra.
  - Add a contract test that enqueues, re-reads from the database and builds the Cloud request.
  - The template language code (`"ar"` or `"en"`, transport.py:90) must match the codes the templates are approved
    under: verify in staging.

### Medium

#### B05-04: `run_once` does not isolate its steps, so one failing step stops all customer messages and the heartbeat

Coordinator observation 1: **confirmed**.

- **Severity:** medium. **Category:** worker resilience. **Confidence:** 90.
- **Evidence:**
  - worker.py:29-31 runs the steps in order (inbox 10, expire_offers 20, expire_relocation_offers 21, dispatch 30,
    alerts 40, outbox 90; from ops/apps.py:14-17 and messaging/apps.py:11-12) with no `try`.
  - The heartbeat (worker.py:31) is written only if every step returns.
  - run_worker.py:47-52 catches the exception and tries again about 1 s later.
- **Scenario:** a row that makes `dispatch.raise_alerts` raise on every pass, or a bug in it, leaves the outbox step
  (step 90) unreached forever. Effects:
  - No ticket, "car ready" or rating message is sent.
  - Offer expiry stops if the poison is earlier in the order.
  - The only signal is a stale heartbeat and a traceback every second.
- **Suggested fix:**
  - Wrap each step: log it, record `{name: "error"}` in the stats, and continue.
  - Keep a count of consecutive failures per step and raise an alert after N of them.
  - Write the heartbeat every pass, together with the list of failing steps, so `/readyz` and Operations can say
    "worker running, step X failing" rather than only "stale".

#### B05-05: claimed rows that were never sent become DELIVERY_UNKNOWN after any exception or a kill during the batch

- **Severity:** medium. **Category:** outbox delivery semantics, graceful shutdown. **Confidence:** 85.
- **Evidence:**
  - outbox.py:132-144 claims up to 20 rows as SENDING.
  - outbox.py:168-206 sends them one at a time.
  - Nothing catches an exception raised by `_finish`, a hook, `still_relevant` or a database error (outbox.py:150-159,
    169). It leaves the loop with the remaining rows still SENDING, and outbox.py:121-125 later turns them into
    DELIVERY_UNKNOWN ("may already have it").
  - SIGTERM only sets a flag (run_worker.py:29-33), and the send loop never checks it.
  - A batch can take up to 200 s, against a typical 10-30 s grace period before SIGKILL: Docker's default stop
    timeout is 10 s.
- **Scenario:** a deploy restarts the worker during a slow batch. The rows the worker never handed to the provider end
  as "unknown". The supervisor must decide whether to resend tickets that never went out, and the console warns that a
  resend may duplicate. Customers wait until someone acts.
- **Suggested fix:**
  - Claim one row per transaction, or return rows not yet sent to PENDING in a `finally`.
  - Pass a stop event into `send_due` and stop between rows.
  - Only a row actually handed to `transport.send` should be able to reach DELIVERY_UNKNOWN.

#### B05-06: the 15-second heartbeat threshold is shorter than a normal slow pass; the heartbeat also writes every pass

Coordinator observation 3: confirmed, but the cost of the extra writes is small. The real problem is the false "stale".

- **Severity:** medium. **Category:** health and observability. **Confidence:** 75.
- **Evidence:**
  - settings.py:292 sets `WORKER_HEARTBEAT_STALE_SECONDS = 15`.
  - The heartbeat is written only at the end of a pass (worker.py:31).
  - A single pass can process 100 inbox items and then 20 sends of up to 10 s each.
  - `/readyz` returns 503 when the heartbeat is stale (views_health.py:57-62). infra/staging/README.md:13 names
    `/readyz` as the readiness check.
  - The heartbeat's time comes from the worker host's clock (worker.py:31), and is compared with the web host's clock
    (views_health.py:28-32).
- **Cost:**
  - While the provider is slow, the worker reports "stale" although it is working. Operations and the monitoring
    alarms cry wolf.
  - If any platform uses `/readyz` as the web container's readiness probe, a worker hiccup takes every web replica out
    of rotation. The staging plan uses `/healthz` for the load balancer, so for now this is only a documentation risk.
  - The heartbeat UPDATE runs about once a second when idle. That is harmless at pilot scale.
- **Suggested fix:**
  - Beat at the start of each step, and in the send loop, using the database's `now()`; throttle it to about once
    every 5 s.
  - Time-box the outbox step to well under the threshold.
  - State in infra/staging/README.md that `/readyz` is for monitoring, not the web readiness probe. Alternatively, split
    it into web readiness (database only) and the worker status.

#### B05-07: the webhook inbox keeps customers' phone numbers and message text in clear, indefinitely

- **Severity:** medium. **Category:** privacy, data retention. **Confidence:** 90.
- **Evidence:**
  - webhook.py:46-50 stores `asdict(item)`, which includes `from_phone`, `from_user_id`, `text` and `recipient_phone`,
    in `WebhookInbox.payload` (plain jsonb).
  - ops/services/retention.py:36-53 purges bindings, photos and incident evidence only. Nothing deletes or redacts inbox
    rows (grep).
  - SYSTEM_OVERVIEW §6 says "Customer phones … are encrypted".
- **Scenario:** retention redacts a closed ticket's guest binding (`phone_enc=""`, retention.py:72), but the guest's
  number and every message they wrote remain readable in `messaging_webhookinbox` and in database backups.
- **Suggested fix:**
  - After a row is processed, drop the personal fields from it or replace them with the keyed hash.
  - Purge processed and dead rows older than N days in the retention job. Apply the same to `MessageStatusEvent` and to
    outbox rows of closed tickets.
  - Secondary point: there is no index on `MessageOutbox.sent_at`, and `whatsapp_status()` (views_health.py:44) runs on
    every valet poll. That only matters if the table keeps growing.

#### B05-08: transport errors are classed by HTTP status only; every 4xx is permanent and the error body is never read

- **Severity:** medium. **Category:** error classification, ADR-0010. **Confidence:** 75. The specific Graph error codes
  are to be verified in staging, as docs/11 already requires.
- **Evidence:**
  - transport.py:113-116: 429 and 5xx are transient; every other HTTPError is permanent with the text `"http <code>"`.
  - outbox.py:196-197 turns a permanent error into DEAD immediately.
  - outbox.py:80 opens the 24-hour session window with no safety margin.
- **Scenarios:**
  - **Expired or revoked access token** (401 or 403): every queued customer message, tickets included, becomes a dead
    letter in one pass, instead of staying queued through what is really a configuration outage.
  - **Session message refused because the window has just closed:** the message dies instead of being retried as a
    template.
  - **Throttling returned as a 400 with a Graph code:** the message dies instead of being retried.
  - Operators see only "http 400".
- **Suggested fix:**
  - Read a bounded error body and parse `error.code`.
  - Class by code:
    - authentication or configuration: transient, with an admin alert;
    - throttling: transient;
    - re-engagement (window closed): resend as a template;
    - invalid recipient: permanent.
  - Store the code in `last_error`.
  - Use a margin of about 23 hours in `choose_mode`.

#### B05-09: worker audit rows share one correlation id for the life of the process

- **Severity:** medium. **Category:** audit trail quality. **Confidence:** 90.
- **Evidence:**
  - context.py:7-12: `current_correlation_id()` sets a random id the first time it is read and never clears it.
  - Only the HTTP middleware resets it (middleware.py:16-20).
  - run_worker.py and inbound.py:25-45 never set or reset it.
  - audit.py:26 writes it into every audit row.
- **Cost:** all worker-originated audit rows share one id, for example guest requests from WhatsApp, offer expiry and
  alerts. Correlating them suggests links between unrelated actions, and an incident investigation cannot tie an audit
  row to the inbound message that caused it.
- **Suggested fix:** set a fresh id per inbox item (for example derived from the provider message id), per outbox row
  and per step, and reset it afterwards. This is a few lines.

#### B05-10: `rotate_keys --apply` can fail on the unique conversation key and leave the rotation stuck

- **Severity:** medium. **Category:** key rotation (ADR-0009). **Confidence:** 75.
- **Evidence:**
  - rotate_keys.py:75-77 renames `guest:<old hash>` to `guest:<new hash>`.
  - `.exclude(party_key=new)` has no effect, because the filter already pins `party_key=old`.
  - `Conversation.party_key` is unique (models.py:96).
- **Scenario:**
  1. HASH_KEY is changed during a live period.
  2. A returning guest gets a new ticket. Its binding is hashed with the new key, and `note_inbound` creates
     `guest:<new hash>`.
  3. `--apply` reaches the guest's old binding and the update raises IntegrityError. The batch rolls back, and every
     rerun fails at the same row.
- **Cost:** HASH_KEY_PREVIOUS can never be removed, including after a key compromise.
- **Suggested fix:** when the target key already exists, merge: keep the later `last_inbound_at`, then delete the old
  row.

#### B05-11: a retry with the same Idempotency-Key while the first request is still running can return an error for an action that succeeded

- **Severity:** medium. **Category:** idempotency (AT-34). **Confidence:** 70.
- **Evidence:**
  - idempotency.py:21-23 checks for an existing record before running `fn`, outside any lock.
  - `fn` (console/common.py:136-140) then runs. A `DomainError` response is raised as `_Refused` and not stored
    (common.py:145-146).
- **Scenario:** the app times out and retries "Delivered" or "I'll bring it" with the same key while the first request
  is still running.
  1. The retry blocks on the ticket lock.
  2. The first request commits.
  3. The retry sees the new state and returns 409, for example `invalid_state`, instead of replaying the success.
  4. The valet sees an error for an action that succeeded.
- **Not affected:** actions that take no row lock (creations). Their duplicate is rolled back by the unique insert,
  which is correct.
- **Suggested fix:** at the start of the `atomic` block, take `pg_advisory_xact_lock(hashtext(scope || ':' || key))`,
  then re-read the record before running `fn`.

#### B05-18: the worker's error path swallows SIGTERM, so a failing worker ignores shutdown until it is killed

Coordinator observation 2: **confirmed as a functional bug, by test.**

- **Severity:** medium. **Category:** graceful shutdown. **Confidence:** 95.
- **Evidence:**
  - run_worker.py:52 is `signal.sigtimedwait([SIGTERM, SIGINT], 1.0) if hasattr(...) else None`, and the return value
    is thrown away.
  - `sigtimedwait` takes a signal in its set from the process and returns it. The Python handler (run_worker.py:29-33)
    does not run, so the `stopping` flag stays false.
- **Test:** a throwaway scratchpad script, under Python 3.14.4 (the image is `python:3.14-slim`), not a project test.
  1. Install the same SIGTERM handler.
  2. Send SIGTERM 0.3 s into `sigtimedwait([SIGTERM, SIGINT], 1.0)`.
  3. Result: the call returned `struct_siginfo(si_signo=15, …)`, and the handler's flag was **not set**.
- **Scenario:** the worker is in the failure loop: database down, or a step failing every pass (B05-04). Each pass
  fails in milliseconds and then waits 1 s here, so a SIGTERM almost always lands in that wait.
  - The SIGTERM is discarded, and the worker keeps looping until the platform's SIGKILL.
  - Every stop or deploy during an incident takes the full grace period and ends in a kill.
  - Combined with B05-05, rows claimed at that moment become DELIVERY_UNKNOWN.
  - Ctrl-C (SIGINT) is swallowed the same way in development.
- **Second cost:** a step that keeps failing logs a full traceback every second, with no backoff.
- **Fix:**
  - Set a `threading.Event` in the handler and wait on it: `stop_event.wait(delay)`, with exponential backoff from 1 to
    30 s.
  - Or, at least, treat a non-None return from `sigtimedwait` as a stop.
  - Limit repeated tracebacks to one per backoff interval.
  - Add a regression test that sends SIGTERM to a worker stuck in the failure loop and expects it to exit.

### Low (each cheap and clearly better)

#### B05-12: non-ASCII input makes the webhook return 500 instead of 403

- **Category:** robustness. **Confidence:** 85.
- **Evidence:** webhook.py:33 and 64-66 call `hmac.compare_digest(str, str)`, which raises TypeError for non-ASCII
  text. An unauthenticated signature header or `hub.verify_token` then produces a 500 with a traceback.
- **Fix:** compare `.encode()` bytes.

#### B05-13: the gunicorn access log bypasses masking

- **Category:** log redaction. **Confidence:** 75.
- **Evidence:**
  - Dockerfile:28-29 runs gunicorn with `--access-logfile -`.
  - gunicorn's access logger has its own handler, so the `MaskingFilter` in settings.py:306 never sees it.
  - The default format logs the full request line, query string included. Meta's verification GET therefore logs
    `hub.verify_token` in clear, and so does the ticket search `?q=`.
- **Fix:** an access log format with `%(U)s` (the path only), or gunicorn `logconfig_dict` routed through
  `MaskingFormatter`.

#### B05-14: the webhook does not check which phone number an event belongs to

- **Category:** provider integration. **Confidence:** 65.
- **Evidence:** parse.py:78-85 ignores `value.metadata.phone_number_id`.
- **Cost:** if the Meta app also has a test or staging number, that number's messages and statuses are processed as
  this deployment's.
- **Fix:** skip changes whose `phone_number_id` differs from `WHATSAPP_PHONE_NUMBER_ID`, when that setting is set.

#### B05-15: a reaction, system or unsupported message gets a help reply

- **Category:** guest experience. **Confidence:** 80.
- **Evidence:** parse.py:36-49 passes these types through with no text. guest.py:103-105 then sends `guest.help`, so a
  guest who reacts with a thumbs-up to "car ready" receives a help message.
- **Fix:** ignore `reaction`, `system` and `unsupported` (the message types are confirmed in the typed schema).

#### B05-16: comments and code no longer match

- **Category:** readability. **Confidence:** 85.
- **The mismatches:**
  - **inbound.py:1-2** claims "strictly in arrival order … never processed out of sequence". A failed row is retried
    later while the rows after it proceed (inbound.py:44 and 55-61), and the order is our arrival order, not the
    provider's.
  - **phone.py:46** claims "at least half the national number stays hidden". For 9-digit numbers, such as Saudi
    mobiles, it shows 5 of 9 digits.
  - **ADR-0004:19** says `/readyz` checks storage. views_health.py:57-62 does not.
  - **`WebhookInbox` unused fields:** `PROCESSING` and `lease_until` (models.py:10, 22) are never used. The inbox uses an
    advisory lock, not the lease described in ADR-0002.
- **Fix:** correct the text, or show only the last 3 digits for 9-digit numbers. Mark the unused fields as unused, or
  drop them in a later migration.

#### B05-17: `rotate_keys --verify` can report "pending 0" while live tokens still need HASH_KEY_PREVIOUS

- **Category:** key rotation, operator guidance. **Confidence:** 75.
- **Evidence:**
  - rotate_keys.py:6-7 tells the operator to remove the previous keys "only when it reports pending 0".
  - The verify count leaves out action tokens and account setup codes (staffdir.py:112, 150), which cannot be
    recomputed.
- **Cost:** removing HASH_KEY_PREVIOUS breaks guests' live "Request my car" buttons and outstanding setup codes.
- **Fix:** print the number of live, unexpired action tokens and setup codes, and say that HASH_KEY_PREVIOUS stays
  until that number reaches 0.

#### B05-19: a guest with several active tickets has help routed to an arbitrary ticket

- **Category:** routing. **Confidence:** 70.
- **Evidence:**
  - guest.py:106 uses `authorized[0]`.
  - The bindings are ordered by `ticket__display_number` across all events and organisations
    (guest_identity.py:33-34).
- **Cost:** a help message can reach another venue's team.
- **Fix:** use the binding matched through `context_id`, otherwise the most recent ticket. Alternatively, raise the
  help item on each matching ticket.

#### B05-20: replies to unknown senders always go as templates

- **Category:** cost and template coverage. **Confidence:** 75.
- **Evidence:**
  - `note_inbound` is called only for bindings (guest.py:42-43).
  - `choose_mode` looks up `guest:<to_phone_hash>` (outbox.py:78-82). No conversation is found for an unbound sender.
- **Cost:** `guest.help`, `guest.no_active_ticket` and `guest.not_authorized` each need an approved template and are
  charged as templates, although the sender has just opened the window.
- **Fix:** note the inbound for `keyed_hash(from_phone)` on every message that carries a phone number.

#### B05-21: an admin's wording overrides do not change template messages

- **Category:** product clarity. **Confidence:** 70.
- **Evidence:**
  - catalogue.py:281-284 applies the overrides.
  - outbox.py:109 applies them only to `text`.
  - In template mode, transport.py:80-90 sends the Meta-approved template, and the text is ignored. Most customer
    messages are template sends, `guest.ticket` always.
- **Fix:** have Settings state which messages a wording change affects.

#### B05-22: `deploy_check` cannot attest the new release's worker

- **Category:** release gate. **Confidence:** 70.
- **Evidence:** deploy_check.py:67-71 runs in the release job, before rollout (infra/staging/README.md:9).
  - On a fresh database there is no heartbeat yet, so it fails.
  - Later, it passes on the old version's worker.
- **Fix:** report the worker line as informational before rollout, and check the new worker's heartbeat in the
  post-rollout smoke test.

#### B05-23: the append-only audit trigger does not cover TRUNCATE

- **Category:** audit integrity. **Confidence:** 80.
- **Evidence:** core migration 0003 adds a `BEFORE UPDATE OR DELETE` row trigger. TRUNCATE bypasses row triggers.
- **Fix:** add a `BEFORE TRUNCATE … FOR EACH STATEMENT` trigger that raises. Ideally the application role should also
  not own the table.

#### B05-24: small duplication and an unused parameter

- **Category:** duplication, dead code. **Confidence:** 90.
- **Evidence:**
  - The ticket number is formatted as `#{display_number:03d}` in three places in this batch: `valet.t`
    (valet.py:62-63), `notify._t` (notify.py:6-7) and inline in guest.py:114. Copies also exist in ops (for example
    `handover._t`).
  - `outbox.supersede` takes a `now` parameter it never uses (outbox.py:210).
- **Fix:** one `ticket_label(ticket)` helper, for example on the Ticket model; drop `now` from `supersede` and its
  callers.

## 3. Summary

- **Files reviewed:** 40 of 40, each read in full.
- **Findings:** 24 in all. None critical.
  - High 3: B05-01, B05-02, B05-03.
  - Medium 9: B05-04 to B05-11, and B05-18.
  - Low 12: B05-12 to B05-17, and B05-19 to B05-24.
- **Coordinator's observations:**
  1. **No per-step isolation:** confirmed. Recorded as B05-04.
  2. **The sigtimedwait line:** a real bug, **confirmed by test** under Python 3.14.4. `sigtimedwait` returns the
     SIGTERM and the handler never runs, so a worker in its failure loop ignores shutdown until SIGKILL. Recorded as
     B05-18, medium.
  3. **Heartbeat every pass:** confirmed. The writes are cheap. The real problem is the 15-second threshold against
     passes that can take minutes. Recorded as B05-06.
