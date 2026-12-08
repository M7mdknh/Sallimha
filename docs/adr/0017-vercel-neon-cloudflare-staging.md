# ADR-0017: Low-cost staging on Vercel, Neon PostgreSQL and Cloudflare (worker runs per request and per minute)

- Status: accepted by the owner on 2026-12-08 ("yes, I will go with your choices")
- Amends: ADR-0002 (worker) and ADR-0004 (deployment topology) for this hosting only. The container image, the
  always-on worker and the Oracle plan stay valid and unchanged.

## Context
The owner wants to deploy on Vercel at the lowest cost and asked for MongoDB and Cloudflare. Three facts from the
code and the providers decided the shape:

1. **Database.** The app refuses any non-PostgreSQL `DATABASE_URL` (`sallimha/settings.py`), takes row locks
   (`select_for_update`, `SKIP LOCKED`), uses transaction-level advisory locks, database constraints, an
   append-only audit trigger and `LISTEN/NOTIFY`. CLAUDE.md requires a transactional database for assignment.
   MongoDB would be a rewrite of the data layer. **Decision: PostgreSQL stays.** Staging uses Neon's free PostgreSQL,
   added through the Vercel Marketplace.
2. **Server.** Vercel runs Django as a function per request (Python 3.14 is supported). Cloudflare Workers cannot run
   this Django app. Neither keeps a process running, so the always-on worker of ADR-0002 has no home.
3. **What Cloudflare is used for.** DNS for the domain, R2 as the private S3-compatible photo bucket (the app already
   supports `MEDIA_S3_ENDPOINT_URL`), and a Cron Trigger. The free Workers plan allows 5 Cron Triggers per account,
   with one minute as the shortest interval (developers.cloudflare.com/workers/platform/limits, read 2026-12-08).

## Decision
`WORKER_MODE` selects how worker passes run. `process` (default) is unchanged: `manage.py run_worker`.
`request` is for hosts without a long-running process:

- **After a request that queued work.** The three wake-ups (`inbox`, `outbox`, `dispatch`) go through
  `core.wake.wake()`. It still sends `pg_notify` (harmless without a listener). In request mode it also marks the
  current request once the transaction commits. `core.middleware.RunWorkerAfterRequest` then runs one
  `worker.run_once()` before the response is returned. A customer's button tap (webhook) and a valet's
  "Car ready" are therefore handled and the messages sent within the same request, not up to a minute later.
- **Every minute.** A Cloudflare Worker with a Cron Trigger calls `POST /internal/worker-tick` with
  `Authorization: Bearer <WORKER_TICK_SECRET>`. That runs one pass, which covers deadlines (offer expiry, alerts),
  retries and anything a failed request left behind. Without a configured secret the endpoint answers 404.
- Passes may overlap (cron plus requests). That is safe by ADR-0002: work is claimed with
  `FOR UPDATE SKIP LOCKED` and leases.
- `WORKER_HEARTBEAT_STALE_SECONDS` becomes configurable. With a one-minute tick, staging sets 150 so `/readyz` does
  not report a working setup as stale between ticks.
- `DATABASE_POOLED=1` sets `DISABLE_SERVER_SIDE_CURSORS` for a transaction-mode pooler (Django 6.1 docs). Django
  already uses client-side binding with psycopg 3, so no prepared statements reach the pooler.
- **All advisory locks are transaction-level** (`pg_advisory_xact_lock`), which works through a transaction pooler.
  The inbox lock was session-level: through a pooler its unlock could run on another server connection, leaving it
  held forever, or letting two passes process the inbox at once. It is now taken per message inside that message's
  transaction, which keeps one-at-a-time, oldest-first processing in both worker modes. A test fails if a
  session-level advisory lock appears in the app again.
- In request mode, `/readyz` judges the worker by the tick's heartbeat (`cron`) only. Passes after requests also
  write a heartbeat, but only the tick proves deadlines and alerts still run.
- Outside local/test, `WORKER_MODE=request` requires a `WORKER_TICK_SECRET` of 32+ characters.

## Consequences
- Worst-case delay for time-based work (an offer deadline, an alert) is about one minute plus the pass, instead of
  about one second. Customer-triggered and staff-triggered work is not delayed. This is accepted for staging.
- A request that queued work takes longer: one pass, normally under a second, at most the outbox send budget
  (10 s) plus one send. A failure in that pass is logged and never fails the request: the work is durable and the
  next tick retries it.
- A tick every minute keeps the database awake all day. Neon's free compute allowance must be checked against that.
  If it is exceeded, the cron can be limited to event hours (a cron expression with an hour range).
- **Vercel Hobby is for personal, non-commercial use** (Vercel terms §4). Staging with synthetic data fits that. A
  paying venue needs Vercel Pro or the Oracle plan.
- Not verified until the first deploy (marked to be confirmed, never PASS without observation):
  - Vercel's build and bundle of `services/api`;
  - the console served by WhiteNoise from inside the function;
  - `TRUSTED_PROXY_COUNT` behind Vercel;
  - whether R2 accepts or needs no `x-amz-server-side-encryption` header (staging starts with `MEDIA_S3_SSE`
    empty);
  - the Neon variable names.
- Real WhatsApp checks stay BLOCKED until observed on real phones (docs/staging/whatsapp-onboarding.md).

## Alternatives considered
- **MongoDB.** Rejected: a rewrite, and against the transactional-database rule.
- **Vercel Cron.** Rejected: Hobby runs at most once a day.
- **Oracle Always Free VM** (infra/staging/oci-riyadh-plan.md). This keeps an always-on worker and is still the
  recommended host for a paying pilot. The owner chose Vercel for now.
