# B03: database migrations (services/api/*/migrations)

- **Reviewer:** Feature Dev code-reviewer agent, read-only (its tools cannot write; the coordinator saved this report
  from its final reply, unchanged in substance).
- **Revision:** working tree of `review/engineering-2026-11-19` at `1cc9da2` (the agent ran no git command).
- **Read first:** `CLAUDE.md`, ADR-0003, ADR-0014 and ADR-0015 (ADR-0011's role consolidation taken from ADR-0014 and
  the comment in migration 0010). Also `core/idempotency.py`, `console/common.py:120-149`, the head of
  `ops/data/vehicle_catalogue_2026_11.json` and the `core/plate.py` imports. The current model files were not read.
- **Method:** all 26 files read in full; every operation checked by hand; each protected invariant checked against
  the migration that creates it; raw SQL Django cannot see; lock and time exposure on a live database; retired roles by
  grep over `services/`. Nothing was run.

## 1. Per-file table

| path | reviewed | findings | assessment |
|---|---|---|---|
| services/api/core/migrations/__init__.py | yes (empty) | — | ok |
| services/api/core/migrations/0001_initial.py | yes | — | WorkerHeartbeat only |
| services/api/core/migrations/0002_audit_idempotency.py | yes | B03-09 | `(scope,key)` unique is correct; the actor is only embedded in the scope string |
| services/api/core/migrations/0003_audit_append_only_trigger.py | yes | B03-01, B03-02 | Blocks row UPDATE and DELETE; TRUNCATE is not covered |
| services/api/core/migrations/0004_login_attempts.py | yes | — | superseded by 0005 |
| services/api/core/migrations/0005_login_throttle.py | yes | — | DeleteModel on transient throttle data; acceptable |
| services/api/core/migrations/0006_login_known_network.py | yes | — | ok |
| services/api/core/migrations/0007_idempotency_fingerprint.py | yes | — | `''` default handled in `core/idempotency.py:13` (a blank stored fingerprint is not compared) |
| services/api/messaging/migrations/__init__.py | yes (empty) | — | ok |
| services/api/messaging/migrations/0001_messaging_infra.py | yes | — | outbox dedupe, status-event and inbox uniqueness all present |
| services/api/messaging/migrations/0002_outbox_raw_recipient.py | yes | — | CHECK swapped atomically; existing rows satisfy it |
| services/api/messaging/migrations/0003_outbox_obsolete.py | yes | — | choices only, no SQL |
| services/api/ops/migrations/__init__.py | yes (empty) | — | ok |
| services/api/ops/migrations/0001_operational_model.py | yes | B03-07, B03-08 | core invariants present; retired roles appear here (line 85) |
| services/api/ops/migrations/0002_same_event_composite_fks.py | yes | B03-07 | correct for task and request only |
| services/api/ops/migrations/0003_incidents_holds.py | yes | B03-07 | SafetyHold and Incident carry event and ticket with no same-event guard |
| services/api/ops/migrations/0004_carryover.py | yes | — | one open carryover per ticket |
| services/api/ops/migrations/0005_mfa_last_step.py | yes | — | nullable column, instant |
| services/api/ops/migrations/0006_operating_config.py | yes | — | ok |
| services/api/ops/migrations/0007_mfa_lock_session_epoch.py | yes | — | defaults are metadata-only on PG 18 |
| services/api/ops/migrations/0008_outage_and_reconciliation.py | yes | — | one open WhatsApp outage per org, plus CHECKs |
| services/api/ops/migrations/0009_settings_version.py | yes | — | ok |
| services/api/ops/migrations/0010_three_roles_and_staff_app.py | yes | — | `apps.get_model`, writes audit, real reverse; see section 3 |
| services/api/ops/migrations/0011_pilot_usability_plate_location.py | yes | B03-04, B03-05 | imports live app code inside RunPython; lock held across the backfill |
| services/api/ops/migrations/0012_valet_job_and_registration.py | yes | B03-03 | forward correct; reverse can fail |
| services/api/ops/migrations/0013_vehicle_catalogue.py | yes | B03-05, B03-06 | idempotent for its own tables; depends on an external file |

## 2. Findings

### B03-01: The append-only audit trigger does not cover TRUNCATE (high, security/integrity)
- **Evidence:** `core/migrations/0003_audit_append_only_trigger.py:11-13` creates `BEFORE UPDATE OR DELETE ... FOR
  EACH ROW`. No statement-level `BEFORE TRUNCATE` trigger exists in any migration. ADR-0003 #13
  (`docs/adr/0003-database-constraints-and-locking.md:22`) lists UPDATE/DELETE/TRUNCATE as blocked.
- **Scenario:** row-level triggers never fire on TRUNCATE. `TRUNCATE core_auditevent;` succeeds for the owner role; a
  bug, a script or a compromised application credential can wipe the audit trail.
- **Cost:** loses the evidence for custody and handover disputes.
- **Fix:** a new migration (do not edit 0003) with a `BEFORE TRUNCATE ... FOR EACH STATEMENT` trigger on the same
  function. Django's `TransactionTestCase` flush TRUNCATEs every table (tests/ops/test_concurrency.py,
  tests/recovery/*), so the function needs a test-only escape hatch, e.g. `current_setting('sallimha.allow_truncate',
  true) = 'on'` set only by a fixture. Pair with B03-02. (Same as B05-23.)
- **Confidence:** 90

### B03-02: The runtime role separation promised by ADR-0003 #13 exists nowhere in the repository (medium, security)
- **Evidence:** ADR-0003 lines 22 and 24 specify `sallimha_owner`, `sallimha_app`, `sallimha_readonly`, with
  UPDATE/DELETE/TRUNCATE revoked on the audit table. A grep for `REVOKE|GRANT|sallimha_app|sallimha_owner` matches only
  the ADR. Settings build one connection from one `DATABASE_URL`, so migrations and runtime share the owning role.
- **Scenario:** the owner can `ALTER TABLE ... DISABLE TRIGGER` or `DROP TRIGGER`; the application role can bypass
  the audit trigger (and TRUNCATE, B03-01).
- **Fix:** add the role setup (idempotent SQL or a documented ops script) and a separate migration connection, or
  record in an ADR that it is deferred. Do not claim it as enforced.
- **Confidence:** 80 that it is absent from the repository; whether production applies it elsewhere is unknown.

### B03-03: 0012 is not safely reversible once valets hold a registration and a job together (medium, ops/rollback)
- **Evidence:** `ops/migrations/0012_valet_job_and_registration.py:13-24` removes `one_live_task_per_staff` and adds
  the two new indexes. The reverse re-adds `UNIQUE(assignee) WHERE status IN (live)` over all types
  (`0001_operational_model.py:421-424`).
- **Scenario:** after release a valet legitimately holds one live INTAKE and one live RETRIEVAL task (ADR-0014);
  `migrate ops 0011` then fails with an IntegrityError building the index.
- **Fix:** do not edit history; document that 0012 is rollback-by-restore once live; optionally a pre-reverse check
  that names the conflicting valets.
- **Confidence:** 75

### B03-04: 0011's backfill imports live application code inside RunPython (medium, migration hygiene)
- **Evidence:** `ops/migrations/0011_pilot_usability_plate_location.py:8` imports `core.plate.search_key` (which
  imports `core.phone`); model access correctly uses `apps.get_model` (line 10).
- **Scenario:** if `core.plate`/`search_key` is renamed, moved or changes its normalisation, a fresh `migrate` fails
  or produces different keys than production got.
- **Fix:** for future migrations, vendor a frozen copy; for 0011, at most move the import under a "rows to backfill
  exist" check without changing what it does.
- **Confidence:** 80

### B03-05: Data backfills in 0011 and 0013 hold the ACCESS EXCLUSIVE lock on `ops_ticket` for their duration (low at pilot scale, performance)
- **Evidence:** 0011 adds about ten columns to `ops_ticket` (lines 22-71), a non-concurrent index on `plate_key` and two
  CHECKs (82-89), then a per-row UPDATE loop (11-12, 90), all in one transaction. 0013 adds three columns to
  `ops_ticket` (47-61) then loads 101 makes and 1,950 models (74).
- **Scenario:** seconds at pilot scale; minutes at 100k+ tickets, while every ticket request blocks.
- **Fix:** future backfills in a separate migration (or non-atomic, batched).
- **Confidence:** 70

### B03-06: 0013 reads a file at migrate time, and its reverse deletes every make (low, migration hygiene)
- **Evidence:** `ops/migrations/0013_vehicle_catalogue.py:9,16` reads `ops/data/vehicle_catalogue_2026_11.json`;
  `unload_catalogue` does `VehicleMake.objects.all().delete()` (25).
- **Scenario:** editing the dated file in place (ADR-0015 forbids it; nothing enforces it) makes fresh databases differ
  from production; a future admin-made make would be deleted by the reverse.
- **Fix:** record and assert the file's SHA-256, or restrict the reverse to the file's names; future catalogue
  migrations use `get_or_create`.
- **Confidence:** 65

### B03-07: Same-event composite foreign keys cover only `task` and `retrievalrequest` (medium, data integrity)
- **Evidence:** `0002_same_event_composite_fks.py:6-11` covers `ops_task` and `ops_retrievalrequest`. `SafetyHold`
  (`0003:63,65`), `Incident` (`0003:36,38`) and `Alert` (`0001:327-329`) hold both `event` and `ticket` unguarded.
  Also `Task.request` vs `Task.ticket` (`0001:172,227`), `Media.incident_id` as a plain integer (`0001:249`), and
  `Event.org` vs `Event.venue.org` (`0001:74,383`).
- **Scenario:** an application bug writing the wrong `event_id` for a hold or alert is accepted; event-scoped lists
  omit or misattribute it.
- **Fix:** composite `(event_id, ticket_id)` FKs for SafetyHold, Incident and Alert in new migrations; `(ticket_id,
  id)` for `Task.request`; decide on `Media.incident_id`.
- **Confidence:** 60

### B03-08: Enum values are not CHECK-constrained; invariant indexes key on literal status lists (low, integrity)
- **Evidence:** `one_live_job_per_staff` (`0012:19`), `one_live_task_per_ticket` (`0001:427`) and
  `one_open_request_per_ticket` (`0001:431`) list live states literally; Django `choices` create no CHECK. ADR-0003 #5
  phrases the request rule as `NOT IN (COMPLETED, WITHDRAWN)` (fails safe); the migration uses `IN (...)` (fails open).
- **Fix:** CHECK constraints on the status columns, or the `NOT IN` form for the request index.
- **Confidence:** 50

### B03-09: ADR-0003 text is stale against the migrations (low, documentation)
- **Evidence:** ADR-0003 #3 still names `one_live_task_per_staff` (superseded by ADR-0014); #9 says
  `UNIQUE (actor_id, key)` but the migration has `UNIQUE (scope, key)` (`0002:42`) with the actor in the scope string
  (`console/common.py:133`); #11 says PARKED "has location and hook" but the CHECK covers zone, time and parker only
  (`0001:415`).
- **Fix:** annotate the ADR table with the supersession and actual mechanisms; optionally assert in `idempotent()`
  that the scope starts with `staff:`.
- **Confidence:** 50

## 3. Verified correct
- **One open retrieval request per ticket:** partial unique `one_open_request_per_ticket` (`0001:431`).
- **One live job and one live registration per valet:** `one_live_job_per_staff` and `one_live_intake_per_staff`
  (`0012:17-24`); `Task.type` has exactly three values, so every live task falls in exactly one index; offers count
  (RESERVED and OFFERED are live); the swap is atomic and existing rows satisfy the new indexes; one live task per
  ticket remains (`0001:427`).
- **Key hooks:** `one_key_per_hook` on `(key_station, hook_number) WHERE released_at IS NULL`,
  `one_key_location_per_ticket`, `hook_number_positive` (`0001:437-448`).
- **Same-event FKs for task and request:** `DEFERRABLE INITIALLY IMMEDIATE` to `uniq_ticket_event_id`; both columns NOT
  NULL, so MATCH SIMPLE leaves no gap.
- **One open shift per person across events:** `one_open_shift_per_person` (`0001:389-392`).
- **Display number, binding revision, attempt generation, reconciliation, zone code:** unique as designed.
- **Idempotency and message dedupe:** `(scope,key)`; inbox `event_key`; `GuestMessage.provider_message_id`
  (`ops/0010:55`); status transitions unique on `(provider_message_id, status, provider_timestamp)`; outbox
  `dedupe_key` and `provider_message_id`; outbox recipient CHECK swapped atomically.
- **Audit trigger (partly):** raises on UPDATE and DELETE; clean reverse.
- **0010 role migration:** `apps.get_model`; depends on core 0007; one audit row per consolidated person with before,
  after and the ADR; working reverse limited to people still ADMIN whose audit row names a retired role; safe on a
  non-empty database.
- **Retired roles** appear only in migrations 0001 and 0010 within non-test `services/` code; the tests that mention
  them exercise the consolidation and its refusal.
- **0011 backfill model access:** `apps.get_model`, `.only().iterator()`; `noop` reverse is fine (columns dropped);
  the new CHECKs hold for existing rows.
- **0013 catalogue load:** `apps.get_model`; atomic with table creation; idempotent within its own tables; names within
  limits; tickets store make/model as text, so the reverse cannot orphan tickets.
- **History hygiene:** no migration edits history; linear dependency graph per app; core 0004→0005 preserved.
- **Lock/time exposure on pilot data:** metadata-only `AddField`s on PG 18; small-table indexes; no rewrites, except
  B03-05.
- **Drift:** the only raw SQL Django cannot see (audit function/trigger, two composite FKs) is created by the chain, so
  test databases include it.

**Counts:** critical 0, high 1, medium 4, low 4.
