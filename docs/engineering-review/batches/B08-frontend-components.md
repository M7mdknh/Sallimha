# B08 — frontend components and the valet app

- **Revision:** `fd06f80` (branch `review/engineering-2026-11-19`). The batch was first read at `6fe98a4`.
  - **Frontend:** `git diff --stat 6fe98a4..fd06f80` touches nothing under `apps/web`.
  - **Backend:** the cited files that changed are `console/common.py`, `console/live.py`, `ops/services/dispatch.py`
    and `sallimha/settings.py`.
  - **Line numbers:** the working tree equals `fd06f80` for `services/api` and `apps/web/src`, and every cited line was
    re-checked against it. All file:line references below are valid at `fd06f80`.
- **Read first:**
  - `CLAUDE.md` and `DESIGN.md` (interaction rules, focus, minimum type size).
  - `docs/engineering-review/README.md` and `docs/SYSTEM_OVERVIEW.md`.
  - The headers and decisions of ADR-0011 to ADR-0015.
  - `batches/B07-frontend-pages.md`, so that B07-01 to B07-16 are not repeated. Overlaps are cross-referenced instead.
- **Method:**
  - Every batch file was read in full with line numbers, and every component, hook and function was reviewed.
  - Client claims were checked against `api/client.ts`, `api/schema.ts`, `usePoll.ts`, `App.tsx` and
    `pages/Live.tsx:255-270`.
  - Server claims were checked against:
    - the console layer: `console/valet.py`, `console/views_valet.py`, `console/common.py`, `console/auth.py`,
      `console/live.py:124-247` and `console/views_outage.py:113-127`;
    - the core layer: `core/idempotency.py` and `sallimha/settings.py`;
    - the services: `ops/services/{intake,dispatch,handover,media,location,guest_messages,staffdir,config}.py`;
    - messaging: `messaging/{outbox,status,hooks}.py`.
  - Every `DomainError("…")` code in `ops/services`, `console` and `core` was compared by script with the
    `error_`/`verror_` keys in both string tables. String keys that nothing references were listed by script.
  - Five 360 px evidence screenshots were viewed: `en/360-valet-register.png`, `en/360-valet-park.png`,
    `en/360-valet-start-over.png`, `en/360-valet-correct.png` and `ar/360-valet-two-jobs.png`.
  - Nothing was built, run or edited, except this report.
- **Severity:**
  - critical: custody, safety or data loss;
  - high: an operational failure staff cannot see;
  - medium: wrong or misleading state, or a likely wrong action, with a workaround;
  - low: minor.
- Line numbers are per file.

## 1. Per-file table

| path | reviewed | findings | assessment |
|---|---|---|---|
| apps/web/src/components/ActivityChart.tsx | yes | B08-15 | Real timestamps only. Empty state under two hours. Table alternative. Focusable hit areas sit inside `role="img"`. |
| apps/web/src/components/ChunkBoundary.tsx | yes | B08-07 | Catches every render error, not only failed chunks. Logs nothing and never resets. |
| apps/web/src/components/Combobox.tsx | yes | B08-08 | Search normalisation matches ADR-0015. Typed text that was not picked is dropped on blur. |
| apps/web/src/components/Icon.tsx | yes | — | Decorative unless labelled. An unknown name falls back to the alert glyph. OK. |
| apps/web/src/components/PhoneField.tsx | yes | — | Reads back only and never decides validity (ADR-0013). Arabic and Persian digits, LTR isolation. OK. |
| apps/web/src/components/PlateField.tsx | yes | B08-13, B08-14, B08-15 | Letter set and variants match ADR-0013, and "no plate" is gone. Leftover `NONE`/`reason`. Kind control is laid out for three options. |
| apps/web/src/components/Shell.tsx | yes | B08-14, B08-16 | Role links are UI hints only. A failed sign-out is swallowed. The focus ring is barely visible on plum. |
| apps/web/src/components/States.tsx | yes | — | Separate loading, failed, stale and forbidden states. `Id` isolates LTR. OK. |
| apps/web/src/components/TicketPanel.tsx | yes | B08-06, B08-13, B08-16 | Every server action is known. Commands go to the prop id while the panel may show another ticket. Raw audit codes. Three earlier findings also apply (see "Related to earlier findings"). |
| apps/web/src/components/VehicleFields.tsx | yes | B08-08 | A failed catalogue still lets a make be typed, but the colour choices disappear with it. |
| apps/web/src/strings.ts | yes | B08-02, B08-05, B08-13 | Parity between the languages is enforced by type. "Not applied" is wrong after a lost reply. Some refusal codes have no text. Stale copy. |
| apps/web/src/strings.app.ts | yes | B08-02, B08-10, B08-13 | Valet wording is clear. "Not confirmed = not saved" is wrong. About 50 keys are unused, several for removed features. |
| apps/web/src/styles.css | yes | B08-14 | Logical properties are used correctly. Weak focus ring on plum. Operational text below 14 px. Dead rules. |
| apps/web/src/valet/Location.tsx | yes | B08-10, B08-11, B08-15 | Never submits the venue centre (good). An old GPS pin survives a failed fix. A failed config fetch is cached as "not configured". |
| apps/web/src/valet/MyWork.tsx | yes | B08-12 | The open list, the "you parked it" mark and the late wording match ADR-0014. |
| apps/web/src/valet/ParkingMap.tsx | yes | B08-11 | Key refusal handled (`gm_authFailure`). No customer identifier on the marker. Falls back to the demo Map ID. |
| apps/web/src/valet/Register.tsx | yes | B08-02, B08-03, B08-05, B08-09, B08-12, B08-13 | Three stages driven by the server, corrections and Start over. Problems: draft lifetime, a stale duplicate confirmation, photo failures. |
| apps/web/src/valet/TaskCard.tsx | yes | B08-12 | No collection code. Deliver is disabled by a hold, and the server refuses it too. Offer acknowledgement per ADR-0012. |
| apps/web/src/valet/ValetApp.tsx | yes | B08-01, B08-04, B08-15, B08-16 | Shows "Connected" while every poll is refused. The sound toggle can claim "on" while silent. |
| apps/web/src/valet/draft.ts | yes | B08-03 | Memory only, as documented. Cleared only on a confirmed send or sign-out. |
| apps/web/src/valet/photo.ts | yes | B08-05 | Re-encodes to JPEG (strips EXIF). The fallback sends files the server refuses. An unchecked `getContext` can upload a blank image. |
| apps/web/src/valet/sound.ts | yes | B08-04 | Never resumes a suspended `AudioContext`. A storage failure makes it silent while the toggle says "on". |
| apps/web/src/valet/useAction.ts | yes | B08-02, B08-12 | Key handling is correct. The offline wording is not. |
| apps/web/src/valet/useWork.ts | yes | B08-01, B08-12 | Single-flight, visible-only, refreshes on return. A 4xx never marks the connection as lost. |

**24 of 24 files reviewed fully.**

## 2. Findings

### B08-01: after the session ends, the valet app keeps showing "Connected" and a frozen snapshot (high, silent failure)
- **Evidence:**
  - **Every poll is refused with a 403 that has no code:**
    - `session_staff` returns `None` once the session's epoch differs from the person's, or the session expired
      (`console/common.py:32-42`).
    - The session lasts 12 h from sign-in (`settings.py:257`). Nothing slides it: there is no
      `SESSION_SAVE_EVERY_REQUEST`, and polls do not modify the session.
    - The epoch is bumped:
      - when the person completes a setup code, which "signs out every other session" (`staffdir.py:161`);
      - on a role change or deactivation (`staffdir.py:185`, `:209`);
      - by the admin-access procedure (`staffdir.py:299`).
    - `IsValet` then fails (`common.py:60-65`). DRF `SessionAuthentication` (`console/auth.py:4`) answers 403
      `{"detail": …}` without a `code`, so the client sees `ApiError(403, "generic")` (`client.ts:63-65`).
  - **The client never shows it:**
    - `useWork.ts:28-30` stores the error but sets `offline` only for status 0 or ≥ 500. A 403 leaves
      `connection === "ok"`.
    - `ValetApp.tsx:51-53` keeps showing "Connected" (متصل). The offline banner (`:74`) does not appear. `LoadFailed`
      (`:75-77`) shows only when there is no data at all.
    - The last `work` stays on screen indefinitely. No new request, offer or chime arrives (`ValetApp.tsx:28-41`).
    - Every tap shows "The action could not be completed" (`useAction.ts:27-31`, `strings.ts:492`).
    - The file's own contract says "a connection indicator that never hides a lost connection" (`ValetApp.tsx:15-16`).
- **Scenario:**
  - A valet signed in at 13:00 for an event that runs past 01:00. At 01:00 their open list freezes under a green
    "Connected".
  - A supervisor hands them a waiting request (`offer-to`). The offer is never acknowledged, so it lapses at the hard
    limit. The supervisor sees "offer not yet shown", and the valet is told nothing.
  - The same happens on a second phone the moment the valet redoes their setup code on another device.
- **Cost:**
  - A valet drops out of the pool without knowing it, and the screen tells them the opposite.
  - Customers' wait times grow.
  - This is the valet-app counterpart of B07-04, where the console at least shows a stale banner. It is the client
    half of B04-03.
- **Fix:**
  - In `useWork`, treat 401/403 as a session problem, not data. Call `api.me()` once; if that is also refused, show a
    full-screen "You were signed out — sign in again" state that links to `/login`.
  - Never leave `connection` at "ok" after a failed poll. Use a third state (`signed_out`) or `offline` for any failure
    that is not a 409/404.
  - Once B04-03 adds a `code` to the 403, key on it.
- **Test gap:** no test invalidates the session while `/work` is open (bump `session_epoch` in a Playwright fixture,
  then wait one poll).
- **Confidence:** 90.

### B08-02: a lost reply is reported as "the action was not applied" (medium, truthful state)
- **Evidence:**
  - `client.ts:59-61` maps any `fetch` rejection to `ApiError(0, "offline")`. That includes a connection lost
    after the request reached the server and committed.
  - `useAction` shows `verror("offline")`, which is `error_offline` (`useAction.ts:27-31`). The wording is "Connection
    lost. The action was not applied; try again when the connection returns." (`strings.ts:504`; Arabic `:91`).
  - The banner says "anything not confirmed was not saved" (`strings.app.ts:387`; Arabic `:24`).
  - Both claim a certainty the client does not have. The key handling itself is right: `useAction.ts:26-30` keeps the
    key, so an identical retry replays safely.
  - A retry with a different body gets a new key, and is refused once the first attempt has committed. Example: Park
    after tapping "Locate me again", whose body includes the new pin (`Register.tsx:461`). The task is then finished,
    so `_own_ticket` answers 404 (`views_valet.py:26-31`). The valet reads "Not found or outside your scope"
    (`strings.ts:814`), and nothing refreshes, because `useAction` only refreshes on 409 (`useAction.ts:32`). The
    "Parked #NNN" confirmation is never shown.
- **Scenario:** a valet taps Delivered in a car-park dead spot. The server records the handover; the reply is lost.
  The screen says it was not applied, so the valet hesitates with the customer's key in hand or calls the supervisor.
  The same applies to Send ticket (see B08-03) and to Parked.
- **Cost:** a false negative on the most consequential taps (send ticket, parked, delivered). Staff learn that the
  app's "not applied" is unreliable.
- **Fix:**
  - Reword both strings in both languages, for example: "No answer from the server — it may or may not have been
    saved. Tap again: it will not be done twice."
  - In `useAction`, refresh after a status-0 failure and after a 404 as well, so that the server's state replaces the
    message within one poll.
- **Test gap:** no test aborts the response after the server commits (Playwright `route.abort()` after `route.fetch()`)
  and checks the wording and the next poll.
- **Confidence:** 85.

### B08-03: after a lost reply on Send ticket, the next registration is pre-filled with the previous customer's number and car (medium, stale draft / privacy)
- **Evidence:**
  - `draft.ts:10-14` is a module-level draft. `CustomerStage` saves every keystroke into it (`Register.tsx:50-54`) and
    starts from it (`:42`).
  - It is cleared only on a confirmed send (`Register.tsx:68`) or on sign-out (`ValetApp.tsx:65`). If the reply is lost
    (`:71-82`), the draft stays.
  - The next poll returns the registration the server did create (`console/valet.py:166, 192`). `Register` then
    unmounts `CustomerStage` (`Register.tsx:449`) and the valet continues with photos and parking.
  - On the next "Register car", `useState(readDraft)` restores the previous customer's phone, plate, make, model,
    colour and language.
  - The only guard is the read-back beside Send (`Register.tsx:124-132`).
- **Scenario:**
  - Ticket #014 is sent in a dead spot, and the app says "not applied" (B08-02). The poll then shows #014 at stage 2,
    and the valet parks it.
  - For the next car the form already holds #014's number. The valet types the new plate and taps Send.
  - The new ticket goes to #014's customer. That person now holds a valid WhatsApp ticket for someone else's car, which
    is exactly what the code-free handover check compares (ADR-0014). The real owner gets nothing.
- **Cost:** a ticket to the wrong person, a credential for another customer's car, and a customer number shown to the
  next registration.
- **Fix:**
  - Clear the draft whenever the server shows a live intake for this valet (in `Register` when `work.intake` appears),
    not only on a confirmed reply.
  - Optionally, keep the draft keyed to the idempotency key of its send, and clear it when that send is replayed or a
    new intake id appears.
- **Test gap:** no test of a lost reply on `/api/valet/intake` followed by a second registration.
- **Confidence:** 75. The defect is certain; a valet overlooking the pre-filled number is the uncertain part.

### B08-04: the alert sound can show "on" while it cannot play (medium, silent failure)
- **Evidence:**
  - **After a reload:** the choice persists (`sound.ts:6-12`) and the toggle reads it (`ValetApp.tsx:21`), but the
    `AudioContext` is only created inside a tap by `setSound(true)` (`sound.ts:20-23`). After a reload, `chime()`
    creates it from a poll effect (`sound.ts:29`), outside any user gesture.
    - Browser autoplay rules create a context made without a user gesture in the `suspended` state, and only a
      `resume()` after a gesture is guaranteed to start it.
    - `chime()` never calls `resume()`, and it reuses that context (`context ??=`). Nothing else in the app resumes it
      after a reload; only toggling the sound off and on does.
    - Whether a later `start()` after a tap revives it varies by browser, which is not verified here. iOS Safari needs
      the explicit resume.
    - Until then, chimes schedule oscillators on a stopped clock. The empty `catch` (`:43-45`) hides nothing, because
      nothing throws.
  - **Storage blocked:** `setItem` failing is said to keep the choice "until the page closes" (`sound.ts:17-18`). Yet
    `chime()` checks `soundEnabled()`, which reads storage again and returns `false` (`:8-10`, `:27`). The toggle shows
    "Alert sound: on" from React state (`ValetApp.tsx:57-59`), and no sound ever plays.
- **Scenario:** a valet turns the sound on at the start of a shift and keeps the phone in a pocket. The phone reloads
  the page after sleeping, or the app is reopened. Offers handed to them, and new requests, arrive silently while the
  menu says the sound is on.
- **Cost:** ADR-0011 says the sound is never the only signal, but a toggle that claims "on" invites reliance on it.
  Handed offers lapse and come back to the list.
- **Fix:**
  - Keep the on/off state in a module variable, with storage only as persistence.
  - In `chime()`, call `context.resume()` and skip if the state is not `running`.
  - After a reload, show "tap to enable sound" until a user gesture has resumed the context, for example by resuming
    on the first `pointerdown` anywhere.
- **Test gap:** none. A unit test with a fake `AudioContext` in the `suspended` state would catch it.
- **Confidence:** 75. The storage path and the missing `resume()` are certain from the code; how each browser treats
  a context created outside a gesture is cited, not tested here.

### B08-05: photo failures — files the server refuses, a refusal with no text, a possible blank image, and unrevoked previews (medium, error handling)
- **Evidence:**
  - **Fallback to files the server refuses:** `preparePhoto` returns the original file whenever decoding fails
    (`photo.ts:15-17`). That covers HEIC/HEIF on Chrome for Android, where Samsung's "high efficiency pictures" setting
    is common, and very large camera files.
    - The original keeps its own type even though it is named `car.jpg` (`client.ts:102`).
    - The server allows only JPEG, PNG and WebP up to 10 MB (`settings.py:247, 251`; `media.py:93-99`).
  - **No text for some refusals:** `media_type_not_allowed` has no `error_`/`verror_` key (checked by script), so
    `verror` falls back to "The action could not be completed." (`strings.ts:884-887`, `:492`). The same applies to
    the intake refusals `not_intake_owner`, `parking_not_started` and `photos_after_parking` (`intake.py:58`, `:317`,
    `:374`).
  - **Possible blank image:** `canvas.getContext("2d")?.drawImage(…)` (`photo.ts:12`) skips the draw when
    `getContext` returns `null`, which iOS does when the canvas-memory limit is reached. It then encodes and uploads an
    empty canvas as the car's intake photo.
  - **Previews never released:** `URL.createObjectURL(file)` (`Register.tsx:345`) is never revoked, and `Upload` keeps
    the full `File` in state (`:315`). Each original stays referenced for the life of the page.
- **Scenario:** a valet's phone saves HEIF. Every photo fails with "The action could not be completed", so Start parking
  never appears. The supervisor must grant an intake exception for a car that could have been photographed.
- **Cost:**
  - Blocked registrations.
  - Intake evidence that may be blank without anyone knowing.
  - Memory growth over a long shift on low-end phones.
- **Fix:**
  - Re-encode when decoding fails, or refuse before upload with a specific message ("This camera format is not
    supported — switch the camera to JPEG / Most compatible").
  - Check `file.size` and `file.type` against the server's limits before uploading.
  - Treat a `null` 2D context as a failure.
  - Add `error_media_type_not_allowed` and the three intake codes in both languages.
  - Revoke each object URL when its upload is done or the stage unmounts.
- **Test gap:**
  - No test uploads an unsupported type through the app.
  - No unit test of `preparePhoto` with a failing decode or a `null` context.
- **Confidence:** 80. The missing string and the unrevoked URLs are certain; the HEIF and blank-image paths depend on
  the device.


### B08-06: TicketPanel sends commands to the ticket in the URL while it may be showing another ticket (medium, wrong-target mutation)
- **Evidence:**
  - `ActionForm` posts to the `ticketId` prop (`TicketPanel.tsx:179`), not to the ticket it displays (`data.id`,
    `schema.ts` `TicketDetail.id`).
  - The panel is not keyed by ticket (`pages/Live.tsx:266`).
  - Its `usePoll` ignores neither stale nor out-of-order responses (B07-02, `usePoll.ts:14-34`). A response for the
    previous ticket that lands after the switch therefore sets `data` to ticket A while `ticketId` is B. It stays until
    the next 5 s tick.
  - In that window the header shows A's number (`TicketPanel.tsx:331`), the facts and actions are A's, and every form
    posts to B.
- **Scenario:** on a tablet, a supervisor opens #021, then taps #034 in the list beside it. #021's slow poll lands last.
  The panel shows #021, and the supervisor opens "Correct guest number" and sends. The correction is applied to #034:
  that customer's link is revoked and a ticket is sent to #021's corrected number.
- **Cost:** a mutation on the wrong ticket, with the wrong ticket's number on screen. Correct-phone, cancel, withdraw
  and hold are all affected.
- **Fix:**
  - Key `<TicketPanel key={ticketId}>`.
  - Send commands to `data.id`.
  - Render the actions only when `data.id === ticketId`.
  - B07-02's generation guard fixes the root cause.
- **Test gap:** no test switches tickets with a delayed response for the first one.
- **Confidence:** 75. It depends on the B07-02 ordering race; the wrong-target wiring itself is certain.

### B08-07: the only error boundary turns any rendering bug into "check the connection", logs nothing and never resets (low, error handling)
- **Evidence:**
  - `ChunkBoundary` uses `getDerivedStateFromError` with no `componentDidCatch` and no reset (`ChunkBoundary.tsx:5-14`).
    It catches every error in its subtree, not only failed chunk loads.
  - At the root (`App.tsx:45-49`) its fallback is `LoadFailed`: "Could not load data. Check the connection and try
    again." (`strings.ts:447`).
  - Inside the map (`Location.tsx:85`) it shows "map unavailable" permanently.
  - There is no `console.error`, reporting hook or `componentDidCatch` anywhere in `apps/web/src`.
- **Scenario:** a value the client does not expect makes the valet app throw during render, for example
  `Intl.DisplayNames` missing in an old WebView (`PhoneField.tsx:30`). The valet is told to check the connection,
  reloads, and gets the same screen. Nobody can see why.
- **Cost:** programming errors are mislabelled as network problems and are invisible to developers.
- **Fix:**
  - Distinguish a chunk-load error (`TypeError` or "Failed to fetch dynamically imported module") from other errors.
    Use separate copy ("Something went wrong — reload; tell the supervisor if it repeats").
  - Report errors to the server or console from `componentDidCatch`.
  - Allow a reset.
- **Test gap:** none.
- **Confidence:** 85.

### B08-08: car entry drops typed text and loses the colours when the list fails (low, data entry)
- **Evidence:**
  - **Typed text discarded on blur:** `onBlur={() => setQuery(null)}` (`Combobox.tsx:86`). Only a pick or Enter
    keeps typed text (`:53-57`, `:66-68`).
  - **Optional model:** a model typed but not picked (for example "Camry", then a tap on a colour) is silently dropped,
    and the registration goes through without it (`carBody`, `VehicleFields.tsx:30-33`).
  - **Required make:** a make typed but not picked comes back as `vehicle_make_required` (`vehicles.py:65-67`).
  - **Colours:** they come only from the catalogue response (`VehicleFields.tsx:87`). When the list fails, the "Colour"
    fieldset is empty, although the comment says a failed list never blocks the valet (`:65-66`). Colour is optional,
    so this is a loss, not a block.
- **Scenario:** a valet types the model and moves on. The ticket, the open list and the handover card show no model.
- **Cost:** less identifying detail on the car, silently.
- **Fix:**
  - On blur, keep a non-empty query that matches exactly one option, or keep it as typed (marked as not from the list).
  - Embed the 14 colour codes in the client, so they do not depend on the catalogue fetch.
- **Test gap:** no test blurs the model field after typing.
- **Confidence:** 85.

### B08-09: a stale duplicate warning confirms a plate it never checked (low, validation)
- **Evidence:**
  - The duplicate notice is cleared only by a successful send (`Register.tsx:69`); editing the plate does not clear it.
  - "A different car — register it" calls `send(true)` with the current form (`:116`). On the server,
    `confirm_duplicate=True` skips the check altogether (`intake.py:247-249`).
  - The same applies to corrections (`Register.tsx:185, 220-229`; `intake.py:223-225`).
- **Scenario:** a valet types ABD 123 and gets the duplicate warning for #012. They fix a typo to ABD 128 and tap the
  still-visible "register anyway". ABD 128 is also active (#019), but no warning is shown and the duplicate is
  recorded as confirmed.
- **Cost:** a duplicate registration recorded as deliberately confirmed. The audit says `duplicate_confirmed`.
- **Fix:** clear `duplicate` whenever the plate changes. Optionally, send the plate key the confirmation applies to,
  and refuse a mismatch on the server.
- **Test gap:** none.
- **Confidence:** 85.

### B08-10: an earlier GPS pin is still submitted after a later failed or coarse fix that says "it will not be saved" (low, location truth)
- **Evidence:**
  - The pin is set only for a good or approximate fix (`Location.tsx:112-117`). Nothing clears it when a later
    `locate()` ends in `too_coarse`, `stale`, `denied` or `unavailable` (`:39-49`).
  - The screen then shows both the old pin, "Pin from this device ±12 m" (`:159-164`), and the new warning "Position
    too approximate; it will not be saved" (`:131-137`; `strings.app.ts:530`).
  - `submit` sends the old pin (`Location.tsx:125-128`).
- **Scenario:** on a move, the valet taps "Use my location" beside the car at its old spot, drives it to the basement,
  and taps "Locate me again". There is no usable fix there. The old spot's coordinates are saved as the car's new
  place, together with the new zone and spot.
- **Cost:** a confirmed-looking pin that points to the previous place. ADR-0013 allows only confirmed pins.
- **Fix:** clear any `gps` pin when `locate()` starts. A placed pin (`source: "pin"`) can stay.
- **Test gap:** no test of a second fix after a first good one.
- **Confidence:** 80.

### B08-11: a failed maps-config fetch is cached as "not configured" for the page's life (low, error handling)
- **Evidence:**
  - `configOnce ??= api.mapsConfig().catch(() => ({ configured: false, … }))` (`Location.tsx:24`) caches any failure:
    offline, 5xx, or 403 after B08-01.
  - The map then says "The map is not set up yet" (`:72`; `strings.app.ts:541`). It should say "could not load", and
    it is never retried until a reload.
  - Related: the server reports `configured` from the key alone (`views_valet.py:109-110`). With a key but no Map ID,
    the client silently uses `"DEMO_MAP_ID"` (`ParkingMap.tsx:25`), although ADR-0015 expects the owner to supply both.
- **Scenario:** a valet opens the parking stage during a network blip. For the rest of the shift the map is reported as
  not set up, and an admin checks a configuration that is correct.
- **Cost:** wrong diagnosis. A map that works is never offered again.
- **Fix:**
  - Clear `configOnce` on failure, as `useCatalogue` does (`VehicleFields.tsx:22`), and show `mapUnavailable` with a
    retry.
  - Have the server report `configured` only when both values are set, or show the missing Map ID.
- **Test gap:** none.
- **Confidence:** 90.

### B08-12: after a confirmed command, the screen can keep the old step for up to one poll (low, stale state)
- **Evidence:**
  - `refresh()` is single-flight: it returns the request already in flight (`useWork.ts:19-20, 35`).
  - `useAction` awaits it after a success (`useAction.ts:24`), as does `CustomerStage` (`Register.tsx:70`). If a poll
    started before the command, its pre-command answer is what renders.
  - **Register:** `CustomerStage` keeps its own filled-in state (`Register.tsx:42`). After `clearDraft`, the filled form
    and an enabled "Send ticket" stay on screen.
  - **Second taps then get confusing refusals:**
    - tapping another row's "I'll bring it" gives `busy` (`dispatch.py:202-203`): "You have a car still in progress";
    - Start over again gives a 404, "Not found or outside your scope";
    - Send again is refused as `busy` by `register_vehicle` before any duplicate check (`intake.py`
      `register_vehicle`, `holds_registration`), so the valet reads "You have a car still in progress. Finish it first."
      right after a successful send.
- **Scenario:** a valet takes a car, and for up to 3 s the open list still offers "I'll bring it" on every row.
- **Cost:** stale controls right after a confirmed action, and refusals that make a success look like a failure.
- **Fix:**
  - Have `refresh()` start a new request when the in-flight one began before the caller's command, for example with a
    generation counter: `refresh({ after: true })` chains a fresh poll.
  - Disable the triggering control until that fresh poll lands.
- **Test gap:** none. This needs a delayed GET in Playwright.
- **Confidence:** 80.

### B08-13: stale, wrong or dead copy and leftovers (low, copy/maintenance)
- **Evidence:**
  - **Collection codes, removed by ADR-0014:**
    - `customerOutage` says "tickets and codes are not arriving" (`strings.app.ts:645`; Arabic `:287`; shown on
      Operations at `Live.tsx:218`).
    - `action_correct_phone_hint` says "Old links and codes are revoked … must be confirmed in person"
      (`strings.ts:516`; `:103`). Since ADR-0013 confirmation is optional, and since ADR-0014 there is no code in the
      app.
  - **Fixed minutes on configurable alerts:** `wait_warning` reads "over 4 min" and `wait_critical` "over 6 min"
    (`strings.ts:862`; Arabic `:851`). The thresholds are settings from 30 to 7200 s and from 60 to 14400 s
    (`config.py:15-16`; defaults 240/360 at `dispatch.py:41-42`). After an admin changes them, the alert names the
    wrong time.
  - **Dead or contradictory keys:**
    - `error_last_super_admin` is dead: the server emits `last_admin` (`staffdir.py:180`).
    - About 50 UI keys are never referenced (checked by script). They include removed-feature copy: `vehicleField`,
      `vehicleHint`, `vehicleDescriptionHint` ("Required when there is no plate"), `confirmNumber`, `editNumber`,
      `ticketSent`, `startParkingTitle`/`Hint`, `becomeAvailable`, `outageBanner`, `loginOptional`.
  - **Photo exception:** `photosExcepted` is never shown. After a supervisor's photo exception the read model goes
    straight to `start_parking` (`console/valet.py:47-49`), and the valet sees "0 / 4" with "After the four photos,
    start parking" (`Register.tsx:352-353, 380`).
  - **Colour refusal under the make:** `vehicle_colour_invalid` is matched by `MAKE_CODES` and shown under the Make
    field (`Register.tsx:35, 78`).
  - **Raw audit codes:** the ticket timeline prints raw audit codes such as `dispatch.handed` in both languages, and
    drops the actor the server sends (`TicketPanel.tsx:416`; `live.py:245`).
  - **Plate leftovers:** `PlateKind` still includes `"NONE"`, and `reason` is carried but never sent
    (`PlateField.tsx:4-6`; `Register.tsx:179, 289`).
- **Cost:**
  - Staff are told about codes that do not exist.
  - Delay alerts state the wrong threshold.
  - Dead copy misleads maintainers, and one Arabic screen shows English codes.
- **Fix:**
  - Reword the two code strings.
  - Render the alert threshold from `timings`, or use "Request late" and "Request very late".
  - Delete the unused keys and the plate leftovers.
  - Show "Photos excused by the supervisor" from a read-model flag.
  - Route `vehicle_colour_` errors to the colour fieldset.
  - Translate the timeline actions and show `actor`.
- **Test gap:** no lint for unused string keys (Knip does not see object keys).
- **Confidence:** 90.

### B08-14: styles — weak focus ring on the plum bars, operational text below 14 px, a three-column control with two options, dead rules (low, accessibility/CSS)
- **Evidence:**
  - **Focus on plum:** the global focus ring is purple `#62429B` (`styles.css:24`). On the plum bars (`#251B35`;
    `:53-55`, `:258-259`) that is about 2.2:1, under the 3:1 needed for focus indicators.
    - Only `.on-dark` switches to white (`:25`).
    - The topbar `.brand` link and `.nav-link`s (`Shell.tsx:34, 40`) and the valet menu `summary`
      (`ValetApp.tsx:55`; `styles.css:268`) do not have it.
    - DESIGN.md: "On dark surfaces use a light contrasting focus ring."
  - **Text below 14 px:** DESIGN.md says "Do not shrink operational copy below 14 px". Yet:
    - `.tag` (Late / Very late / You parked it on the open list) is 12 px (`:618`);
    - `.thumb-state` (Uploading… / Try again) is 12 px (`:343`);
    - `.q-late` is 12 px (`:505`);
    - the stage labels are 13 px (`:418`), as are the zone names (`:328`), the plate hints (`:430`), the "venue
      centre — not the car" caption (`:471`) and `.combo-secondary` (`:647`).
  - **Plate kind control:** `.plate-field .segmented` still has `repeat(3, …)` (`:447`) for the two options left since
    ADR-0015 (`PlateField.tsx:54`). At 360 px, "Other plate" wraps beside an empty third slot
    (`docs/evidence/screens/en/360-valet-register.png`).
  - **Dead rules:** `.code-input` (the removed code, `:314-315`), `.progress*` (the six-step intake, `:331-335`),
    `.otp-uri` (the removed second-factor URI, `:171`) and `.pair` (`:329`, `:401`) have no users.
  - **Duplicate `.swatch`:** the rule at `:653` overrides the chart's legend swatch at `:553`.
- **Cost:** keyboard users lose their place on the bars. Late tags are hard to read in venue lighting. The plate
  control looks as if an option is missing.
- **Fix:**
  - Add a light ring for `.topbar :focus-visible` and `.valet-bar :focus-visible`.
  - Raise those sizes to 14 px.
  - Use `repeat(2, …)`.
  - Delete the dead rules, and scope the chart swatch (`.legend .swatch`).
- **Test gap:** the Playwright suite has no focus-visibility or minimum-size assertion.
- **Confidence:** 85.

### B08-15: names that assistive technology does not get (low, accessibility)
- **Evidence:**
  - **Chart hit areas:** the focusable rects with `aria-label` sit inside `<svg role="img">` (`ActivityChart.tsx:53,
    80-85`). Children of `img` are presentational, so the labels are not exposed. The tooltip's `role="status"` and the
    table are the only way in.
  - **`aria-label` on elements without a role:** the offer badge on the My work tab (`ValetApp.tsx:88`) and the plate
    preview `div` (`PlateField.tsx:32`) carry `aria-label` without a role. Those names are not announced, so a
    screen-reader user on Register is never told that an offer is waiting.
  - **Pin clear button:** it is always labelled "Remove: Pin placed on the map", even for a GPS pin
    (`Location.tsx:165-166`).
- **Cost:** offers and per-hour figures are not announced to screen-reader users.
- **Fix:**
  - Drop `role="img"` on the chart (use `role="group"` with a label), or make the hit rects non-focusable and rely on
    the table.
  - Give the badge `role="status"` or visually hidden text inside the link.
  - Label the clear button by the pin's source.
- **Test gap:** no axe or announcement checks on these screens.
- **Confidence:** 80.

### B08-16: smaller swallowed or unrecoverable errors (low, error handling)
- **Evidence:**
  - **Sign-out:** a failed `logout` is swallowed before navigating to `/login` (`ValetApp.tsx:64-68`;
    `Shell.tsx:54-57`). With the session still valid, `App` sends the person straight back to their home
    (`App.tsx:35`), with no message that sign-out failed. On a phone shared between shifts, the next valet works under
    the previous valet's account unless they notice the name.
  - **People list:** a failed people poll is silent (`TicketPanel.tsx:301`). The "Responsible valet" and "Who verified"
    selects are just empty (`:221-225`), with no "could not load".
  - **RelayPhoto:**
    - It keeps one key until a success (`TicketPanel.tsx:114, 121-122`). After an `idempotency_mismatch` (409, for
      example a different file after a lost reply), every retry repeats the mismatch until the form is reopened. The
      multipart fingerprint includes the file name (`common.py:142`).
    - It never clears the file input after a success (`:135-136` against `:123`), so a second Submit says "Check the
      required fields".
    - It uploads originals without the resize used for valets (B08-05).
- **Cost:** small, but each leaves staff with no correct next step.
- **Fix:**
  - On a logout failure, show "Could not sign out — try again".
  - Show `LoadFailed` in place of an empty select.
  - Renew the RelayPhoto key on `idempotency_mismatch`, as `ActionForm` does (`:183`), and reset the input.
- **Test gap:** none.
- **Confidence:** 85.

### Related to earlier findings (no new id)
- **B07-02:** TicketPanel uses `usePoll` (`TicketPanel.tsx:300-301`). Its wrong-target consequence is B08-06.
- **B07-09:** the hook-number and staff-id fields of `ActionForm` use `Number(v)` (`TicketPanel.tsx:174-175`), so
  Arabic-Indic digits in "Withdraw with custody", "Record new location" and "Record parked" become `NaN`. The valet's
  `LocationPicker` does normalise (`Location.tsx:121`).
- **B07-12:** the reconcile-handover time label uses `currentZone()` (`TicketPanel.tsx:212`).

## 3. Verified correct

- **Idempotency:**
  - `useAction` keeps a key across offline and 5xx failures and renews it after a success, any 4xx or
    `idempotency_mismatch` (`useAction.ts:15-30`).
  - `CustomerStage` and `useCorrection` key on the exact body (`Register.tsx:61-62, 148-149`).
  - The server stores only successes, scoped by staff and path (`common.py:132-157`). Concurrent duplicates are settled
    by the unique record (`idempotency.py:24-33`).
  - Photo retries replay: the multipart fingerprint is `{"photo": ["car.jpg"]}` (`common.py:142`, `default=str`;
    `client.ts:102`).
- **Never optimistic:** every valet screen changes only from a server answer. "Parked #NNN" is set in `after` only once
  the command has succeeded (`Register.tsx:461-462`).
- **Offer acknowledgement (ADR-0012):**
  - It is a POST, sent only while the card is visible and the offer unshown (`TaskCard.tsx:97-107`), and retried after
    polls.
  - `GET /api/valet/work` is a pure read (`views_valet.py:94-100`).
  - The countdown uses the server's clock offset (`useWork.ts:23`; `TaskCard.tsx:20`).
- **The open list (ADR-0014):**
  - One key per request (`MyWork.tsx:71`).
  - The take outcomes `request_taken`, `busy` and `not_available` have valet wording, and a 409 refreshes.
  - "You parked it" is a mark only.
  - Late and very late are shown in words.
  - The chime sounds only for a valet who can take a request (`ValetApp.tsx:35`).
- **Handover without a code:** no collection-code UI anywhere in the valet app. Deliver is disabled by
  `handover_blocked` (`TaskCard.tsx:154`), and the server refuses `blocked` → `handover_blocked`
  (`views_valet.py:303-304`). The card shows the ticket number and the plate with the car (`console/valet.py:103`).
- **Corrections and Start over (ADR-0014):**
  - The phone correction is shown only before Start parking (`Register.tsx:236`).
  - Start over needs a listed reason and the keys-back confirmation, and restores the car to stage 1 without the
    number (`:282-290`).
  - A legacy `NONE` plate opens as "other plate" (ADR-0015).
- **Plate and phone entry:**
  - The 17-letter set and its variants match ADR-0013, and the preview shows only the script that was typed.
  - The preview is LTR with the digits on the left (`styles.css:456-457`).
  - The phone field never decides validity, and the read-back is isolated LTR (`PhoneField.tsx:57-58`).
  - **What is sent matches what is shown:** the raw letters and digits are sent, and the server folds the same keyboard
    variants. `core/plate.py:18` has `أ إ آ ٱ → ا`, `ي → ى`, `ه/ھ → هـ`, the same set as `PlateField.tsx:12`. The server
    strips a superset of separators (`core/plate.py:19`, which adds the bidi controls) and normalises digits
    (`:55`, `:68`). The client preview can only warn more often than the server refuses, never less.
- **Long labels at 360 px:** "Cancel the ticket and start over" and "Send the ticket to this number" fit inside their
  buttons despite `.btn { white-space: nowrap }` (`styles.css:37`; `en/360-valet-start-over.png`,
  `en/360-valet-correct.png`). The "Use my location (beside the car)" button is hidden behind the fixed tab bar in
  `en/360-valet-park.png`, so it was not checked.
- **Location never invented:**
  - The venue centre is labelled "not the car" and is never submitted; only a confirmed pin is
    (`Location.tsx:84, 125-128`).
  - Thresholds follow ADR-0013 (30 s, 50 m, 150 m).
  - Geolocation is only on a tap, and denied, unavailable and insecure states are explained.
  - The map loads lazily with the key fetched at run time, and the marker has no customer identifier.
  - The catalogue cache clears on failure and offers a retry (`VehicleFields.tsx:19-23`).
- **Polling:**
  - Single-flight, polled only while visible.
  - Refreshes on `visibilitychange`, `focus` and `online`; the `offline` event marks the connection as lost
    (`useWork.ts:38-56`).
  - Sound is never played while hidden, because no poll runs.
- **TicketPanel:**
  - Every action `console/live.py:124-200` can return has a form (`ACTIONS`, plus `relay_intake_photo`).
  - Required fields are checked, and destructive actions are styled.
  - Customer text is rendered as text.
  - The revealed number lives only in component state.
  - `wa.me` and `tel:` links are built from the server's number.
- **Message status:**
  - Every `msg_*` status exists in both languages.
  - "Not delivered — supervisor told" is true: `FAILED` and `DEAD` both reach `guest_messages._failed`, which raises
    `guest_message_failed` (`messaging/status.py:35`, `outbox.py:168-169`).
  - "4 photos" matches the server constant `REQUIRED_PHOTOS` (`console/valet.py:108`).
- **Strings:** `en` is typed `Record<StringKey, string>`, so the two languages cannot drift in keys. `role_*` lists only
  VALET, SUPERVISOR and ADMIN (ADR-0011).
- **Security:**
  - No `dangerouslySetInnerHTML`, `innerHTML` or `eval`.
  - The valet sees a masked phone only.
  - The maps link carries coordinates only.
  - No secret is built into the bundle, since the Maps key is served at run time.
  - The re-encoded JPEG drops EXIF, including GPS.
- **ActivityChart:** draws only recorded hours, says so below two hours, runs time left to right in both languages, and
  offers a table.
