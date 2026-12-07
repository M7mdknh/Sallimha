# B07 — frontend pages, console shell, client and build scripts

- **Revision:** `1cc9da2` (branch `review/engineering-2026-11-19`).
- **Read first:** `CLAUDE.md`, `DESIGN.md`, `docs/engineering-review/README.md`, `docs/SYSTEM_OVERVIEW.md`, the headers
  and decisions of ADR-0011 to ADR-0015, and `batches/B04-console.md` (to avoid repeating B04-02 and B04-03).
- **Method:**
  - Every file in the batch was read in full with line numbers, and every component, hook and function was reviewed.
  - Claims were checked against `apps/web/src/api/schema.ts`, `components/States.tsx`, `components/Shell.tsx`,
    `strings.ts`, `valet/useWork.ts` and `valet/Location.tsx`.
  - On the server side, the checks used `console/common.py`, `console/views.py`, `console/views_admin.py`,
    `console/views_outage.py`, `console/live.py`, `core/idempotency.py`, `core/middleware.py`,
    `ops/services/{config,outage,incidents,reports,staffdir,events,shifts,localtime,opening}.py`,
    `console/serializers.py` and `sallimha/settings.py`.
  - Nothing was built, run or edited, except this report.
- Line numbers are per file. Severity uses the README scale. Only findings with confidence ≥ 80 are reported.

## 1. Per-file table

| path | reviewed | findings | assessment |
|---|---|---|---|
| apps/web/index.html | yes | — | Arabic/RTL default before JS; self-hosted tokens and icon. OK. |
| apps/web/knip.json | yes | — | Entry/project/ignores consistent with the tree. OK. |
| apps/web/package.json | yes | B07-15 | Exact pins. No lint tool, so the `eslint-disable` comments in the code do nothing. |
| apps/web/scripts/sync-brand.mjs | yes | — | Copies tokens/fonts/assets into the git-ignored `public/brand`. OK. |
| apps/web/scripts/check-production-bundle.mjs | yes | B07-16 | Markers cover the sim API, route and copy. Path handling is fragile. |
| apps/web/tsconfig.json | yes | — | Strict; unused locals and parameters are errors. OK. |
| apps/web/vite.config.ts | yes | — | `define` sets `__SALLIMHA_DEV_TOOLS__` from the command or `VITE_SALLIMHA_DEV_TOOLS=1` only. OK. |
| apps/web/src/App.tsx | yes | B07-03 | Every non-network error from `/api/auth/me` is treated as signed out. |
| apps/web/src/Console.tsx | yes | B07-06 | Simulator route correctly dead-coded in production. Any `/events/:id` URL becomes the remembered operation. |
| apps/web/src/api/client.ts | yes | B07-05, B07-15 | CSRF bootstrap caches failures. Orphaned comment. `callForm` is inconsistent with `call`. |
| apps/web/src/elapsed.ts | yes | — | OK for the non-negative server values it receives. |
| apps/web/src/i18n.ts | yes | — | OK. |
| apps/web/src/main.tsx | yes | — | OK. |
| apps/web/src/router.ts | yes | — | Internal paths only; no open redirect. |
| apps/web/src/session.ts | yes | B07-06 | The remembered operation is never checked against its status. |
| apps/web/src/useCommand.ts | yes | B07-04 | Idempotency key handling is correct. An ended session shows as "could not be completed". |
| apps/web/src/usePoll.ts | yes | B07-01, B07-02, B07-04, B07-15 | False staleness, no request ordering, no session-ended handling. |
| apps/web/src/venueTime.ts | yes | — | Explicit venue zone, Western digits, 24 h. OK. |
| apps/web/src/pages/Carryover.tsx | yes | B07-01, B07-06 | False stale banner every 30 s. Rows re-scope the tab to a closed operation. |
| apps/web/src/pages/Dashboard.tsx | yes | B07-02, B07-06, B07-15 | Event-switch race. Re-remembers the viewed (possibly closed) operation. No invented figures. |
| apps/web/src/pages/Incidents.tsx | yes | — | Resolve is admin-gated in the UI and on the server (`incidents.py:43`). OK. |
| apps/web/src/pages/Integrations.tsx | yes | — | Booleans only; no credential reaches the browser. OK. |
| apps/web/src/pages/Live.tsx | yes | B07-02, B07-06, B07-11, B07-15 | Never shows that the operation is closed. Polled problems are not announced. Duplicate mutation hook. |
| apps/web/src/pages/Login.tsx | yes | B07-13 | The setup identifier uses a phone keypad. No way back from the second-factor step. |
| apps/web/src/pages/Manage.tsx | yes | B07-01, B07-07, B07-09, B07-10, B07-15 | An empty map-centre form saves (0, 0). Wrong empty-state copy for admins. Three venue polls. |
| apps/web/src/pages/Operations.tsx | yes | B07-01, B07-15 | False stale banner every 15 s. Untranslated "guest". Replay of DELIVERY_UNKNOWN is confirmed first. |
| apps/web/src/pages/Ops.tsx | yes | B07-08, B07-10, B07-15 | `useActiveEvent` swallows failures. Double and contradictory empty state. |
| apps/web/src/pages/Outages.tsx | yes | B07-01, B07-06, B07-09, B07-12 | The forms write to an unnamed remembered operation. False stale banner every 15 s. |
| apps/web/src/pages/Report.tsx | yes | B07-15 | Phone export gated in the UI and on the server (`reports.py:90`). No operation name on the page. |
| apps/web/src/pages/Settings.tsx | yes | B07-01, B07-07, B07-09, B07-14 | A blank field becomes 0. The template selection resets after a save. The notice sticks. |
| apps/web/src/pages/SettingsTabs.tsx | yes | — | The simulator tab sits behind the build-time literal and `me.simulator`. OK. |
| apps/web/src/pages/Staff.tsx | yes | B07-06, B07-12 | Setup code shown once from memory. "Add to this team" follows the remembered operation. Times use the browser's zone. |
| apps/web/src/pages/Team.tsx | yes | B07-01, B07-06, B07-08, B07-12 | Wrong "no operation" on a load failure. People actions flicker to disabled every 30 s. |
| apps/web/src/dev/Simulator.tsx | yes | B07-02 | Development only. The phone-switch race also applies here. |
| apps/web/src/dev/api.ts | yes | — | Imported only by the simulator. OK. |
| apps/web/src/dev/strings.ts | yes | — | Imported statically by SettingsTabs, but used only inside the dead branch (the bundle check covers its copy). |
| apps/web/src/dev/tools.d.ts | yes | — | Accurate. |

**37 of 37 files reviewed fully.**

## 2. Findings

### B07-01: polls slower than 10 s report "connection lost" and disable actions on every tick (medium, correctness/truthful state)
- **Evidence:**
  - `usePoll.ts:3` sets `STALE_AFTER_MS = 10_000`.
  - `usePoll.ts:31-32`: on each tick, `setNow(Date.now())` runs before `refresh()` resolves.
  - `usePoll.ts:38`: `stale = … now - lastSuccess > STALE_AFTER_MS`.
  - With an interval longer than 10 s, every tick renders `now − lastSuccess ≈ interval − latency > 10 s`, so `stale`
    is true until the response lands.
  - Affected pages:
    - `Outages.tsx:130` (15 s, banner at :139, every form `disabled={poll.stale}` at :152-188);
    - `Operations.tsx:44` (15 s, :49, :63);
    - `Carryover.tsx:12` (30 s, :17);
    - `Manage.tsx:180` (30 s, :186-211);
    - `Settings.tsx:133` (60 s, :145-160);
    - `Team.tsx:155` (30 s; the People actions use `disabled={staff.stale}` at :168).
  - `StaleBanner` is `role="status" aria-live="polite"` and toggled with `hidden` (`components/States.tsx:10`). Its text
    is "Data is out of date — the server connection was lost. Actions are disabled until it returns."
    (`strings.ts:444`).
- **Scenario:** during a WhatsApp outage a supervisor watches Outages. Every 15 s the page says the connection was
  lost, screen readers announce it, and the Report/Declare buttons go grey for the length of the request. On a venue
  4G link that is hundreds of milliseconds. A tap in that window is ignored.
- **Cost:** a false connection alarm on the very pages used during incidents, which trains staff to ignore the real one.
  There are also lost taps.
- **Fix:** derive the threshold from the interval, e.g. `const staleAfter = Math.max(STALE_AFTER_MS, intervalMs * 2)`.
  Alternatively, judge staleness only from a failed poll or from the time since the last success at the moment a
  request settles, not at the moment it starts.
- **Test gap:** no unit test for `usePoll`. A fake-timer test is needed: 15 s interval, 500 ms fetch, `stale` must stay
  false. Playwright does not catch a sub-second flash.
- **Confidence:** 90.

### B07-02: `usePoll` has no request ordering, so an old or other-operation response overwrites newer state (medium, race)
- **Evidence:**
  - `usePoll.ts:14-23`: `refresh` writes whatever resolves.
  - `usePoll.ts:25-34`: a deps change clears the data and starts a new request, but responses already in flight for the
    old deps are not ignored or aborted.
  - Ticks and command-triggered `refresh()` calls can overlap; there is no single-flight. The valet app's `useWork`
    does have one (`valet/useWork.ts:17-20`).
- **Scenario:**
  - **(a) Switching operation:** an admin switches operation in the Dashboard selector (`Dashboard.tsx:152-163`) while
    a 10 s poll is in flight. The old operation's figures render under the new selection. `Body` then remembers the
    old id (`Dashboard.tsx:119`), which re-scopes Team, Outages and the Operations link (see B07-06).
  - **(b) Command on Live:** a supervisor acknowledges an alert on Live (`Live.tsx:243`). A tick that started before the
    acknowledgement resolves after the post-command refresh, and the alert reappears for up to 3 s. TicketPanel uses
    the same hook.
  - **(c) Slow server:** with a server slower than 3 s, each Live tab adds one request every 3 s with no backoff, and
    the snapshots arrive in any order.
  - The simulator (`dev/Simulator.tsx:54`) shows the previous phone's thread after a switch (development only).
- **Cost:** the wrong operation's numbers on screen with the right operation's name in the selector. Actions appear
  undone after they were done. Request pile-up during exactly the load peaks that make the server slow.
- **Fix:**
  - Keep a generation counter in a ref, incremented in the effect, and ignore results from an older generation (or use
    an `AbortController` per effect).
  - Make ticks single-flight: skip a tick while a request is pending.
  - Make `refresh()` after a command chain after the pending request, or supersede it.
- **Test gap:** no test of out-of-order resolution or of a deps change with a request in flight.
- **Confidence:** 82.

### B07-03: a server error or outage while loading the session shows the sign-in page and drops the URL (medium, error handling)
- **Evidence:**
  - `App.tsx:26`: `err instanceof ApiError && err.status !== 0 ? "anonymous" : "error"`.
  - Every HTTP failure from `/api/auth/me` is therefore treated as signed out: the 503 `service_unavailable` from the
    database-outage middleware (`core/middleware.py:43`), and a 502/504 from the proxy during a deploy.
  - `App.tsx:35` then replaces the URL with `/login`.
  - The page already has the correct state for this (`LoadFailed` with retry, `App.tsx:40`).
- **Scenario:** a supervisor's tablet reloads during a deploy or a database outage. Their session is valid, but they see
  the sign-in form and lose `/events/12/tickets/345`. Signing in then fails with "could not be completed"
  (`service_unavailable` has no copy). After recovery they land on their home page, not the ticket.
- **Cost:** the person is told their session ended when it was the server that failed. Deep links are lost, and
  credentials are retyped during an incident.
- **Fix:** treat only 401/403 from `me()` as anonymous; show `LoadFailed` for 0 and ≥ 500. Optionally keep the
  original path and return to it after sign-in. Add `error_service_unavailable` copy ("not applied, try again").
- **Test gap:** no test of `App` with a 503 or 502 from `me()`.
- **Confidence:** 90.

### B07-04: a session that ends mid-shift is shown as a lost connection, indefinitely (medium, error handling; client half of B04-03)
- **Evidence:**
  - After the 12 h cookie age (`settings.py:244`) or an epoch bump (role change, deactivation, reset;
    `console/common.py:38-39`), every poll gets 403.
  - `usePoll.ts:20-21` stores the error and keeps the old data. `stale` is then permanently true (`usePoll.ts:38`), so
    Live, Team, Outages and the other pages keep the last snapshot under the "server connection was lost" banner.
  - Commands show `error_generic` (`useCommand.ts:29`).
  - Nothing re-checks `/api/auth/me` or returns to Login. `App` loads the session only once (`App.tsx:30-32`).
  - B04-03 covers the missing `code` on the server's 403.
- **Scenario:** an admin changes a supervisor's role during the operation. The supervisor's Operations screen freezes
  on old data with a connection banner. Reloading is the only way out, and nothing suggests it.
- **Cost:** a supervisor looking at a frozen queue while believing the network is the problem.
- **Fix:**
  - On a 401/403 from a poll or command, call `api.me()` once.
  - If that also fails with 401/403, raise a session-ended signal (for example a small store read by `App`) and show
    Login with a "you were signed out" notice.
  - Use the codes B04-03 adds once they exist.
- **Test gap:** no browser test that invalidates the session while a console page is open.
- **Confidence:** 85.

### B07-05: the CSRF bootstrap caches its first attempt forever, including a failure (medium, robustness)
- **Evidence:**
  - `client.ts:36-41`: `csrfReady ??= fetch("/api/auth/csrf").then(() => undefined)` is cached for the life of the page.
  - **(a) Network failure:** the rejected promise is returned to every later caller while the cookie is still missing.
    It is awaited outside the `try` (`client.ts:46`, `:72`), so it surfaces as a `TypeError`, not
    `ApiError(0, "offline")`.
  - **(b) Non-2xx answer:** a 5xx or 502 from the CSRF endpoint resolves, no cookie is set, and every later POST sends
    an empty `X-CSRFToken`. Sign-in and setup enforce CSRF even for anonymous requests (`console/views.py:55-59, 70,
    84`; sign-out at :92), so they get a 403 with no code, shown as "generic".
  - On a fresh device no GET sets the cookie: `me` does not call `get_token`. Sign-in is therefore the first request
    that needs it.
- **Scenario:** a valet opens the app on venue Wi-Fi at the start of a shift, and the connection drops for a second as
  they tap Sign in. From then on, every tap says "The action could not be completed" without sending anything, until
  they reload. The same happens after a deploy blip on that endpoint.
- **Cost:** sign-in blocked with a misleading message. The app's own offline wording is bypassed.
- **Fix:**
  - Clear `csrfReady` when the fetch rejects or `!response.ok`, and treat a missing cookie after the fetch as a
    failure.
  - Move `await ensureCsrf()` inside the `try` and map its failure to `ApiError(0, "offline")`.
  - Optionally read `csrfToken` from the response body instead of relying on the cookie alone.
- **Test gap:** no client test of the CSRF bootstrap under failure.
- **Confidence:** 85.

### B07-06: the remembered operation silently scopes navigation, Team and Outages even after it is closed (medium, scoping)
- **Evidence:**
  - **Every event URL is remembered:** any `/events/:id` URL is remembered (`Console.tsx:27`, `session.ts:14-20`). That
    includes closed operations reached from Carryover rows (`Carryover.tsx:26`), the Report link in Settings →
    Operation, and the Dashboard selector (`Dashboard.tsx:119`).
  - **Several screens use it without checking its status:**
    - the top "Operations" link (`components/Shell.tsx:12`), which skips `/operations` and its redirect to the open
      operation (`Ops.tsx:40-45`);
    - Team (`Console.tsx:32`, `Ops.tsx:90`);
    - Outages, whose `eventId = lastViewed ?? …` is at `Outages.tsx:129`;
    - the Dashboard's default (`Dashboard.tsx:152`).
  - **The status never reaches the screen:** Live receives `event.status` (`schema.ts` `EventBrief`; `console/live.py:109`)
    but shows only the name (`Live.tsx:199`). Outages never names the operation that its per-operation forms write to.
  - **The server accepts the closed operation:** `report_whatsapp_outage` does not refuse a closed operation
    (`ops/services/outage.py:60-75`). Recording a system outage and reconciling an intake take the event from the same
    value.
- **Triggers:**
  - **Admins, by default:** with B04-02 unfixed, a fresh admin sign-in lands on `/dashboard` and the server returns
    the most recent closed operation. `Dashboard.tsx:119` then remembers it, so Team (including "Add staff" with
    "add to this team", `Staff.tsx:21`), Outages and the Operations link all target the closed operation from the
    first screen. Opening a closed operation from Carryover, the Report link or the Dashboard selector has the same
    effect.
  - **Supervisors:** they land on `/operations`, which redirects to the open operation. They get the closed one when
    the operation they were on is closed and a new one opens while their tab and 12 h session stay alive
    (`settings.py:244`). They can also get it by following a link to an `/events/:id` URL.
- **Scenario:**
  - An admin opens yesterday's operation from Carryover or the Dashboard, then taps Operations. They get yesterday's
    queue, with no "closed" marker, while tonight's requests wait elsewhere.
  - A supervisor whose tab still remembers the operation closed earlier that day reports "WhatsApp not reaching customers". The critical
    alert is raised on the closed operation. It is invisible in tonight's Problems list, but the form says it was saved.
- **Cost:** staff can watch, or write to, the wrong operation without any sign that they are doing so.
- **Fix:**
  - Validate the remembered id against `/api/events`: prefer the open operation, and drop a closed hint unless the URL
    itself names it.
  - Show "Closed" in Live's header.
  - Name the target operation on Outages and Team.
  - Do not remember an operation from Carryover or the Dashboard's history view.
  - On the server, consider refusing an outage report for a closed operation (backend owner).
- **Test gap:** no browser test that opens a closed operation and then uses the navigation, Team or Outages.
- **Confidence:** 80.

### B07-07: a blank numeric field is sent as 0, so an empty map-centre form puts the venue at (0, 0) (medium, input validation)
- **Evidence:**
  - **Map centre:** for a venue without a centre, both fields start empty (`Manage.tsx:127`). Save is enabled
    (`Manage.tsx:141`) and sends `Number("")`, which is `0`, for both (`Manage.tsx:133`). The server accepts any value
    in range (`console/serializers.py:575-577`; `views_admin.py:244-255`). The valet read model passes it through, since it checks only `is not None`
    (`console/valet.py:154-155`), and the valet's map opens at that centre (`valet/Location.tsx:71, 175`).
  - **Settings:** `Number(v)` (`Settings.tsx:23`) turns a cleared field into 0. That passes the client check, and for
    retention 0 means "never delete" (`ops/services/retention.py:39-49`; `strings.ts:750`); for `cooldown_s`, 0 is
    within bounds (`config.py:15`).
- **Scenario:** an admin opens Map centres for a new venue and taps Save before typing. Every valet's parking map at
  that venue now opens in the Gulf of Guinea, at zoom 17. Separately, clearing a retention period to retype it and
  saving switches automatic deletion off without anyone choosing 0.
- **Cost:** the parking pin is effectively unusable until someone notices. A privacy retention period can be disabled
  silently. Both changes are audited, but nobody is told.
- **Fix:** refuse a blank value on the client (`v.trim() === ""` → field error) in VenueCentres and NumberGroup. Disable
  Save while lat/lng are empty. Consider refusing (0, 0) on the server.
- **Test gap:** no test saving an empty centre or a cleared setting.
- **Confidence:** 88.

### B07-08: `useActiveEvent` turns a load failure into "no open operation" and never retries (low, truthful state)
- **Evidence:**
  - `Ops.tsx:92-98`: `api.events()…catch(() => undefined)`.
  - The effect runs once per hint (`Ops.tsx:100`).
  - Team then shows "You are not on the team of an open operation. Ask an admin to add you." (`Team.tsx:163`;
    `strings.app.ts:634`).
- **Scenario:** a supervisor opens Team in a new tab during a network blip. The page tells them to ask an admin, and it
  stays that way until they navigate away and back.
- **Cost:** a wrong instruction instead of "could not load — retry".
- **Fix:** return an `error` state from `useActiveEvent` and render `LoadFailed` with a retry, or reuse `usePoll`.
- **Test gap:** none for this path.
- **Confidence:** 85.

### B07-09: numeric inputs do not normalise Arabic-Indic digits (low, i18n)
- **Evidence:**
  - `Number()` returns `NaN` for "١٢" and "٢٤٫٧٦".
  - Affected inputs:
    - Settings (`Settings.tsx:23`, refused with "invalid setting");
    - map centre (`Manage.tsx:133`, where `NaN` is serialised as `null` and gets a 400);
    - the hook number and other `kind: "number"` fields of `CommandForm` (`Outages.tsx:41`).
  - These inputs use `inputMode="numeric"` or `"decimal"`. On Arabic keyboards that can produce Arabic-Indic digits.
  - DESIGN.md: "Normalize input digits internally". Phone and plate entry already do this (ADR-0013).
- **Scenario:** an admin using an Arabic keyboard types a timing or a hook number and is refused with a generic message.
- **Cost:** friction and an unclear refusal in the Arabic-first console.
- **Fix:** one shared `toLatinDigits()` (Arabic-Indic and Persian digits, `٫` → `.`) applied before `Number()`.
- **Test gap:** none.
- **Confidence:** 80.

### B07-10: admins are told to "ask an admin", and /operations can show two empty states (low, copy)
- **Evidence:**
  - `noEvents` reads "You are not on any operation's team. Ask an admin to add you." (`strings.ts:429`; Arabic
    `strings.ts:17`).
  - It is shown to admins on Settings → Operation when no operation exists (`Manage.tsx:195`).
  - On `/operations` it appears together with the "No open operation" block (`Ops.tsx:51-62` and `:80`, both true when
    `data` is `[]`).
- **Scenario:** on a fresh installation, the first admin sees two messages, one telling them to ask an admin.
- **Cost:** confusion at first use.
- **Fix:** drop the `Ops.tsx:80` line, since the state block already covers it. Use a role-aware "No operations yet —
  create one above" on Manage.
- **Test gap:** no test renders `/operations` or Settings → Operation with an empty operation list.
- **Confidence:** 90.

### B07-11: polled problems and queue changes are not announced (low, accessibility)
- **Evidence:** the Problems section (`Live.tsx:228-251`) and the queue (`Live.tsx:143-169`) update every 3 s with no
  live region. Only the stale banner and form errors use `role="status"` or `role="alert"`.
- **Scenario:** a screen-reader user on Operations is not told that a critical alert (customer help, safety hold)
  appeared.
- **Cost:** the new problems are status messages, so this fails WCAG 4.1.3 on the main supervisor screen.
- **Fix:** add a visually hidden `aria-live="polite"` summary that changes only when the problem count or the critical
  count changes (for example "2 problems, 1 critical"), rather than making the whole list live.
- **Test gap:** the Playwright suite has no accessibility assertion for announcements on Operations.
- **Confidence:** 80.

### B07-12: some console times use the browser's zone, and Outages ignores the zone the server gives (low, i18n/time)
- **Evidence:**
  - **Browser zone:** the setup-code expiry (`Staff.tsx:70-71`) and the last admin access (`Staff.tsx:103-104`) call
    `toLocaleString` with no `timeZone`. This contradicts the rule in `venueTime.ts:1-2`.
  - **Zone label:** Outages labels its `datetime-local` fields with `currentZone()` (`Outages.tsx:134`), a value from
    sessionStorage. The response carries `time_zone`, documented as "Zone the console's local times are entered in"
    (`OutageStatus`; `views_outage.py:65`). Team does the same (`Team.tsx:138`).
- **Scenario:** an admin whose device is set to another zone reads a setup-code expiry hours off. An Outages form can
  label a zone different from the one the server parses with (`localtime.py:18-27`).
- **Cost:** small in the single-zone pilot; wrong once a venue is outside Asia/Riyadh.
- **Fix:** use `venueTime(…)` in Staff. In Outages and Team, use `o.time_zone` (or the operation's own `time_zone`).
- **Test gap:** the browser tests run with the venue's zone, so a device in a different zone is never exercised.
- **Confidence:** 85.

### B07-13: sign-in forms on phones (low, usability)
- **Evidence:**
  - **Setup identifier:** the setup form's identifier is `type="tel" inputMode="tel"` (`Login.tsx:34`). The sign-in
    name shown to the admin is `staff.user.username` (`views_admin.py:180`), which may be a username from before
    ADR-0011 (`staffdir.py:125`; the demo seed creates `supervisor`). Letters cannot be typed on a phone keypad. The
    sign-in field (`Login.tsx:97-99`) is a text field.
  - **Second-factor step:** once at that step (`Login.tsx:69`), there is no control to return to the password step
    (`:94`, `:122`).
- **Scenario:** a supervisor with a letter username cannot complete setup from their phone. An admin who mistyped the
  account must reload the page.
- **Cost:** setup must be done from a desktop, or an admin must re-create the person under a phone number. A mistyped
  account at the second-factor step costs a reload.
- **Fix:** use a plain text input with `autoCapitalize="none"` for the identifier, as sign-in does. Add a "Back" control
  on the second-factor step.
- **Test gap:** no test of setup with a letter username on a mobile viewport, and none for leaving the second-factor
  step.
- **Confidence:** 80.

### B07-14: Settings forgets which template was being edited, and keeps a stale "Saved" (low, usability)
- **Evidence:**
  - Every save refreshes the config (`Settings.tsx:136-140`), and the version change re-keys the editors
    (`Settings.tsx:152-160`). `Templates` therefore restarts at `keys[0]` (`Settings.tsx:86`) right after the admin
    saved another template.
  - The page notice (`Settings.tsx:134, 146`) is set to "Saved" and never cleared. It stays above a later group-level
    refusal.
- **Scenario:** after saving `guest.ready`, the editor shows a different template. The admin may then edit and save the
  wrong one, or believe the save did not apply.
- **Cost:** a risk of editing the wrong customer message template, and a misleading success notice.
- **Fix:** keep `selected` in `Settings` (or in the URL) across re-keys, and clear the notice when the next save starts.
- **Test gap:** no test saves a template other than the first and checks which one the editor shows afterwards.
- **Confidence:** 85.

### B07-15: duplication, stale comments and indirections (low, maintainability)
- **Evidence:**
  - **Orphaned comment:** `client.ts:182` says "Not replay-stored on the server: the URI is a secret shown once", but
    sits above `venues`. The in-app second-factor endpoint it described was removed by ADR-0012.
  - **Page imported for a utility:** `Live.tsx:85-86` re-exports `formatElapsed`, so `Dashboard.tsx:12` and
    `Report.tsx:6` import a page module for it. Import `../elapsed` directly.
  - **Duplicate hook:** `useMutation` (`Live.tsx:88-106`) re-implements `useCommand` with a per-id key and no busy state.
  - **Three venue polls:** `Manage.tsx:15, 57, 116` poll `api.venues` three times for the same list on one page.
  - **Inert lint comments:** `usePoll.ts:35` and `Ops.tsx:45` silence a rule of a linter that is not installed
    (`package.json` has no ESLint). The hooks rules are unchecked.
  - **`callForm` diverges from `call`:** it drops `detail` and maps 404 to `generic`, not `not_found` (`client.ts:81`
    vs `:64-65`).
  - **Untranslated value:** Operations shows the server's literal recipient `"guest"` in both languages
    (`Operations.tsx:60`; `views_admin.py:392`).
  - **Leftover naming:** `atLeast(me, "ADMIN")` (`Report.tsx:83`) duplicates `isAdmin`. `Outages.tsx:133` still calls
    admins `manager`.
- **Scenario:** a maintainer trusts the orphaned comment, or the absent hooks lint misses a stale closure in a new
  poll. An Arabic-speaking admin reads "guest" on the dead-letter list.
- **Cost:** maintenance effort, duplicated requests, and one untranslated word. No user-facing failure.
- **Fix:** delete the comment; import directly; share one command hook; lift the venues poll into `Manage`; either add
  `eslint-plugin-react-hooks` or remove the comments; make `callForm` reuse `call`'s error mapping; translate the
  recipient on the client.
- **Test gap:** Knip and `tsc` pass. No hooks lint runs in CI.
- **Confidence:** 90.

### B07-16: the bundle check depends on a percent-encoded path and crashes when `dist/` is missing (low, tooling)
- **Evidence:**
  - `check-production-bundle.mjs:6` uses `new URL(...).pathname`, which is percent-encoded. A checkout path with a
    space or non-ASCII characters fails.
  - `readdirSync` (`:16`) throws before the friendly "run npm run build first" message (`:21`) can print.
- **Scenario:** CI runs the check in a job where the build step failed or ran in another directory, or a developer
  runs it from a home folder with a space in its path.
- **Cost:** a confusing stack trace instead of the intended message. Not a false PASS.
- **Fix:** `fileURLToPath(new URL("../dist/", import.meta.url))` and an `existsSync` check before walking.
- **Test gap:** the script has no test of its own failure paths.
- **Confidence:** 85.

## 3. Verified correct

- **Development tools in production:**
  - `Console.tsx:21` and `SettingsTabs.tsx:17` use the build-time literal from `vite.config.ts:14`.
  - `dev/strings.ts` is reachable only from the dead branch, and `dev/api.ts` only from the simulator chunk.
  - `check-production-bundle.mjs` looks for the API path, route and both languages' copy. `progress.md` records a PASS
    on a production build and the intended failure on a development build.
  - The route also needs `me.simulator` from the server.
- **No unsafe HTML or open redirect:**
  - No `dangerouslySetInnerHTML`, `innerHTML` or `eval` in the batch; server text is rendered as React text.
  - `navigate` receives only literal internal paths, and there is no `next` parameter.
  - sessionStorage holds an id and a zone name only.
- **UI role gates are conveniences backed by the server:**
  - Dashboard: `views_admin.py:210`; staff directory: `:113`.
  - Venues, map centre and zones: `:228`, `:248`, `:275`.
  - Dead letters: `:389`; carryover: `:414`; config: `:439`; WhatsApp status: `:500`.
  - Incident resolve: `incidents.py:43`; guest-phone export: `reports.py:90`.
  - Operation create/close: `events.py:15`, `close_event`.
  - Setup codes are refused for admins (`staffdir.py`, `admin_access_procedure`).
- **Idempotency:**
  - `useCommand` keeps one key across retries and renews it after a success or `idempotency_mismatch`.
  - The server stores only successful results, scoped by staff and path (`core/idempotency.py:18-33`,
    `console/common.py:124-149`). A corrected retry, or "register anyway" after `possible_duplicate`, with the same key
    therefore runs again. One key shared across forms on different paths cannot collide.
  - Live keeps one key per alert.
  - Setup-code and contact calls are deliberately not stored for replay and carry no `@idempotent_post`
    (`views_admin.py:169-181`, `console/views.py:172-182`). `client.ts:130-131` therefore sends no key, and the
    server does not answer 428.
- **No secrets in the browser:** Integrations shows booleans only. The setup code lives in component state and
  disappears on Close.
- **Translations:** keys for every dynamic prefix exist in both languages and match the server's enums and keys:
  `cause_`, `health_`, `cat_`, `carry_`, `role_`, `stage_`, `ret_`, `timing_`, `via_`.
- **Identifiers and direction:** ticket numbers, hooks, durations and codes are in `<Id>` (`bdi dir="ltr"`). Plates use
  `bdi dir="auto"`. Phone, code and number inputs are `dir="ltr"`. Arabic and English template editors set `dir` and
  `lang`.
- **Times:**
  - Venue-local times are entered as `datetime-local` without an offset and parsed in the venue's zone on the server
    (`localtime.py:18-27`).
  - Display uses `venueTime`, `venueClock` and `venueHM` with an explicit zone, apart from the B07-12 exceptions.
- **Truthful figures:** the Dashboard and Report show "—" or "no data" for absent figures and invent none. The
  request-to-ready figure is defined on screen.
- **Confirmations and concurrency:**
  - Destructive or irreversible actions ask first: close operation, apply retention, replay of a DELIVERY_UNKNOWN
    message, deactivate (with a reason), and role change (staged, then confirmed).
  - Settings saves carry the version and handle `stale_settings`.
- **ADR conformance:**
  - ADR-0011: only VALET, SUPERVISOR and ADMIN appear (`client.ts:16`, `Staff.tsx:9`).
  - ADR-0012: admins get no setup code from the app (`Staff.tsx:227`).
  - ADR-0014: no collection code appears in any page of this batch.
