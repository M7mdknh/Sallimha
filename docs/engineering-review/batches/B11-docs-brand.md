# B11 — documentation and brand (83 files)

- **Revision read:** started at `5955e3d`, resumed at `d0a4fd0`, last checked at `217c5c3` (HEAD at handback, 21 Nov).
  - None of the 83 batch files changed across those revisions: `git diff --stat 5955e3d..217c5c3 -- <batch files>`
    is empty, and the working tree has no edits to them.
  - Code line numbers below are from `git show d0a4fd0:<path>`.
  - Between `d0a4fd0` and `217c5c3`, `sallimha/settings.py` gained one line at 276, so cited lines from 276 on are
    +1. `apps/web/src/strings.ts` gained 12 lines, so its English lines are +8 to +10 (for example "Message delivery"
    is now :783). The other cited code lines are unchanged.
  - The `217c5c3` retention change is covered by B11-26.
- **Read first:** CLAUDE.md, docs/engineering-review/README.md and progress.md (including the 20 Nov "stopped at the
  usage limit" entry), ADR-0011 to ADR-0015.
- **Method:**
  - Every batch file was read in full.
  - Each operational claim was checked against the code with grep/read: Dockerfile, settings,
    management commands, health views, worker, outbox and inbox, dispatch, outage, live actions, console routes and
    the UI strings.
  - For SVG and JSON files I checked validity and consistency, not prose:
    - all 8 SVGs parse as XML; they contain no `<text>`, script or `href`, and use only #251B35, #C6A15B and #FFFFFF;
    - the 13 colours in DESIGN.md, tokens.json and tokens.css are identical;
    - all 12 contrast ratios were recomputed with the WCAG formula, with 0 mismatches.
  - Every relative Markdown link in the batch was checked (one broken link), as was every backticked test path and
    `file::test` citation (one stale).
  - One library fact (`uv run` syncs the `dev` group by default) comes from the uv documentation via Context7.
- **Not done:** nothing was executed. Read-only on project files. Evidence files and superpowers plans are treated as
  dated historical records and are flagged only for a false current-status claim. None was found.

## 1. Per-file table
| path | reviewed | findings | assessment |
|---|---|---|---|
| .impeccable/surfaces/apps-web-src-app-tsx.md | yes | — | Impeccable direction contract for the console; consistent with DESIGN.md (attention first, no routine dispatch). Mentions the dev simulator in scope; it now lives in `apps/web/src/dev` and is only in development builds — harmless |
| CLAUDE.md | yes | — | Matches ADR-0014/0015 and the code: open list, two jobs (`ops/models/work.py:48,52`), no code (`handover.py:154-155`), holds block |
| DESIGN.md | yes | B11-19 | Brand values identical to tokens.json/tokens.css; contrast claims consistent with the report; console hierarchy still names Manager/Super admin |
| PRODUCT.md | yes | B11-10 | Entirely pre-ADR-0011 (valets in WhatsApp, five roles, collection code, automatic assignment) |
| README.md | yes | B11-15 | Walkthrough labels all exist in `strings.ts`/`strings.app.ts`; demo builds with dev tools (`scripts/demo.sh:10`); a few stale lines |
| brand/assets/README.md | yes | — | Consistent with DESIGN.md and the SVGs |
| brand/assets/logo-ar.svg | yes | — | Valid XML, viewBox 0 0 600 180, outlined paths, plum/gold only |
| brand/assets/logo-bilingual-reversed.svg | yes | — | Valid; white/gold for dark backgrounds as documented |
| brand/assets/logo-bilingual.svg | yes | — | Valid; plum/gold |
| brand/assets/logo-en.svg | yes | — | Valid; plum/gold; label nit deferred by ADR-0005 C10 |
| brand/assets/mark-mono.svg | yes | — | Valid; plum only |
| brand/assets/mark-on-plum.svg | yes | — | Valid; plum square, white/gold strokes; used as the app icon (`apps/web/index.html:7`) |
| brand/assets/mark-white.svg | yes | — | Valid; white only |
| brand/assets/mark.svg | yes | — | Valid; plum/gold |
| brand/contrast-report.json | yes | — | All 12 ratios recomputed from tokens.json: identical to 2 dp; AA flags correct (gold/white 2.43 and control-border/white 4.09 correctly false for text) |
| brand/fonts/LICENSE-Noto.txt | yes | — | OFL-1.1 notice for the four bundled TTFs, which are present and referenced by tokens.css |
| brand/tokens.css | yes | — | 13 colours identical to tokens.json; v1.0.1 cross-script stacks as ADR-0005 C9; loaded by `apps/web/index.html:8` |
| brand/tokens.json | yes | — | Source of truth; consistent |
| docs/01_Final_Approach.md | yes | B11-06 | §5/§6 carry ADR-0014 banners, but the top banner says automatic dispatch and verified handover are unchanged |
| docs/02_Roles_and_State_Model.md | yes | B11-07 | Availability, plate and cancellation rules contradict ADR-0014/0015 and its own line 106 |
| docs/03_Dispatch_and_Reliability.md | yes | — | Banners correct (ADR-0011/0012/0014); timing table matches `dispatch.py:35-45` |
| docs/04_WhatsApp_and_Messages.md | yes | B11-16 | Message copy matches `messaging/catalogue.py:9-40`; banner still lists "code" |
| docs/05_Architecture_and_Deployment.md | yes | B11-17 | Proposal document without any banner; names `verify_collection`, `offer_task`, manager/super-admin |
| docs/06_Test_and_Release_Plan.md | yes | B11-18 | AT-81–AT-90 added; AT-37, AT-62 and AT-76 not annotated |
| docs/07_Decisions_and_Sources.md | yes | B11-09 | Approvals section correct; "Proposed defaults" table contradicts the ADR-0014 section above it |
| docs/08_Repository_Inspection.md | yes | — | Historical (15 Nov inspection); its note that `Claude_Kickoff.md` is absent is still true |
| docs/09_Traceability_Matrix.md | yes | B11-08 | Not amended for ADR-0013–0015; one cited test no longer exists |
| docs/10_Build_Plan.md | yes | — | Historical plan approved 15 Nov (five-role console, code); no current-status claim |
| docs/11_WhatsApp_Platform_Verification.md | yes | — | Historical Phase 0 spike (15 Nov); items 5, 9 and 10 about code/offer templates are for the retired flow |
| docs/PROGRESS.md | yes | B11-24 | Log ends 19 Nov; the newest entry says "uncommitted" (now committed); no pointer to the review ledger |
| docs/SYSTEM_OVERVIEW.md | yes | B11-02, B11-05 | Screens and routes correct; dispatch, state diagram, relay and valet-scope lines predate ADR-0014 |
| docs/adr/0001-stack-and-versions.md | yes | — | Stack and versions consistent with `pyproject.toml` (Django 6.1.3, DRF 3.18.3) and compose/CI `postgres:18` |
| docs/adr/0002-worker-and-persistent-jobs.md | yes | B11-14 | Lease recovery, scheduled maintenance and reconciliation-scan claims do not match the worker |
| docs/adr/0003-database-constraints-and-locking.md | yes | B11-14 | Row 3 (one live task) superseded by ADR-0014 without a pointer |
| docs/adr/0004-deployment-topology.md | yes | — | Consistent with the Dockerfile and `/healthz`/`/readyz` |
| docs/adr/0005-specification-conflict-resolutions.md | yes | — | Historical; C3 retired by ADR-0013, which says so |
| docs/adr/0006-valet-whatsapp-interaction-contract.md | yes | — | Carries its supersession banner |
| docs/adr/0007-relocation-custody.md | yes | — | Rules still hold (`relocation.py:133,156,199`); valet WhatsApp messages retired by ADR-0011 |
| docs/adr/0008-outage-relay-and-reconciliation.md | yes | — | Carries the ADR-0011 amendment; 24 h / 30 day limits as coded |
| docs/adr/0009-key-rotation.md | yes | — | Variable names match `settings.py:125,140-142`; `rotate_keys --apply/--verify` as coded |
| docs/adr/0010-transport-outage-recovery.md | yes | — | 6 h window (`settings.py:339`) and 5 min cap (`outbox.py:135-136`) as coded |
| docs/adr/0011-staff-app-and-three-roles.md | yes | B11-14 | Has its ADR-0012 note; no ADR-0013/0014 note for "one live task", "code" and valet scope |
| docs/adr/0012-admin-access-and-offer-acknowledgement.md | yes | — | Matches `admin_access.py` and `staffdir.py:34,301` (8-digit code, 72 h, interactive-only) |
| docs/adr/0013-pilot-usability-intake-location-dashboards.md | yes | B11-14 | No pointer to ADR-0014 (valet correction) or ADR-0015 (floor, no-plate) |
| docs/adr/0014-valet-choice-corrections-handover.md | yes | — | Matches code: `dispatch.py:125-129,158-160,231-262`, `handover.py:154-155`, `intake.py:492-499` |
| docs/adr/0015-intake-fields-zones-car-catalogue.md | yes | — | Matches code: `intake.py:173` (`plate_required`), zones endpoint `console/urls.py:77`, catalogue migration 0013 |
| docs/decisions-needed.md | yes | B11-22 | Mostly current; three small stale facts |
| docs/evidence/gate-2.md | yes | — | Historical (build `54c4aba`); no false current status |
| docs/evidence/gate-3.md | yes | — | Historical, with its own supersession note |
| docs/evidence/pre-staging-2026-11-17.md | yes | — | Historical; NOT RUN items labelled |
| docs/evidence/review-2026-11-16.md | yes | — | Historical |
| docs/evidence/review-2026-11-19.md | yes | — | Historical; "uncommitted" was true at the time (committed as `6914146`) |
| docs/evidence/security-findings-2026-11-19.md | yes | — | Historical; consistent with `retrieval.py:119,129` |
| docs/evidence/staff-app-2026-11-17.md | yes | — | Historical (six-step registration, code) as of 17 Nov |
| docs/evidence/usability-2026-11-18.md | yes | — | Historical; `before-2026-11-18/` link target exists |
| docs/evidence/valet-choice-2026-11-18.md | yes | — | Historical; CI NOT RUN stated honestly |
| docs/runbooks/README.md | yes | B11-22 | Index correct (14 runbooks); says "as built on `build/phase-0-2`" |
| docs/runbooks/account-compromise.md | yes | — | Verified: `deactivate` ends sessions and raises `custody_exception` (`staffdir.py:196-218`); for a deactivated valet, relayed ready and parked have no `enabled` check (`handover.py:176-189`, `outage.py:301-313`), and neither does `acknowledge_custody` (`custody.py:74`); relayed accept is refused (`dispatch.py:453`), as intended |
| docs/runbooks/admin-access.md | yes | B11-03 | Arguments, 8-digit code, 72 h, interactive-only refusal, Team-row text all correct; `uv run` prefix is not |
| docs/runbooks/backup-restore.md | yes | B11-01, B11-04 | Order stops the worker before `deploy_check`; "handle them in Operations" |
| docs/runbooks/dead-letter-replay.md | yes | B11-04, B11-26 | Inbox section correct (≈13 min, `inbox_dead` flags); the outbox list is in Settings, not Operations |
| docs/runbooks/identity-dispute.md | yes | — | Labels exist ("Request from an unbound number", holds, assisted request/handover); ADR-0014 note correct |
| docs/runbooks/invalid-phone-correction.md | yes | — | Labels exist; ADR-0013/0014 behaviour as coded |
| docs/runbooks/migration-failure.md | yes | B11-03 | `uv run` prefix; 503 `service_unavailable` as coded (`core/middleware.py:43`) |
| docs/runbooks/missing-key-or-car.md | yes | — | Labels exist ("Relocate car", holds, incidents) |
| docs/runbooks/retention-deletion.md | yes | B11-26 | "Data retention", "Eligible for deletion now", "Apply retention now" exist (Settings → Timings and wording) |
| docs/runbooks/rollback.md | yes | B11-04, B11-23 | Omits the `ops 0012` exception; "Operations" for failed messages |
| docs/runbooks/secret-rotation.md | yes | B11-21 | Variable names and the 12 h session are correct; single `DATABASE_URL`; "simulated send on staging" |
| docs/runbooks/stuck-accepted-task.md | yes | — | Alert and action labels exist; `custody_transfer` only on an accepted task (`live.py:146-148`) |
| docs/runbooks/unclaimed-custody.md | yes | — | Carryover is an admin tab in Operations (`pages/Ops.tsx:18`); labels exist |
| docs/runbooks/whatsapp-outage.md | yes | B11-02, B11-12 | §2 relayed acceptance assumes automatic offers; §1 mentions codes and offers |
| docs/staging-inputs.md | yes | B11-03, B11-20 | `bootstrap_site` row correct; `uv run`, single DB URL and small citation errors |
| docs/staging/google-maps.md | yes | — | `/api/maps/config` and `/api/venues/<id>/map-centre` exist (`console/urls.py:23,76`); labels exist; referrer test file exists |
| docs/staging/hosting-options.md | yes | — | Dated proposal (16 Nov); prices not re-verified here; no status claim |
| docs/staging/real-device-checklist.md | yes | — | ADR-0014/0015 items current; "another valet has taken it" paraphrases the actual "Another valet took it, or it is no longer waiting" |
| docs/staging/whatsapp-onboarding.md | yes | B11-11, B11-25 | Section C equals `TEMPLATE_PARAMS` (enforced by `tests/messaging/test_catalogue_contract.py:53-74`); A9 journey and A7 note predate ADR-0014 |
| docs/superpowers/plans/2026-11-15-phases-0-2.md | yes | — | Historical plan (15 s heartbeat, five roles, code): not a current claim |
| docs/superpowers/plans/2026-11-16-outage-fixes-and-staging-setup.md | yes | — | Historical |
| docs/superpowers/plans/2026-11-16-review-and-staging-prep.md | yes | — | Historical |
| docs/superpowers/plans/2026-11-18-pilot-usability.md | yes | — | Historical ledger |
| docs/superpowers/plans/2026-11-18-valet-choice.md | yes | — | Historical ledger |
| docs/superpowers/plans/2026-11-19-intake-fields-zones-catalogue.md | yes | — | Historical ledger |
| docs/PRODUCTION_SETUP.md | yes | B11-01, B11-04, B11-13 | Commands, flags, paths and verified-locally claims match code and the ledger, except the deploy_check/worker order, one location and one link |

## 2. Findings

### B11-01: The documented release order runs `deploy_check` before any worker exists, so the first deployment and a restore fail the gate (high, accuracy / operability)
- **Evidence (docs):**
  - `docs/PRODUCTION_SETUP.md:21` defines the release job as
    `python manage.py migrate --noinput && python manage.py deploy_check`, run "before each rollout".
  - `docs/PRODUCTION_SETUP.md:118-120` (§8.3–8.4): "Release job: `migrate`, then `roles.sql` again, then
    `deploy_check` … 4. Start web and worker."
  - `docs/runbooks/backup-restore.md:17-21`: step 1 stops the worker, step 3 runs `deploy_check`, step 4 starts the
    worker.
  - `docs/SYSTEM_OVERVIEW.md:161` gives the same "release job (`migrate` + `deploy_check`)".
- **Evidence (code):**
  - `core/management/commands/deploy_check.py:79-83`: the worker check is `PASS` only when `worker_status()` is
    `"ok"`, otherwise `FAIL`.
  - `deploy_check.py:30`: any `FAIL` stops the gate; `--allow-blocked` does not bypass it.
  - `core/views_health.py:31-34`: there is no heartbeat row on a fresh database (`"missing"`), and the heartbeat is
    `"stale"` 60 s after the worker stops (`settings.py:335`). No migration creates a heartbeat row.
  - The project's own rehearsal starts the worker before the gate: `scripts/smoke-image.sh:20-21,38`.
  - `tests/staging/test_deploy_check.py:52-59` asserts "FAIL worker" even with `--allow-blocked`.
  - Out of batch, the same order appears in the `Dockerfile:4` comment and `infra/staging/README.md:9`.
- **Cost:**
  - The technical owner doing the first production install, following §8 step by step, gets
    `deploy_check did not pass … FAIL worker: heartbeat missing` before anything is running.
  - A restore following the runbook fails at step 3 in the same way.
  - The workarounds (skip the gate, or start the worker first) are not written down. In the middle of a restore an
    operator may simply skip the gate, which is the opposite of what the gate is for.
- **Fix:**
  - **PRODUCTION_SETUP §1 table, release-job row:** Command: "`python manage.py migrate --noinput` (owner role).
    Then, once a worker is running (fresh heartbeat), `python manage.py deploy_check` before traffic is routed (it
    FAILs while no worker heartbeat is fresh)."
  - Only the first deployment and a restore are affected. §9.2 (every release) works as written, because the previous
    release's worker is still beating while the release job runs.
  - **§8 steps 3–4:** "3. Release job: `migrate`, then `roles.sql` again. 4. Start the worker, and web without
    routing traffic to it. 5. `deploy_check` (staging may use `--allow-blocked` while WhatsApp is missing;
    production never does). Route traffic only when it passes." Renumber the rest.
  - **backup-restore.md steps 3–4:** "3. Point `DATABASE_URL` at the restored instance and run
    `python manage.py migrate --check` (must report nothing to apply). 4. Start the worker, then run
    `python manage.py deploy_check`; start the web service only when it passes."
  - **SYSTEM_OVERVIEW.md:161:** "release job (`migrate`; `deploy_check` once the worker runs)".
- **Confidence:** 90.

### B11-02: The device-not-working runbook tells supervisors the system chooses the valet; in the app nothing is offered until the supervisor hands the request over (high, accuracy / ADR-0014)
- **Evidence (docs):**
  - `docs/runbooks/whatsapp-outage.md:28-30`: "**Record the valet's acceptance** (the system still chose the valet —
    never pick someone else)".
  - `docs/SYSTEM_OVERVIEW.md:123-124`: "records what the valet reports in person or by radio; the system still chooses
    the valet."
- **Evidence (code):**
  - `ops/services/dispatch.py:125-129` and `158-160`: `dispatch_event` and `dispatch_all` return nothing when
    `staff_app()`, so there are no automatic offers.
  - `console/live.py:186-188`: `relay_accept` is offered only when the valet's live task is `OFFERED`.
  - `ops/services/outage.py:140-141`: "The valet the task was offered to (in the app, by a supervisor's hand-over)".
  - The hand-over itself is `dispatch.offer_request_to` (`dispatch.py:231-262`), labelled "Hand to a valet"
    (`strings.app.ts:659`). It accepts a valet whose device is marked not working, because `shifts.is_available`
    (`shifts.py:175-185`) does not look at `assisted_since`.
  - ADR-0014 decision 5 says "the supervisor now chooses when handing over".
  - README.md:88-89 already says it correctly.
- **Cost:** A supervisor whose valet's phone died waits for a system-chosen offer that never comes. The waiting car
  turns late, then very late, and the runbook explicitly forbids the only action that works ("never pick someone
  else").
- **Fix:**
  - **whatsapp-outage.md §2 step 2:** "On that valet's ticket the primary action becomes the record you need, each
    asking how you confirmed it (in person / radio). For a car to bring back, nothing is offered automatically in
    the app (ADR-0014): first use **Hand to a valet** and choose that valet, then **Record the valet's acceptance**
    within the offer's limit (60 s by default; otherwise hand it again). The other records are **Record car ready**,
    **Record custody received**, **Add intake photo** and **Record parked for the valet**."
  - Why the time limit: `dispatch.accept_relayed` (`dispatch.py:441-459`) uses `min(offer_deadline,
    hard_deadline)`. An offer that was never shown on a device has only the hard deadline set by `_offer`
    (`dispatch.py:100`), so a relayed acceptance works until the hard limit and is `stale` after it.
  - Out of batch: the `accept_relayed` docstring (`dispatch.py:442-443`) still says "the supervisor never chooses the
    valet".
  - **SYSTEM_OVERVIEW.md:123-124:** "…records what the valet reports in person or by radio. For a waiting request
    the supervisor first hands it to that valet (ADR-0014). Cleared when the device works again."
- **Confidence:** 90.

### B11-03: `uv run python manage.py …` is the documented way to run admin access and migrations on the server; in the production image it would try to install the dev tools and fail (high, operability; inferred, not executed)
- **Evidence (docs):**
  - `docs/runbooks/admin-access.md:28` and `:54`: `uv run python manage.py admin_access …`, to be run via
    `docker exec -it` "into the container" (line 31).
  - `docs/staging-inputs.md:48`: "`uv run python manage.py admin_access …`".
  - `docs/runbooks/migration-failure.md:6`: `uv run python manage.py migrate --noinput`.
  - By contrast, `docs/PRODUCTION_SETUP.md:21,123-127` uses plain `python manage.py`.
- **Evidence (code):**
  - `Dockerfile:21-26`: the venv is `/opt/venv`, built as root by `uv sync --frozen --no-dev --no-install-project`.
  - `Dockerfile:29-30`: only `/app` is chowned, and the image runs as `USER sallimha`.
  - `services/api/pyproject.toml:19-26` defines a `dev` dependency group (moto, pytest, pytest-django, ruff, vulture).
  - uv documentation (Context7, `/astral-sh/uv`, "Default groups"): "By default, uv includes the `dev` dependency
    group in the environment (e.g., during `uv run` or `uv sync`)". Nothing in the image sets `UV_NO_SYNC` or
    `UV_NO_DEV`.
  - So `uv run` as `sallimha` would try to install the dev group into the root-owned `/opt/venv` (and fetch it over
    the network). I did not execute this; it is inferred from the Dockerfile and uv's documented default.
- **Cost:**
  - The technical owner restoring a locked-out admin, the only recovery path for admins (ADR-0012), gets a
    permission or network error during an incident.
  - A release engineer copying the migration policy line does the same.
- **Fix:**
  - **admin-access.md:28 and :54, staging-inputs.md:48, migration-failure.md:6:** replace `uv run python manage.py`
    with `python manage.py`.
  - **admin-access.md, after step 3's command:** add "In the container the application's environment is already on
    the PATH; do not prefix `uv run` (it would try to install the development tools). Locally:
    `cd services/api && SALLIMHA_ENV=local uv run python manage.py …`."
- **Confidence:** 70.

### B11-04: Runbooks send admins to Operations to replay failed messages; the list and its Send again button are in Settings → Advanced → Message delivery (medium, accuracy)
- **Evidence (docs):**
  - `docs/runbooks/dead-letter-replay.md:7` ("**Operations** lists rows marked **Not delivered** …").
  - `dead-letter-replay.md:11` ("1. Open **Operations**. Each row shows … recipient (staff name or "guest")").
  - `dead-letter-replay.md:28` ("**Request for the customer**", a label that does not exist).
  - `docs/runbooks/backup-restore.md:22` ("handle them in **Operations**").
  - `docs/runbooks/rollback.md:10` ("Review **Operations** for messages that failed").
  - `docs/PRODUCTION_SETUP.md:162` ("handle them in Operations"). This contradicts the same file's line 172
    ("Message delivery list in Settings") and `whatsapp-outage.md:9`, which are correct.
- **Evidence (code):**
  - `apps/web/src/Console.tsx:39`: `"/settings/delivery": adminOnly(() => <Operations …/>)`.
    `pages/Operations.tsx` is the Message delivery page, despite its name.
  - `pages/SettingsTabs.tsx:16` puts it under Advanced, and `strings.ts:779` titles it "Message delivery".
  - The Operations screen shows only a count in the opening check (`pages/Live.tsx:14`).
  - The assisted request label is "Supervisor-assisted request" (`strings.app.ts:655`).
- **Cost:**
  - An admin replaying a dead customer ticket or handling "delivery unknown" after a restore looks in Operations,
    finds a count and no rows or buttons.
  - A supervisor told to use "Request for the customer" finds no such action.
- **Fix:**
  - **dead-letter-replay.md:7:** "**Settings → Advanced → Message delivery** (admins) lists rows marked …"
  - **dead-letter-replay.md:11:** "1. Open **Settings → Advanced → Message delivery**. Each row shows the message
    type, ticket, recipient ("guest") and the failure class."
  - **dead-letter-replay.md:28:** "**Supervisor-assisted request**".
  - **backup-restore.md:22 and PRODUCTION_SETUP.md:162:** "handle them in **Settings → Advanced → Message
    delivery**, never by bulk resend".
  - **rollback.md:10:** "Review **Settings → Advanced → Message delivery** for messages that failed during the bad
    release."
- **Confidence:** 90.

### B11-05: SYSTEM_OVERVIEW still describes system dispatch, code handover and valet scope from before ADR-0014 (medium, accuracy)
- **Evidence (docs), `docs/SYSTEM_OVERVIEW.md`:**
  - **:4** "Reflects … after ADR-0011".
  - **:13** the supervisor never uses "Routine dispatch (the system chooses who retrieves a car)".
  - **:23** worker "dispatch".
  - **:36** a three-cell row in a two-column table (cosmetic).
  - **:55** "(revokes the old link and code)".
  - **:58** "(customer without phone or code)".
  - **:102** `PARKED --> RETRIEVING: valet accepts offer`.
  - **:104** `READY --> DELIVERED: code verified + handover`.
  - **:124** (see B11-02).
  - **:154** "valets reach only their own live task and its ticket".
- **Evidence (code):**
  - `dispatch.py:125-129,158-160`: no automatic offers.
  - `dispatch.take_request` (`dispatch.py:182-229`) is the open-list take.
  - `handover.py:154-155`: delivered with `verification="ticket_shown"`.
  - `console/valet.py:181-193` and its `_requests` (around 140-145) give every valet on shift the plate,
    description, place, key hook and wait of every waiting request.
- **Cost:**
  - New staff, reviewers and the security owner read this as the one-page truth: README.md:10 points to it.
  - They would believe the system assigns cars and checks a code.
  - They would also under-estimate what a valet account can see.
- **Fix:**
  - **:4** "…after ADR-0011 to ADR-0015".
  - **:13** "Routine dispatch (valets take waiting requests from the open list; a supervisor only hands over a
    request nobody took)".
  - **:23** "Worker process<br/>timers, alerts, messages".
  - **:36** delete the stray "Valet |" cell.
  - **:55** "(revokes the old link)".
  - **:58** "(customer without their phone or ticket message)".
  - **:102** "PARKED --> RETRIEVING: valet takes it from the open list (or accepts a supervisor's hand-over)".
  - **:104** "READY --> DELIVERED: ticket and plate compared + handover (or supervisor-assisted)".
  - **:154** "valets reach their own shift, jobs and tickets, plus their operation's open list (plate, description,
    place, key hook, wait; never the customer's number)".
- **Confidence:** 90.

### B11-06: docs/01's opening banner says automatic dispatch and verified handover are unchanged (medium, accuracy)
- **Evidence (docs):**
  - `docs/01_Final_Approach.md:3`: "the operating process itself (intake, parking, request, automatic dispatch,
    verified handover, custody, holds, incidents) is unchanged".
  - `:17`: "verify entered number and receipt".
  - `:22`: "dispatch when capacity becomes available".
  - `:42`: after the superseded paragraph, the sentences "Only that staff confirmation sets the contact to
    CONFIRMED_IN_PERSON … A "not received" answer or no answer leaves the visible contact exception …" remain, but
    the confirmation they refer to is struck out.
  - `:53`: "so retrieval priority points to the person who actually parked".
- **Evidence (code):** `dispatch.py:125-129` (no automatic dispatch in the app); `handover.py:154-155` (no code);
  ADR-0013 decision 1 (no receipt question).
- **Cost:** CLAUDE.md makes docs/01 the second document to read. A reader meets a banner that contradicts the
  section banners in §5 and §6, and the CLAUDE.md conflict rule ("identify and resolve the conflict before
  implementing") is triggered on every read.
- **Fix:**
  - **:3** "…the operating process (intake, parking, request, custody, holds, incidents) is unchanged except where
    ADR-0013 (no receipt question), ADR-0014 (open list instead of automatic dispatch; no collection code; one job
    plus one registration per valet) and ADR-0015 (no floor; a plate is always entered) amend it."
  - **:17** "Ask for the guest's phone during registration; read the formatted number back before sending
    (ADR-0013: no receipt question)".
  - **:22** "Queue fairly; every free valet sees the open list (ADR-0014)".
  - **:42** prefix the trailing sentences with "(Retired check:)".
  - **:53** "so the "you parked it" mark points to the person who actually parked".
- **Confidence:** 85.

### B11-07: docs/02 contradicts ADR-0014/0015 (and itself) on capacity, plate kinds, floor and who may cancel (medium, accuracy)
- **Evidence (docs):**
  - `docs/02_Roles_and_State_Model.md:55`: "no current live task/reservation … A valet is busy during parking".
  - `:57`: "Intake reservation and retrieval reservation must contend on the same staff capacity constraint". This
    contradicts the same document's `:106`.
  - `:63`: "OTHER (as typed) or NONE (description and reason required) … floor and a short description".
  - `:76`: the intake valet may cancel only "before the ticket was sent".
- **Evidence (code):**
  - `ops/models/work.py:48,52` define two constraints, `one_live_job_per_staff` and `one_live_intake_per_staff`.
  - `shifts.py:175-185`: availability looks only at `holds_job`.
  - `intake.py:173` refuses with `plate_required`.
  - `apps/web/src/valet/Location.tsx:97`: "no floor since ADR-0015".
  - `intake.py:492-499`: the registering valet may cancel until Start parking, "even after the ticket was sent".
- **Cost:** This is the state-model reference. An implementer or test writer following `:57` or `:63` would
  reintroduce a shared capacity constraint or a no-plate path that the user explicitly removed.
- **Fix:**
  - **:55** "Derived available (for a car to bring back or move) = enabled + active event shift + available
    preference + no live retrieval or relocation task (offers count). A registration does not make a valet busy for
    a car to bring back, and vice versa (ADR-0014)."
  - **:57** "In the staff app intake and retrieval/relocation use separate per-valet constraints (one of each); the
    retired WhatsApp flow kept one shared capacity."
  - **:63** "Plate kind SAUDI or OTHER; NONE is refused for new entries (`plate_required`, ADR-0015) and remains
    only on older tickets … Place: zone and spot (required), a short description (no floor since ADR-0015; older
    places still show it) …"
  - **:76** "…supervisor+ actor (or the registering valet before Start parking, even after the ticket was sent —
    ADR-0014 Start over)…"
- **Confidence:** 90.

### B11-08: The traceability matrix was not amended for ADR-0013 to ADR-0015, and one cited test no longer exists (medium, accuracy / traceability)
- **Evidence (docs), `docs/09_Traceability_Matrix.md`:**
  - **:3** amendments are listed for ADR-0011/0012 only.
  - Rows not marked superseded, although later rows (R-95–R-102) replace them:
    - **:62-63, :66** R-22/R-23/R-26: affinity, longest-idle, cooldown;
    - **:78-79** R-33/R-34: "guest receives the ready message and code", six-digit code;
    - **:83** R-38: phone correction after send only by a supervisor;
    - **:135** R-75: "Register car in six steps";
    - **:153** R-89: "explicit missing-plate path";
    - **:155** R-91: "floor and description".
  - **:159-166** R-95–R-102 have 6 cells under an 8-column header (no Layer/Phase/WA).
  - **:240** the coverage check stops at AT-80.
  - **:214** cites `test_valet_api.py::test_unseen_offer_expires_at_the_hard_limit_and_is_reassigned`.
- **Evidence (code):**
  - That test was removed in `225a1ad`. Its replacement is
    `tests/app/test_valet_api.py:183 test_an_unseen_handed_offer_lapses_at_the_hard_limit_and_returns_to_the_list`.
  - The behaviour cited above: `dispatch.py:125-129`, `handover.py:154-155`, `retrieval.py:129`
    (`correct_phone_while_registering`), `intake.py:173`, `Location.tsx:97`.
- **Cost:** CLAUDE.md requires a traceability matrix. A gate reviewer using it would test the code at handover and
  the missing-plate path, and would find a dead evidence link for AT-62.
- **Fix:**
  - **:3** append "; amended 2026-11-18/19 for ADR-0013, ADR-0014 and ADR-0015 (R-87–R-102, AT-73–AT-90)".
  - Add to the requirement cell of:
    - R-22, R-23 and R-26: "— retired flow only; app: R-97, R-98 (ADR-0014)";
    - R-33 and R-34: "— retired flow only; app: R-99";
    - R-38: "— after Start parking; before it the registering valet corrects (R-95)";
    - R-75: "— three stages since ADR-0013";
    - R-89: "— missing-plate path removed (R-100)";
    - R-91: "— floor removed (R-100)".
  - Fill R-95–R-102 with Layer `I E`, Phase `P`, WA `—` (R-99: `mock`).
  - **:240** add "AT-81…AT-90 map to R-95…R-102".
  - **:214** use
    `test_valet_api.py::test_an_unseen_handed_offer_lapses_at_the_hard_limit_and_returns_to_the_list`.
- **Confidence:** 90.

### B11-09: docs/07's "Proposed defaults" table still lists affinity dispatch, the six-digit code and shared capacity as the defaults (medium, accuracy)
- **Evidence (docs):** `docs/07_Decisions_and_Sources.md`:
  - **:55** "Dispatch | … original-valet affinity then longest-idle fallback";
  - **:56** "Phone correction | Supervisor verification after a ticket has already been sent";
  - **:57** "Require plate/usable identifier or reasoned exception";
  - **:59** "Handover code | Six digits …";
  - **:60** "Busy definition | Intake and offered/accepted retrieval … consume capacity".

  The same file's `:15-34` records ADR-0014/0015 replacing each of these.
- **Evidence (code):** `dispatch.py:125-129`; `retrieval.py:129`; `intake.py:173`; `handover.py:154-155`;
  `ops/models/work.py:48,52`.
- **Cost:** CLAUDE.md lists this as the decisions reference. A reader comparing "approved" with "proposed" sees the
  removed behaviour still presented as the current proposed default.
- **Fix:**
  - **Dispatch:** "Staff app: open list, oldest first, first take wins; the supervisor hands untaken requests
    (ADR-0014). Retired flow: affinity then longest-idle".
  - **Phone correction:** "Registering valet before Start parking; supervisor after (ADR-0014)".
  - **Vehicle identity:** "Plate always entered; make from the catalogue or typed (ADR-0015)".
  - **Handover code:** "Retired flow only; the staff app compares ticket and plate (ADR-0014)".
  - **Busy definition:** "Per valet one car to bring back or move plus one registration (ADR-0014)".
- **Confidence:** 90.

### B11-10: PRODUCT.md (the Impeccable product context) describes the pre-ADR-0011 product (medium, accuracy)
- **Evidence (docs):** `PRODUCT.md`:
  - **:12** valets "use **WhatsApp only**; they have no console access";
  - **:14** Managers and Super admins;
  - **:15** guests "collect it with a code";
  - **:18** "automatic, fair assignment";
  - **:21** "the valet who parked the car is preferred … handover requires a ticket-bound collection code";
  - **:27** "WhatsApp is the staff and guest channel";
  - **:31** exception list;
  - **:47** principle 4 "routine flow is automatic".
- **Evidence (code):** `ops/models/staff.py:5-10` defines Role as VALET/SUPERVISOR/ADMIN; the valet app is
  `apps/web/src/valet/*`; see also `dispatch.py:125-129` and `handover.py:154-155`.
- **Cost:** Impeccable reads PRODUCT.md as ground truth for UI work. Design passes would optimise for a WhatsApp-only
  valet, a code step and five roles.
- **Fix:**
  - **:12** "**Valets** … use the staff web app on their phone (My work, Register car); customers alone use
    WhatsApp (ADR-0011)."
  - **:14** "**Admins** set up operations and teams, review reports, close incidents, configure timings, wording,
    retention and restricted exports, and see the WhatsApp status."
  - **:15** "…and collect it from a valet who compares the ticket number and plate with their WhatsApp ticket
    (ADR-0014)."
  - **:18** "…with waiting requests on one open list that valets choose from…"
  - **:21** "…oldest request first on an open list; the first valet to take it wins; the parker's car is marked, not
    prioritised; an accepted job is never silently moved; handover compares the ticket and plate, and a safety hold
    blocks it."
  - **:27** "WhatsApp is the guest channel; staff use the web app."
  - **:47** "Exceptions are the supervisor's work; valets choose routine work from the open list."
- **Confidence:** 90.

### B11-11: The staging journey A9 (referenced by PRODUCTION_SETUP §6.6) still runs offer → accept → code (medium, accuracy)
- **Evidence (docs):**
  - `docs/staging/whatsapp-onboarding.md:19`: "request → offer in the valet app → accept → ready → code → verified
    handover".
  - `:17`: "The code message (`guest_ready`) may be categorised as authentication by Meta — verify".
  - `docs/PRODUCTION_SETUP.md:107,191` make A9 the go-live journey.
- **Evidence (code):** `dispatch.py:125-129` (no offers); `handover.py:154-155` (no code); `guest.car_ready`
  (`catalogue.py:33-36`, `TEMPLATE_PARAMS:256`); and `guest.ready` is for the retired flow only (onboarding :45).
- **Cost:** The Gate 4 testers on real handsets would wait for an offer and a code that the app never produces, and
  could record FAILs, or a PASS against a script that does not match the product. A7 also asks the owner to chase
  Meta categorisation for a template that is not submitted.
- **Fix:**
  - **:19** "valet app intake → customer's WhatsApp ticket → parking → request → open list in the valet app → **I'll
    bring it** → **Car ready** (`guest_car_ready`) → ticket and plate compared → **Delivered** → rating; plus a
    request handed to a valet by the supervisor, customer help, a withdrawal, a phone correction, a customer-WhatsApp
    outage drill and recovery."
  - **:17** "…with quick-reply buttons where listed. `guest_ready` (collection code) belongs to the retired flow and
    is not submitted for the pilot."
- **Confidence:** 90.

### B11-12: The customer-outage procedure still speaks of codes and accepting offers (low, accuracy)
- **Evidence (docs):** `docs/runbooks/whatsapp-outage.md`:
  - **:9** "customers say they have no ticket or code";
  - **:12** "registering, parking, accepting offers, car ready all work";
  - **:17** "A ready car whose customer has no code: **Assisted handover**";
  - **:20** "a code for a car already handed over".
- **Evidence (code):** `handover.py:154-155`; `dispatch.py:125-129`.
- **Cost:** This is minor confusion: there is no code to be missing in the app, and a customer who can't show their
  ticket message is what triggers the assisted handover.
- **Fix:**
  - **:9** "customers say they have no ticket message".
  - **:12** "registering, parking, taking cars from the open list, car ready and delivery all work".
  - **:17** "A ready car whose customer cannot show the WhatsApp ticket: **Assisted handover** …"
  - **:20** "(an expired offer, a ticket or status for a delivered car)".
- **Confidence:** 85.

### B11-13: PRODUCTION_SETUP links a readiness report that does not exist yet (low, accuracy)
- **Evidence:** `docs/PRODUCTION_SETUP.md:6` links `engineering-review/production-readiness.md`. The file is absent,
  and `docs/engineering-review/progress.md` lists it under "Still to write". This is the only broken relative link in
  the batch.
- **Cost:** A reader looking for "what is verified and what is not" finds a 404.
- **Fix:** "…The readiness report (to be written: `engineering-review/production-readiness.md`; until then
  `engineering-review/progress.md`) lists what is verified and what is not." Alternatively, write the report before
  handing over.
- **Confidence:** 95.

### B11-14: ADRs that later ADRs superseded carry no pointer, and ADR-0002 describes worker mechanics that do not exist (low, records)
- **Evidence (docs):**
  - `docs/adr/0003-…:12` row 3 ("at most one live capacity-consuming task") has no pointer to ADR-0014.
  - `docs/adr/0011-…:3-12`:
    - has only the ADR-0012 note;
    - its "Unchanged: … one live task per valet … verified handover" was changed by ADR-0014;
    - decision 5 (valet sees only their own task) and the screen table's "accept → car ready → code → delivered"
      too.
  - `docs/adr/0013-…:1-8` has no pointer to ADR-0014 (valet phone correction) or ADR-0015 (no-plate path, floor).
  - `docs/adr/0002-…`:
    - :18 "Scheduled maintenance … (reconciliation, retention preview, heartbeat) under a leader advisory lock";
    - :21 "`SKIP LOCKED LIMIT n`";
    - :23 "A reconciliation scan (~30 s)";
    - :24 "Expired leases return rows to due status".
- **Evidence (code):**
  - `ops/models/work.py:48,52`.
  - The worker steps are only inbox, expire_offers, expire_relocation_offers, dispatch, alerts and outbox
    (`ops/apps.py:14-17`, `messaging/apps.py:11-12`).
  - The outbox claims one row at a time (`messaging/outbox.py:27-29,143`).
  - An expired lease becomes `DELIVERY_UNKNOWN`, not due again (`outbox.py:128-131,177`).
  - Retention runs only on "Apply retention now".
- **Cost:** A reader of a single ADR gets the old rule. Worse, ADR-0002:24 suggests a crashed send is retried, which
  is exactly what the code (correctly) refuses to do.
- **Fix:**
  - **ADR-0003 status line:** append "Row 3 superseded by ADR-0014 (`one_live_job_per_staff`,
    `one_live_intake_per_staff`)."
  - **ADR-0011 status line:** append "Amended by ADR-0013 (three-stage registration) and ADR-0014 (open list; one
    job plus one registration; no collection code; valets see the open list)."
  - **ADR-0013 status line:** append "Amended by ADR-0014 (the registering valet corrects the number before Start
    parking) and ADR-0015 (no floor; no 'no plate' option)."
  - **ADR-0002:** add "Amended in review (f364c7b, 2026-11-19): the outbox claims one message at a time with a 60 s
    lease; an expired lease becomes DELIVERY_UNKNOWN (never resent automatically); there are no scheduled-maintenance
    rows or reconciliation scan — each worker pass re-reads due rows, and retention is applied by an admin."
- **Confidence:** 85.

### B11-15: README status and demo lines are stale; the production guide is not linked (low, accuracy)
- **Evidence (docs):** `README.md`:
  - **:7** "Status (branch `build/phase-0-2`)". The work is now on `review/engineering-2026-11-19`.
  - **:24** "`make demo` instead opens mid-event (cars parked, a retrieval offered, alerts)". The seed takes one
    request from the open list and leaves one waiting (`seed_demo.py:120-121`); nothing is offered.
  - **:99** "a code for a car already handed over".
  - **:144** "Paste `Claude_Kickoff.md`": the file was never in the repository (docs/08:26).
  - Nowhere links `docs/PRODUCTION_SETUP.md`.
- **Cost:** Minor; a reader expecting an offer card in `make demo` will not find one.
- **Fix:**
  - **:7** "**Status (20 Nov 2026, branch `review/engineering-2026-11-19`):** …".
  - After :10, add "Production setup (nothing deployed): [docs/PRODUCTION_SETUP.md](docs/PRODUCTION_SETUP.md)."
  - **:24** "(cars parked, one request waiting on the open list, one being brought back, alerts)".
  - **:99** "(an expired offer, a ticket message for a delivered car)".
  - **:144** "(`Claude_Kickoff.md` was pasted into the first session and is not in the repository.)"
- **Confidence:** 90.

### B11-16: docs/04's channel banner still lists the code (low, accuracy)
- **Evidence:** `docs/04_WhatsApp_and_Messages.md:3` reads "(ticket, request, status, code, rating, help)". The
  message table (:57-58) and the section banners (:72) are correct. Code: `handover.py:154-155`.
- **Fix:** "(ticket, request, status, ready message, rating, help; no collection code in the staff app since
  ADR-0014)".
- **Confidence:** 90.

### B11-17: docs/05 (proposal) has no banner and names retired commands and roles (low, accuracy)
- **Evidence:** `docs/05_Architecture_and_Deployment.md`:
  - **:24** `offer_task`, `verify_collection`;
  - **:40** "MFA for manager/admin/super-admin";
  - **:46** "manager roles";
  - **:66** smoke test checks "offer acceptance".

  Code: `ops/models/staff.py:5-10`; `dispatch.py:125-129`; `handover.py:154-155`.
- **Fix:** Add under the title: "> Proposal of 15 Nov 2026. Since ADR-0011 and ADR-0014, roles are VALET,
  SUPERVISOR and ADMIN (MFA for admins). The staff app has no `offer_task` or `verify_collection`: valets take from
  the open list and handover compares ticket and plate. The release smoke test is `scripts/smoke-deployed.sh` plus
  the journey in PRODUCTION_SETUP §6.6."
- **Confidence:** 85.

### B11-18: docs/06 leaves three scenarios unannotated after ADR-0014/0015 (low, accuracy)
- **Evidence:** `docs/06_Test_and_Release_Plan.md`:
  - **:97** AT-76 "no readable plate … missing plate needs description and reason" (superseded by AT-88);
  - **:51** AT-37 "retrieval affinity follows B";
  - **:79** AT-62 "is reassigned with cooldown".

  Code: `intake.py:173`; `dispatch.py:125-129`; `tests/app/test_valet_api.py:183` (a lapsed hand-over returns to
  the list).
- **Fix:**
  - **AT-76:** append "(the no-plate part retired by ADR-0015, see AT-88)".
  - **AT-37:** "…retrieval affinity follows B (retired flow; app: the "you parked it" mark)".
  - **AT-62:** "…lapses at the hard limit and returns to the open list (app) or is reassigned with cooldown (retired
    flow)".
- **Confidence:** 85.

### B11-19: DESIGN.md's console hierarchy still names Manager and Super admin (low, accuracy; brand unaffected)
- **Evidence:** `DESIGN.md:79` reads "Manager adds event setup … Super admin controls integrations". Code:
  `ops/models/staff.py:5-10`; nav per role `components/Shell.tsx:12-14`.
- **Fix:** "Admin adds the dashboard, event setup, team directory, reports, incident closure, timing/template/
  retention settings, restricted exports and the WhatsApp status view (ADR-0011: roles VALET, SUPERVISOR, ADMIN)."
  Colours, fonts and assets need no change.
- **Confidence:** 90.

### B11-20: staging-inputs has a single database URL, valet WhatsApp phones and two citation errors (low, accuracy)
- **Evidence:** `docs/staging-inputs.md`:
  - **:28** one `DATABASE_URL`. PRODUCTION_SETUP §4 (:71-72) and `infra/postgres/roles.sql:16-17` need two: owner
    and app.
  - **:41** "Test phone numbers for valets and guests". Valets do not use WhatsApp (`settings.py:313`).
  - **:14** cites ADR-0005 for hosting; the topology ADR is 0004.
  - **:39** "Names listed in `docs/04`". The template names are in `staging/whatsapp-onboarding.md` section C.
  - **:48** see B11-03.
- **Fix:**
  - **:28** "`DATABASE_URL` (two: the `sallimha_owner` URL for the release job, the `sallimha_app` URL for web and
    worker; PRODUCTION_SETUP §4) | `postgres://…?sslmode=require`".
  - **:41** "Test phone numbers for customers (synthetic people, real handsets); staff use the web app".
  - **:14** "ADR-0004".
  - **:39** "Names in staging/whatsapp-onboarding.md section C".
- **Confidence:** 90.

### B11-21: secret-rotation treats the database as one password and asks for a simulated send on staging (low, accuracy)
- **Evidence:**
  - `docs/runbooks/secret-rotation.md:11` has a single "`DATABASE_URL` password" row; there are two login roles
    (`roles.sql:21-29`).
  - `:16` asks for "one simulated or test send on staging". The simulator and the fake transport are refused outside
    local/test (`settings.py:322-324`).
- **Fix:**
  - **:11** "`DATABASE_URL` passwords (`sallimha_owner`, `sallimha_app`) | Rotate each role in the provider, update
    the matching URL (release job / web and worker), restart | Brief reconnect".
  - **:16** "…and one test send to a designated test handset on staging."
- **Confidence:** 90.

### B11-22: Small stale facts in decisions-needed and the runbook index (low, accuracy)
- **Evidence:**
  - `docs/decisions-needed.md:28` O1 "each of the 13 runbooks"; there are 14 (`runbooks/README.md:23`).
  - `:43` A5 "lets the offer lapse to the next valet after 60 s". A lapsed hand-over returns to the open list
    (`tests/app/test_valet_api.py:183`).
  - `:40` A2 "no access beyond their own task". Valets also see the open list (`console/valet.py:181-193`).
  - `docs/runbooks/README.md:4`: "as built on `build/phase-0-2`".
- **Fix:**
  - **O1** "each of the 14 runbooks".
  - **A5** "…lets a handed offer lapse after 60 s; the request returns to the open list".
  - **A2** "no access beyond their own work and the open list".
  - **runbooks/README.md:4** "as built on `review/engineering-2026-11-19`".
- **Confidence:** 90.

### B11-23: rollback.md omits the one release that cannot be rolled back and relies on a PR statement nothing enforces (low, operability)
- **Evidence:**
  - `docs/runbooks/rollback.md:7` says "migrations are additive, so the previous release works with the newer
    schema".
  - `:13-14` says "Each pull request states whether it is safe to roll back".
  - `docs/PRODUCTION_SETUP.md:154-155` records the exception: `ops 0012` cannot be reversed once valets hold two
    jobs; restore a backup instead.
  - There is no PR template (`.github/` has only `workflows/ci.yml`).
  - `:9` mentions "the worker heartbeat in the live view".
- **Fix:**
  - Add after step 2: "Exception: once valets hold a registration and a job together, a release before
    `ops 0012_valet_job_and_registration` cannot run on this schema and the migration cannot be reversed; roll back
    by restoring a backup (PRODUCTION_SETUP §9.4). Never `--fake` a migration."
  - Replace :13-14's last sentence with "The release notes state whether the release is safe to roll back (no PR
    template enforces this yet)."
  - **:9** "the worker health line in Operations".
- **Confidence:** 80.

### B11-24: PROGRESS.md does not record the engineering review and its newest entry's status is now false (low, accuracy)
- **Evidence:** `docs/PROGRESS.md:5` is headed "Engineering review of the unpushed work (local, uncommitted)". That
  work was committed as `6914146` (engineering-review/README.md:4). Nothing after 19 Nov is recorded, although
  docs/09:3 says "Test status is tracked in `PROGRESS.md`".
- **Fix:**
  - **:5** "… (committed as `6914146`)".
  - Add a top entry: "## 2026-11-19/20 — Whole-repository engineering review (branch `review/engineering-2026-11-19`)
    Ledger, findings and fixes: [engineering-review/progress.md](engineering-review/progress.md). Nothing deployed;
    CI NOT RUN until pushed."
- **Confidence:** 85.

### B11-25: Template variable numbers versus the order of the variables in the copy (low, staging check)
- **Evidence:**
  - `docs/staging/whatsapp-onboarding.md:44` (`guest_car_ready`: ticket, pickup_point) and `PRODUCTION_SETUP.md:100`
    ("numbered `{{1}}, {{2}}…` in the order listed").
  - The copy in `docs/04:58` and `catalogue.py:33-36` puts `{pickup_point}` before `{ticket}`. The submitted body
    therefore has `{{2}}` before `{{1}}`. `guest_ready` has the same pattern (retired flow).
- **Cost:** If Meta's editor rejects or renumbers out-of-order placeholders, the template author may renumber them
  and the code (`TEMPLATE_PARAMS`) would fill the wrong slots. I did not verify Meta's rule; this is a check to add,
  not a known defect.
- **Fix:** In onboarding section C, under the table: "In `guest_car_ready` the body reads "…at {{2}}. Show ticket
  {{1}}…": keep the numbers as listed even though `{{2}}` comes first, and confirm on staging that Meta accepts it."
- **Confidence:** 35.

### B11-26: Since `8a0135f`, guest-contact retention also redacts webhook inbox rows and unbound replies, and a redacted dead row cannot be replayed; neither runbook says so (low, accuracy)
- **Evidence (docs):**
  - `docs/runbooks/retention-deletion.md:8-9`: "Three separate periods: guest phone numbers, intake photos,
    resolved-incident evidence".
  - `:15`: "Phone numbers are redacted; photos are deleted".
  - `docs/runbooks/dead-letter-replay.md:29-32` gives the `inbox_dead --replay` procedure with no caveat.
- **Evidence (code, `217c5c3`):**
  - `ops/services/retention.py`, `_redact_contact_traces`: guest-contact retention now also nulls the number, user id
    and text of processed or dead webhook items, and the number of finished replies to senders with no ticket.
  - `apply` reports `guest_inbox` and `guest_replies`.
  - `messaging/management/commands/inbox_dead.py:39-40` refuses to replay a redacted row ("was redacted by data
    retention and cannot be replayed").
- **Cost:** An admin may not realise the guest-contact period also erases customers' message text from the inbox. A
  technical owner told to replay a dead row older than that period gets a refusal the runbook does not explain.
- **Fix:**
  - **retention-deletion.md:15:** "Phone numbers are redacted, including the numbers and text kept in processed
    WhatsApp webhook items and in replies to unknown senders; photos are deleted from private storage."
  - **dead-letter-replay.md, after line 32:** "A dead row older than the guest-contact retention period has been
    redacted and cannot be replayed; act for the customer instead."
- **Confidence:** 85.

**Noticed outside this batch (one line each, for the owning batches):**
- `apps/web/src/strings.app.ts:645` still says customer "tickets and codes are not arriving".
- `seed_demo.py:46` help still says "(offers, an accepted retrieval, alerts)".
- The `Dockerfile:4` comment and `infra/staging/README.md:9` give the same release-job order as B11-01.

## 3. Verified correct
Checked against the code or the ledger, item by item from the brief:
- **Collection code at handover:**
  - Correctly described as removed in CLAUDE.md, README (:71-73), identity-dispute, invalid-phone-correction,
    real-device-checklist 9b, decisions-needed V2, ADR-0014, docs/03 and docs/04 §§ (`handover.py:154-155`).
  - Stale only where findings B11-05, 08, 09, 10, 11, 12 and 16 say.
- **Forced dispatch vs the open list:**
  - Correct in CLAUDE.md, README :65-70, docs/03 banner, real-device-checklist 5–8, SYSTEM_OVERVIEW My work row and
    flow diagram.
  - Stale in B11-02, 05, 06, 08, 09 and 10.
- **One job + one registration:**
  - Correct in CLAUDE.md, README :70, docs/02:106, SYSTEM_OVERVIEW :85 and :143, docs/09 R-96
    (`work.py:48,52`).
  - Stale in B11-07, 09 and 14.
- **Floor and "لا توجد / غير مقروءة":**
  - Correct in README (no floor; plate types سعودية/لوحة أخرى only), SYSTEM_OVERVIEW Register row, docs/06 AT-88 and
    docs/07.
  - Stale in B11-07, 08 and 18.
- **Roles:** VALET/SUPERVISOR/ADMIN everywhere current (`staff.py:5-10`); stale in B11-10, 17 and 19. docs/01, 02,
  04 and 06 carry banners; docs/08 is a dated 15 Nov inspection.
- **Staff on WhatsApp:** retired everywhere current; `STAFF_CHANNEL=whatsapp` is refused when deployed
  (`settings.py:313`), as PRODUCTION_SETUP §3 says.
- **Simulator in production:**
  - No document claims it; all say development builds only.
  - `make demo` builds with `VITE_SALLIMHA_DEV_TOOLS=1` (`scripts/demo.sh:10`), so README's `/dev/simulator` step
    works; the production image runs `check-bundle` (`Dockerfile:14`).
- **"Bootstrap steps to be written":** no occurrence. `bootstrap_site` is documented with its real flags: `--org`,
  `--venue`, `--hooks`, `--zone CODE:ar:en`, `--admin-name`, `--admin-phone`, `--operator` and `--dry-run`
  (`bootstrap_site.py:28-42`), followed by `admin_access <phone> --first-admin`.
- **PostgreSQL version:** no document says 16. Every current document says 18, matching `docker-compose.yml:5` and
  CI `postgres:18`.
- **gunicorn:** PRODUCTION_SETUP :22 matches `Dockerfile:33`. `graceful_timeout 30` (`gunicorn.conf.py`) and the
  "≥ 40 s stop grace" advice are consistent.
- **Outbox numbers:**
  - No document states the lease or attempt count except ADR-0002 (B11-14).
  - ADR-0010's 6 h window and 5-minute backoff cap are as coded.
- **Worker heartbeat 60 s:** PRODUCTION_SETUP :25 matches `settings.py:335` and `views_health.py:33`; "failing"
  matches `views_health.py:35-36`; `/healthz` reports `release` (`views_health.py:13-16`); both probes are exempt
  from the redirect (`settings.py:262`).
- **Inbox retry:**
  - "About 13 minutes, then a critical alert and `manage.py inbox_dead`" (dead-letter-replay :24-36) matches
    `messaging/inbound.py:15-23` (10 attempts, 2 s doubling, 300 s cap, ≈13.5 min).
  - The alert text exists (`strings.ts` `guest_message_unprocessed`).
  - The log line is `inbox item %s failed`.
  - The flags are `--replay <id> --operator` (`inbox_dead.py:20-22`).
- **New commands and files:**
  - `demo_data --disable-sign-ins --operator` (`demo_data.py:17-25`).
  - `deploy_check --allow-blocked`; it fails on demo data (`deploy_check.py:67-77`).
  - `scripts/smoke-deployed.sh BASE --release SHA [--whatsapp configured]` (`smoke-deployed.sh:5-25`); it checks the
    wrong verify token and the unsigned POST (:94-100).
  - `infra/postgres/roles.sql`: the three roles, run before and after the first migrate, default privileges, audit
    insert/select only, and readonly reads nothing. All as PRODUCTION_SETUP §4 says.
- **PRODUCTION_SETUP's "verified" claims:**
  - Roles on PostgreSQL 18, `bootstrap_site` as the app role, the smoke rehearsal and the restore rehearsal including
    the TRUNCATE trigger: each appears in `docs/engineering-review/progress.md` (lines 109-110, 142-145).
  - Nothing is claimed as verified on a host; every external item is BLOCKED.
- **PRODUCTION_SETUP §3 refusals:** match `settings.py`: DEBUG (:128), https origins (:132), `DATABASE_URL` (:214),
  `TRUSTED_PROXY_COUNT` (:342), simulator and
  fake transport (:322-324), retired channel (:313), and the production WhatsApp sender of three names (:328).
  `deploy_check` additionally reports `WHATSAPP_APP_SECRET`.
- **Templates:**
  - PRODUCTION_SETUP §6.4's "kept identical to the guide by a test" is true
    (`tests/messaging/test_catalogue_contract.py:53-74` parses onboarding section C).
  - Seven customer templates are needed (8 rows minus the retired `guest_ready`).
  - The language codes `ar`/`en` are sent as-is (`transport.py:101`).
- **Routes:** `/webhooks/whatsapp`, `/api/maps/config`, `/api/venues/<id>/map-centre` and `/api/venues/<id>/zones`
  all exist (`sallimha/urls.py:9`, `console/urls.py:23,76,77`).
- **Admin access:**
  - Target is a positional sign-in name; `--requested-by`, `--approved-by`, `--first-admin`, `--reason` and
    `--operator` are the flags; it refuses non-interactive output (`admin_access.py:26-43`).
  - The setup code is 8 digits and lasts 72 h (`staffdir.py:34,301`).
  - The Team row reads "Sign-in last set up from the server".
- **Secret rotation names:** `DJANGO_SECRET_KEY_FALLBACKS`, `FIELD_ENCRYPTION_KEYS_PREVIOUS` and `HASH_KEY_PREVIOUS`
  (`settings.py:125,140-142`); sessions last 12 h (`settings.py:257`).
- **Runbook screens and labels checked against `strings.ts`/`strings.app.ts`:** Device not working / working again;
  Register a car for a valet whose device is down; every Record … action; Correct guest number; Resend the ticket;
  Confirm the guest received the ticket; Find a ticket; Safety hold / Clear hold; Open incident; Relocate car;
  Propose / Approve unclaimed; Release key and car; Transfer custody; Withdraw with custody resolution; Accepted
  retrieval overdue; Request from an unbound number; Record outage window; both reconcile actions;
  Deactivate / Reactivate; Setup code; First time, or forgot your password?; Use my location; Map: check or place the
  pin; The map could not load; Send again / Send again anyway; Not delivered / Delivery unknown. All exist.
- **CI:** README :132 and PRODUCTION_SETUP §9.1 are accurate. The retired-flow tests run inside the normal `pytest`
  job (the `whatsapp_staff` marker switches the channel per test, `tests/conftest.py:14-18`); the bundle check,
  contract drift, Playwright and the image build with `check --deploy` are all in `.github/workflows/ci.yml`.
- **Secrets and personal data:** no real-looking secret, token, password or personal number in any batch file. The
  demo accounts and the `+966550000101–103` / `0501234567` numbers appear only in README, labelled synthetic and
  local-only. docs/08 names the public GitHub account, which is repository metadata and not a secret.
- **Brand:**
  - Plum/gold identity intact.
  - The 13 colour tokens are identical in DESIGN.md, tokens.json and tokens.css.
  - The contrast report matches recomputation exactly.
  - All 8 SVGs parse and use only brand colours.
  - The fonts referenced by tokens.css exist with their OFL notice.
  - The app loads `/brand/tokens.css` and the mark (`apps/web/index.html:7-8`).
