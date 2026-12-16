# Progress log

Newest first. Status vocabulary: PASS / PASS (SIMULATED) / FAIL / BLOCKED / NOT RUN. Results obtained with the local fake WhatsApp transport are **SIMULATED** and are not real integration evidence.

## 2026-12-17 — A card whose hook holds an earlier project's key is refused at registration

- **Found (owner's phone):** car #001 was refused at parking: hook 1 at the place still held the key of #001 from an
  earlier project (keys stay until released; card numbers are checked per project).
- **Change:** registration (valet or supervisor) refuses that card at once, naming the car and project; parking's
  refusal names the car too; messages say the admin releases it under «سيارات متبقية». ADR-0026 amendment.
- **Checks:** backend suite PASS (2 new tests, 2 updated to the earlier refusal).

## 2026-12-16 — The supervisor takes cars in at the entrance; valets park them from a waiting list (ADR-0031)

- **Supervisor:** «تسجيل سيارة عند المدخل» on the live page: number, card, plate and car; several in a row. The
  customer gets their WhatsApp ticket at once; the car waits in «سيارات بانتظار الركن».
- **Valets:** «سأركنها» takes a waiting car (first tap wins), then photos, start parking, spot and key tag as usual.
- **Offer:** the supervisor offers a waiting car to a named valet; accept, decline or lapse back to the list.
- **Alert:** `valet.park_alert` to valets on shift (new templates `valet_park_alert` / `valet_park_alert_ar`, owner
  submits), only with its own switch `VALET_PARK_ALERTS` (off until both are Active). An offered car is not the
  valet's until they accept it.
- **Checks:** backend suite PASS (14 new tests); full browser suite PASS (SIMULATED WhatsApp).
  Real phones: BLOCKED.

## 2026-12-16 — Bookings that end after midnight are shown with their day

- **Website form:** the end is chosen after the start: the rest of that day, then «صباح اليوم التالي» up to noon, each
  under its real date.
- **Customer's WhatsApp summary and the Requests page:** an overnight end names its day, e.g. «2:00 ص (صباح الأربعاء 16
  ديسمبر)». Morning events (9 AM → 11 AM, 1 AM → 5 AM) stay on the same day.
- **WhatsApp form:** a new version of `infra/whatsapp/booking-flow.json` lists «صباح اليوم التالي» end times; the owner
  publishes it and sets `WHATSAPP_BOOKING_FLOW_ID` to it with `WHATSAPP_BOOKING_FLOW_NEXT_DAY=true` (BLOCKED until
  seen on a real phone).
- The rule itself was already right (an end at or before the start is the next day); what changed is that the
  customer and the team now see it. ADR-0029 amendment.
- **Checks:** backend suite PASS (new: overnight and morning cases, website and WhatsApp); browser tests
  `customer-page` and `front-desk` PASS (SIMULATED WhatsApp).

## 2026-12-16 — Valets enter their project; the project shows who did what (ADR-0030)

- **Valets:** the app opens on «اختر مشروعك» (open projects of their team), and «دخول المشروع» starts their own shift.
  - In a project, a bar at the top says «تعمل الآن في …», with «مغادرة المشروع» (refused while holding a car).
  - Supervisors can still start and end shifts.
- **Supervisors:** the live project page gains «من أنجز ماذا»:
  - everyone who worked there, those who left included, with what they handle now and the cars they registered,
    parked and handed over;
  - a car log naming who registered, parked, is bringing and handed over each car, and when.
  - It refreshes every 5 s.
- **Admins:** the dashboard shows the same rows and refreshes every 5 s, instead of 10 s and open shifts only.
- **Checks:** backend tests, and the roles and valet-app browser tests (desktop and phone): PASS.

## 2026-12-16 — Website bookings always hear the decision

- Confirming or declining a website booking now messages the customer on WhatsApp without marking it «تم التواصل»
  first. Before, a website customer got no answer when the team decided straight away.
- **Spam:** declining a website booking offers «طلب مزعج — اعتذر دون رسالة», for a junk request whose typed number may
  be a stranger's. It is audited.
- Website numbers never wrote to us, so these messages always go as templates: they need the four `booking_*`
  templates Active. BLOCKED until observed on a real phone.
- Backend tests: PASS.

## 2026-12-16 — Customer car messages stopped: their templates did not exist (fix)

- **Found (production data, read-only query):** from 2026-12-15 20:04 every customer message after a valet action
  (`guest.ticket`, `guest.parked_photo`, `guest.accepted`, `guest.car_ready`, `guest.delivered`) was refused by Meta
  with `http 404 code 132001` (template does not exist in that language). WhatsApp Manager had no `guest_*`
  templates. Earlier tests passed only because the test phones had written within 24 hours, so plain session
  messages were sent instead of templates.
- **Change:** each customer message is one template per language, as the booking templates: English under the
  plain name (`guest_delivered`), Arabic under `_ar` (`guest_delivered_ar`). Tests pin both names.
- **Owner:** submit the 16 templates ([guest-templates-checklist.md](staging/guest-templates-checklist.md)).
  Diagnostic query: [messages-not-arriving.sql](runbooks/messages-not-arriving.sql).
- **Also seen, not yet explained:** `frontdesk.welcome` replies since 2026-12-14 21:23 are reported "Message
  undeliverable" by Meta; the per-minute tick (`/readyz` worker `missing`) has never reached the database.
- **Arabic wording:** reworded twice for Meta's review (no diacritics or «»; nothing that reads like a code). The
  owner found the remaining cause was bold formatting: the variables are now bold (`*{{1}}*`) in both languages, in
  the app's texts and the checklist.
- **Rating form after delivery:** with `WHATSAPP_RATING_FLOW_ID` set, «تم تسليم مركبتك» ends with a Flow button
  (the same rating form as customer service): a rating and an optional note, recorded once on that ticket by its
  holder only; a poor rating's complaint carries the note. Template sends put the token on the Flow button
  (`sub_type: flow`). Without the Flow ID, the three buttons as before. New `Rating.note` (migration 0023).
- Backend suite: PASS. Real delivery: BLOCKED until the templates are Active and a test car is run.

## 2026-12-14 — Booking decisions reach the customer on WhatsApp (ADR-0020 amendment)

- **Confirmation:** turning a booking into a project sends the customer «تم تأكيد حجزك رقم B-…» with the project's
  date, time and place.
- **Apology:** declining sends an apology with the reference.
- **Delivery:** once each, in the request's language. WhatsApp bookings are always told; website bookings only
  after the team has marked them «تم التواصل» (their number was only typed). Inside the 24-hour window it
  is a plain message; after it, a Utility template.
- **In the app:** declining now asks for confirmation, and the project form says the customer will be told.
- **Checks:** backend tests and the front-desk and customer-page browser tests (desktop and phone): PASS. The tests
  show the confirmation arriving in the simulator (SIMULATED).
- **Owner action:** create four Utility templates (`booking_confirmed`, `booking_confirmed_ar`, `booking_declined`,
  `booking_declined_ar`). The exact text is in the onboarding guide, section C.
- BLOCKED until they are approved and observed on a real phone.

## 2026-12-14 — Customer page: "How it works" in words; dark empty box fixed

- **The dark box:** the video frame's class (`.lp-phone`) had the same name as the «جوالك خارج الخدمة؟» section,
  which turned that section into a tall dark box. The frame is now `.lp-device`.
- **New section:** "كيف تعمل الخدمة" follows the hero, with the four steps in words and what the organiser, the guests
  and the valet team gain. The video illustrates it and is no longer the only explanation.
- The hero line now speaks of speed.
- Customer-page and layout browser tests (desktop and phone): PASS. The full suite on main before this change
  (a4fe1db's code): 86 passed, 0 failed.

## 2026-12-14 — Video on the customer page (ADR-0021 amendment)

- A 46-second, phone-shaped video in Arabic and English replaces the ticket stub in the hero. It sells speed, in four
  steps: book on the website, drop-off at the door, request from the seat, ready before the door.
- It shows the guest's WhatsApp, the lock-screen notification and the valet app, using the product's own messages and
  card for a sample ticket. Music and interface sounds are synthesised.
- It starts muted, with Pause and Sound buttons, and does not autoplay under reduced motion.
- The source is `marketing/video`. Customer-page and brand-font browser tests (desktop and phone): PASS.

## 2026-12-14 — Requests page: counts on each tab, waiting conversations marked, red refusals

- Each tab shows how many wait for the team:
  - Customer service: the conversations whose last message is the customer's;
  - Car help and Booking requests: the new ones.
- The page opens on the first tab with something waiting. `#bookings` / `#carHelp` / `#conversations` open a tab
  directly.
- Waiting conversations come first, marked «بانتظار ردّك», with Open as the main button.
- The menu's count is the same sum, and updates as soon as something is answered.
- Reject request and «اعتذار عن الحجز» (was «اعتذار») are red. End conversation is outlined in red.
- New API fields: `conversations_waiting` and `awaiting_reply`. Backend tests and the front-desk, customer-page and
  roles browser tests (desktop and phone): PASS.

## 2026-12-14 — Booking form on the customer page, beside WhatsApp (ADR-0029)

- Under the page's WhatsApp booking button: «أو» and **Fill in the booking request here**, which opens a short form
  with the WhatsApp form's questions plus a mobile number. The customer gets a request number (B-…) on the page.
- It is recorded as the same booking request, marked «من الموقع · الرقم غير مؤكَّد» in Requests → Booking requests
  (migration 0022). Nothing is sent to WhatsApp; the team contacts the number.
- Limits:
  - 3 a day per number, counted apart from WhatsApp, so a typed number never blocks its owner's WhatsApp booking;
  - 5 per 15 minutes per address;
  - a hidden spam field.
- The WhatsApp booking is unchanged. Backend tests and the customer-page browser test (desktop and phone): PASS.
- The per-address limit is BLOCKED until `TRUSTED_PROXY_COUNT` is checked on the deployed server. With a wrong value,
  every visitor counts as one address.

## 2026-12-13 — Closing message and optional rating after customer service (ADR-0020 amendment)

- The customer now gets a thank-you with **Rate our service** and **Start over** when the team closes the
  conversation in the app (inside the 24-hour window), as well as when they tap End chat.
- Rate opens a one-screen form (`infra/whatsapp/rating-flow.json`, needs `WHATSAPP_RATING_FLOW_ID`): Excellent / Okay
  / Poor and an optional note. Without the ID: three buttons. Once per conversation, by its own number.
- The rating and note show on the conversation in Requests → Conversations. Migration 0021.
- BLOCKED until observed on a real phone (including whether Meta returns `flow_token` in the form's answer).

## 2026-12-13 — WhatsApp alerts to valets for new requests (ADR-0028)
- When a request joins the open list, the valets on shift in that project (available, not on a break) get a WhatsApp
  alert with an **Open the app** link. They still take requests in the app.
- During an open project, a valet who writes to our WhatsApp gets a staff reply instead of the customer menu, and
  their number can't be a customer's at their project.
- A valet whose own car we hold elsewhere keeps their ticket working.
- Alerts stay off until `VALET_WHATSAPP_ALERTS=true`. Owner action: create the `valet_request_alert` Utility
  template, and set the variable after approval. BLOCKED until observed on real phones.

## 2026-12-13 — Arabic valet alert under its own template name

- Meta moved the Arabic version of `valet_request_alert` to Marketing. Arabic alerts now use a separate Utility
  template, `valet_request_alert_ar`; English keeps `valet_request_alert`. New wording in both (bold title, ticket
  and place on their own lines), also used inside the 24-hour window. BLOCKED until both are Active and observed on
  real phones.

## 2026-12-13 — Free place search on the map (ADR-0027)
- **Suggestions while typing:** from Photon (free, OpenStreetMap data), inside Saudi Arabia, near the map's view.
- **Share links:** a Google Maps link from the app (`maps.app.goo.gl`) now sets the pin. The server reads the
  redirect without following it and without any Google API.
- **Fallback:** Nominatim, now Saudi-only.
- BLOCKED until a real share link is resolved on the deployed server.

## 2026-12-13 — Key tag = hook; Saudi plates in both rows (ADR-0026)
- **Parking:** the key field is now «رقم الميدالية», as at registration. The number must be the ticket's, or it is
  refused (`tag_mismatch`) with nothing saved. The key hangs on that number's hook, and the place's hook count no
  longer limits it. The same rule applies to moves and custody handovers. The supervisor's outage recording uses the
  tag as the ticket number.
- **Spot:** the field shows an example («مثال: 12 أو B-07»).
- **Plates:** typed in either script, stored and shown as both rows (`ا ب ح ١٢٣٤ | J B A 1234`), with the English
  letters mirrored as on the official plate. Letters not on Saudi plates are refused. The digital card draws it like
  a Saudi plate (white, black border, two rows, the «السعودية / KSA» strip; no emblem). Migration 0020 rewrites existing plates. BLOCKED until a real plate is checked at a venue.

## 2026-12-13 — Team from the project page; one photo minimum; photo storage error named (ADR-0025)
- **Project team card** on the live project page: admins and the project's supervisors add valets and supervisors
  and remove anyone not on shift.
- **Photos:** one photo is enough to start parking, and more can be added.
- **Production photo failure:** the R2 endpoint in Vercel still held the guide's `<…>` brackets. Uploads now
  report "photo storage not set up correctly" instead of a 500, and `/readyz` shows `photos`. The Vercel setting is
  the owner's to correct. BLOCKED until a real upload is seen.

## 2026-12-12 — Change and remove places and projects; the place's location for staff (ADR-0024)
- **Edit:** admins can now change a project's name and start time. Places were already editable.
- **Delete:** admins can delete a place or project. Empty ones are deleted for good; ones with history are archived
  (hidden, read-only, records kept, can be restored). The confirm dialog says which, before anything happens.
- **Location:** a project opens only in a place with a location. Valets see the place's map link on My work, and
  supervisors see it on Operations and the live project page.

## 2026-12-12 — WhatsApp: language first, Start over, no Cancel (ADR-0020 amendment)
- Every start asks the language, then shows the menu, which no longer has a language row.
- A finished request ends with **Start over** («ابدأ من جديد»), back to the language question.
- No Cancel in the middle of a request: the form and the one-message booking have no buttons, and car help keeps Back.
- BLOCKED until observed on a real phone.

## 2026-12-12 — Booking form as the booking path; digital car card (ADR-0020 amendment, ADR-0023)
- **Booking:** with `WHATSAPP_BOOKING_FLOW_ID` set, «احجز سلّمهم» opens the published form (Cancel only). A completed
  form is recorded at once, answered with its reference and what was understood, then an optional Send location request
  follows. No summary, Edit or Send. A completed form is never lost to an open customer-service conversation. Without
  the ID, the one-message chat booking remains.
- **Digital card:** "Your car is parked" now carries one image: the ticket number (the key tag's), plate, car in the
  customer's language and venue. There is no car photo (the owner's choice after the samples). It is drawn at send
  time (Pillow, with Arabic shaped by arabic-reshaper and python-bidi) and never stored. A number corrected after
  parking gets its own card. A forwarded card is accepted at handover.
- **Owner confirmed:** a sent form is recorded as is; the team corrects details when creating the project and calls
  the customer from Requests.
- **Printed customer card dropped:** the key tag stays, the registration field is now «رقم الميدالية», and Settings →
  Key tags prints tags only. The handover check is number and plate against the WhatsApp card.
- **BLOCKED until observed on real phones:**
  - the Flow end to end;
  - the card as a template header and as a session header, and its crop in the chat bubble;
  - re-approval of `guest_ticket` and `guest_parked_photo` with their new wording (to be edited only when no event is
    running).

## 2026-12-11 — Paired cards: key tag and customer card (ADR-0022)
- **Registration:** the valet must type the card number; it becomes the ticket number (WhatsApp, key tag and card all
  match). Cards are reused: a number is held only while its car is with us (partial unique constraint, migration
  0018); a number in use is refused with `card_in_use`.
- **Handover:** the valet matches the customer's card **or** their WhatsApp ticket, then the plate. The other
  processes are unchanged.
- **Printing:** Settings → Paired cards prints A4 front and back sheets: key tags 30 × 50 mm (30 per sheet), customer
  cards 86 × 54 mm (10 per sheet), with a QR code to sallimhom.app. Generated PDFs for 001–500 are under `print/`
  (git-ignored).
- **Tests:** 7 backend tests (tests/app/test_paired_cards.py); browser test helpers type card numbers; a print page test.

## 2026-12-11 — Customer page at the site root (ADR-0021)
- `/` now shows a customer page to visitors; staff still land on their screens, and sign in at `/login` (footer link).
- **Content:**
  - the brand line;
  - Madinah valet parking;
  - the real WhatsApp messages guests receive, on a ticket stub with a labelled sample number;
  - organisers book on WhatsApp;
  - phone switched off;
  - the registered name and registration number, with the official Saudi Business Center verification link from the
    certificate's QR code.
- **WhatsApp:** a large action (QR code beside it on desktop), a floating button on phones, and the public
  `GET /api/public/contact`.
- **Link previews:** og tags and image. The emblem and preview image are derived from the supplied logo; their
  provenance is in brand/assets/README.md.
- **Tests:** a backend test for the public endpoint; browser tests for the page and the floating button. The design
  detector found nothing; an independent design review followed.

## 2026-12-11 — Operations by project; places with a location; Places reorganised (ADR-0019 amendment)
- **Operations:** one card per open project, with live counts (parked, requests in progress, incidents). Admins see
  all projects; supervisors see their assigned ones. Each project is worked on its own page, with an "All projects"
  link back.
- **Places:** a list of places (parents), each opening a page with tabs: Projects (children, with New project),
  Details (with the location map), Zones and Defaults. A project's settings show "All places › place › project".
- **Location:**
  - A place cannot be added without a location: a two-step add (name and location, then key hooks and pickup point).
  - The map is Leaflet with OpenStreetMap tiles. Paste a Google Maps link, use "my current location", search, or
    tap the map.
  - A booking becomes a new place at the customer's WhatsApp pin.
- **Tests:** backend tests for the location requirement, moving it, the project counts and scope, and booking to
  place. Browser tests updated for the new layout, plus a new one: add a place with its location, a project inside
  it, the Operations card, back.

## 2026-12-11 — Front desk v2: booking form, location, menu with second lines, Back and Cancel
- **Real WhatsApp works.** The owner fixed the Meta webhook subscription, and messages now reach `/webhooks/whatsapp`.
  - Before the fix, Vercel logs showed no request from Meta at all; the only 403s were my own probes.
  - The owner then reported a confirmed booking missing from the website. The code path checked out: the booking
    page exists in the deployed bundle, and the booking is saved on Send. The cause is still open: it may simply have
    been hard to find (Requests → Booking requests). The owner's view is that the website needs a usability redesign.
- **Built:** ADR-0020 amendment and design doc.
  - The booking form as a WhatsApp Flow (`infra/whatsapp/booking-flow.json`; a test keeps it identical to what the
    code sends and reads).
  - WhatsApp's Send location request; inbound location and Flow replies parsed.
  - Shared pins stored, with Open in Google Maps on bookings and car help.
  - The menu is a list with second lines ("اطلب سيارتي" / "جوالي خارج الخدمة").
  - Back and Cancel and progress on every question; End chat for customer service.
  - B-/H- references told to the customer and shown to the team.
  - The convert form takes its start time from the booking.
  - The simulator can send a sample pin and a sample form.
- **Tests:** 24 new backend tests (tests/messaging/test_front_desk_v2.py), the existing front-desk tests updated, and
  the e2e booking test rewritten for the form path, plus a Back and End chat test.
- **BLOCKED:** the Flow, published and validated in Meta's Flow Builder (onboarding A12); the location request and
  list second lines on a real phone.
- **Choice made in the build:** the form fills in only the typed fields again on Edit. An empty or stale value in a
  list or the calendar could stop a Flow from opening.

## 2026-12-11 — Pre-push review: five independent reviewers, fixes
- **Reviewers (read-only, each given only what it needed):**
  - backend file by file;
  - cross-file connections;
  - frontend;
  - feature and business, against the owner's own words;
  - security.
- **Security:** no exploitable issue. The controls were traced to specific lines.
- **Fixed, with 27 new tests:**
  - **Front desk:** ticket holders could not complete the front-desk flows; unfinished steps never expired; phone-less senders shared one conversation; echoes claimed the customer window.
  - **Phone died:** unmatched requests alerted nobody.
  - **Races and limits:** move ticket and convert booking could race; a reply could be sent twice; bookings and car-help requests were unlimited.
  - **Data:** retention used the wrong date and kept reply texts; failed front-desk replies were invisible.
  - **Wording and timings:** company wording did not apply to bot messages; a company timing change could break a place's limits.
  - **Staff accounts:** a promoted valet kept an 8-character password; number-shaped sign-in names could never sign in; a retried Add person ignored a new password.
  - **Zones:** two open projects at one place could share an extra zone code, and the retired valet channel used place zones.
  - **Screens:** forms remounted and lost "Saved"; the message editor jumped back; dates could show Hijri and the browser's zone; double taps; long messages overflowed; the own-password message was wrong; Arabic back arrows pointed the wrong way; screen-reader labels; a Requests list that kept polling.
  - **New on screen:** an identity-check box, a password field on promotion, a warning for a project with no team, and parked-car counts per zone.
- **Docs:** the leftovers of the removed second factor and setup codes were cleaned (Makefile, README, staging steps, test plan, traceability, runbooks, comments).
- **Not changed (older code, noted for later):**
  - photo-storage errors reported as "not found";
  - a valet-list query per open request;
  - an inbox row that cannot be rebuilt stalls the inbox.
- **Checks:**
  - Backend: 1020 passed.
  - Lint, types, contract and dead code: clean.
  - Browser suite: 69 passed, 33 skipped by design, 0 failed. WhatsApp results are SIMULATED.

## 2026-12-11 — WhatsApp front desk (ADR-0020)
- **One number, a front desk:**
  - A wa.me link and QR with a ready message (Settings → WhatsApp) leads to a language choice, then a menu.
  - The menu offers **Book Sallimhum**, **My phone died**, **Customer service**, and **Request my car** for ticket
    holders.
  - Menus of more than three options go as WhatsApp lists. "menu"/"القائمة" works at any time; unfinished steps
    expire after 24 h.
- **Bookings:**
  - Collected step by step: name, event type, place, date, start and end, expected cars, notes. The customer sees a
    summary and taps **Send**.
  - Admins mark a booking contacted or declined, or **Create project** in an existing or new place.
- **Phone died:**
  - The place, original number and plate find the active ticket, and the project's supervisor is alerted. The car is
    never requested from the claim.
  - **Move ticket to this number** (after checking the person) reissues the ticket to the new phone.
- **Customer service:**
  - A conversation opens and the bot stays quiet for that number.
  - Admins and supervisors reply from **Requests**, only inside WhatsApp's 24-hour window; otherwise they call.
  - Replies typed in the WhatsApp Business app (coexistence) are parsed from `smb_message_echoes` and shown. Turning
    coexistence on needs a Meta partner: **BLOCKED** until observed.
- **Retention:** finished front-desk records lose numbers, names and texts after the guest-contact period.
- **Checks:**
  - Backend: 994 passed (68 new since places and projects).
  - Browser suite: 69 passed, 33 skipped by design, 0 failed. This includes the support journey through the
    simulator and a booking turned into a project.
  - Lint, types, contract and dead code: clean.
  - Every WhatsApp result is SIMULATED.
- **Not pushed** (with places and projects), at the owner's request.

## 2026-12-11 — Places and projects (ADR-0019); password-only sign-in (ADR-0018)
- **Places and projects** (owner: "projects inside a place, like a parent and sub-sections"):
  - A place holds the key board, the time zone, its zones and the default pickup point, timings and message wording.
  - Each project (operation) follows its place, except what is changed for that project:
    - its own team, copied from the last project at that place when created;
    - extra zones for that project only, and place zones hidden in it;
    - its own pickup point, timings and wording, each with a reset back to the place.
  - Zones can be renamed and turned off or on, never deleted; cars already parked keep their zone.
  - Admins can add more places.
  - Every server-side parking, move and outage entry checks the project's zones.
  - Timings and wording resolve company ← place ← project.
- **Password-only sign-in** (merged as PR #5, live): admins give and change every password; no second factor.
- **Checks:**
  - Backend: 926 passed (21 new for places and projects).
  - Browser suite: 65 passed, 33 skipped by design, 0 failed (2 new tests: place zones, project settings).
  - Lint, types, contract and dead code: clean.
  - Both new screens checked at 390 px and desktop width in Arabic.
- **Not pushed,** at the owner's request: it ships together with the next addition.

## 2026-12-08 — Low-cost staging on Vercel, Neon and Cloudflare (ADR-0017)
- **Owner's choice:** Vercel, at the lowest cost. MongoDB was replaced by Neon's free PostgreSQL: the app's
  row locks, constraints and audit trigger need a transactional PostgreSQL database (CLAUDE.md), so MongoDB would
  be a rewrite. Cloudflare provides DNS, R2 for the private photos, and a Cron Trigger.
- **Worker without a long-running process** (`WORKER_MODE=request`):
  - A request that queued work runs one worker pass before it responds, plus one follow-up pass when that pass
    queued a reply. A customer's **Request my car** tap is therefore handled, and its reply sent, within the webhook
    request.
  - A Cloudflare Worker calls `POST /internal/worker-tick` every minute with a shared secret, for deadlines, alerts
    and retries. Without the secret the address answers 404.
  - The default (`process`, the long-running worker) is unchanged.
- **Settings:**
  - `WORKER_TICK_SECRET`: 32+ characters, required in request mode outside local.
  - `WORKER_HEARTBEAT_STALE_SECONDS`: 150 with the tick.
  - `DATABASE_POOLED`: no server-side cursors through Neon's pooler.
  - The release shown by `/healthz` falls back to Vercel's commit.
- **Vercel build** (`scripts/vercel-build.sh`): builds the production staff app into `services/api/console_dist`,
  and runs migrations on production deployments only, through the direct database URL.
- **Guide:** docs/staging/vercel-cloudflare.md, step by step, with every key's source and where it goes.
- **Found by the security review of the first commit, fixed:**
  - The inbox lock was session-level. Through Neon's pooler it could stay held forever (no customer message
    processed) or let two passes process at once.
  - It is now taken per message inside that message's transaction, keeping one-at-a-time, oldest-first order.
  - A test fails if a session-level advisory lock returns.
- **`/readyz` in request mode** judges the per-minute tick only, so a stopped cron shows as `stale` even while
  staff keep working.
- **Build script run locally:** production console with no dev tools; `/`, a client route and an `/assets/` file
  were served from `services/api/console_dist`, which was then removed.
- **Checks:**
  - Backend: 917 passed (29 new).
  - Cloudflare Worker: 4 passed.
  - Browser suite: 63 passed, 33 skipped by design, 0 failed.
  - Lint, contract and dead code: clean.
  - WhatsApp results are SIMULATED.
- **NOT RUN / BLOCKED until the first deploy:**
  - the Vercel build itself;
  - the console served from the function;
  - `TRUSTED_PROXY_COUNT=1` behind Vercel;
  - R2 without the encryption header;
  - Neon's variable names and free compute allowance against the per-minute tick;
  - every real WhatsApp check.

## 2026-12-07 — Parked photo message, automatic pin, new name and logo (ADR-0016)
- **Customer WhatsApp messages:**
  - The first message now says "we have received your car and are parking it" and keeps **Request my car**.
  - When the car is parked, the customer gets "your car is parked" with the car's first drop-off photo and the
    **Request my car** button.
  - With no photo, the text version is sent with the button.
  - The photo is uploaded to Meta privately and sent by id, never as a public link.
  - The message is not sent to a number corrected meanwhile.
  - New template: `guest_parked_photo`, with an IMAGE header.
- **Parking pin:** follows the valet's phone while the parking form is open. It is dropped when the page is hidden.
  Placing or removing the pin stops the automatic updates. **Parked** never waits for a position.
- **Name and logo:** سلّمهم / Sallimhum — Valet Parking. The owner's logo is used on the sign-in card, the emblem in
  the headers and as the tab icon, and the authenticator label is updated.
- **Checks:**
  - Backend: 888 passed (20 new tests), then the MFA label test.
  - Lint, contract and dead code: clean.
  - Browser suite (desktop and mobile, with the rename): 63 passed, 33 skipped by design, 0 failed.
  - Two earlier full runs failed:
    - In the first, a new test reused key hook 177, which another test needed; fixed by moving it to an unused
      hook.
    - In the second, the build was rebuilt while the tests were running; not a code problem.
  - Every WhatsApp result is SIMULATED.
- **BLOCKED until staging:**
  - approval of the photo template and the template's image-header shape;
  - how the photo and the button display on real phones;
  - how often iPhone and Android deliver position updates to a web page, and whether the permission prompt
    appears once.

## 2026-11-19 to 21 — Engineering review of the whole repository and production readiness
Branch `review/engineering-2026-11-19` (local; nothing pushed or deployed; CI NOT RUN until pushed). Ledger,
findings and fixes: [engineering-review/progress.md](engineering-review/progress.md); production setup:
[PRODUCTION_SETUP.md](PRODUCTION_SETUP.md).

## 2026-11-19 — Engineering review of the unpushed work (committed as `6914146`)
Record: [evidence/review-2026-11-19.md](evidence/review-2026-11-19.md) and
[evidence/security-findings-2026-11-19.md](evidence/security-findings-2026-11-19.md).
- **Tools:** Knip 6.46.1 and Vulture 2.16 added (`make deadcode`).
- **Baseline:** one real failure (Outages without a viewed operation) and 15 skips explained.
- **Fixes, tests first:**
  - Six review agents found the issues; the main fixes are a car being moved reported as "busy", a retired-flow race
    in the intake hand-over, a silent car-list failure, the `.env` loader, stale comments and Knip's dead code.
  - Both Security Guidance findings are resolved: one fixed with a mutation-checked test, one an accepted risk (V2).
- **After the fixes:** backend 665 passed, retired flow 89 passed, Playwright 46 / 0 / 16 skipped; lint, type check,
  build and dead code clean.
- **CI: NOT RUN** (not pushed).

## 2026-11-19 — Intake fields, zones and the car list (ADR-0015)
- **Parking:** no floor field.
- **Plate:** no "no plate / unreadable" option; the server refuses it.
- **Zones:** admins add parking zones in Settings → Operation and venue.
- **Car list:** make and model come from a local catalogue (101 makes, 1,950 models, Arabic names for 41 makes) with
  searchable lists and a typed fallback; colour comes from a fixed list.
- **Google Maps:** the demo reads the two Maps values from `.env`.
- **Tests (final code):**
  - Backend 654 passed and retired flow 88 passed, before the last two test-only commits.
  - Playwright 45 passed / 0 failed / 15 skipped.
  - Earlier full runs failed through test errors only: the relay form, the Settings tab, and a zone name that matched
    the Spot label. All fixed.
- **CI: NOT RUN** (not pushed).

## 2026-11-18 — Valets choose their work (ADR-0014)
Evidence: [evidence/valet-choice-2026-11-18.md](evidence/valet-choice-2026-11-18.md). Nothing is deployed, and
WhatsApp results are SIMULATED.

- **The stuck ticket #003:** it came from seed data with no car details. The seed now registers through the app's
  path.
- **Corrections and Start over:** the registering valet corrects the car until parking is recorded, and the number or
  language before Start parking (revoke-and-reissue). They can also start over before Start parking.
- **Two jobs:** one car to bring back or move plus one registration per valet, enforced by two database constraints.
- **The open list:** every free valet sees every waiting request; the first take wins; the parker's car is marked.
  Nothing is offered automatically in the app. A request nobody takes raises the supervisor's issues, and the
  supervisor can hand it to a named valet.
- **Handover without a code:** the "car ready" message names the ticket; the valet compares the ticket and plate, then
  taps once. Holds still block handover.
- **CLAUDE.md:** three rules updated with the user's approval. The retired valet WhatsApp flow is unchanged.
- **Tests (one run each on the final commit):** backend 637, retired flow 88, Playwright 45 passed / 0 failed /
  15 skipped. **CI: NOT RUN** (not pushed).

## 2026-11-18 — Pilot usability (ADR-0013)
Evidence: [evidence/usability-2026-11-18.md](evidence/usability-2026-11-18.md). Nothing deployed; WhatsApp and
location results SIMULATED; Google Maps with a real key BLOCKED (billing approval, decision M1).

- **Review of bc7d8dd:** its CI passed. One finding fixed: `admin_access` refuses to print secrets outside an
  interactive terminal.
- **Dashboards:**
  - Admin: the operation period, four counts, activity by hour from recorded times, team, problems, Add staff.
  - Supervisor: problems first, one queue by longest wait with plate, valet and elapsed time, search and team at hand.
- **No receipt question:** the ticket message's provider status is shown instead. A failure becomes one issue with
  correct-number and resend.
- **Phone entry:** a country selector, with the server as the authority and specific refusals.
- **Plate entry:** Saudi plates kept as entered (verified letter set), other plates as written, an explicit
  no-plate path, search in either script, and possible duplicates flagged.
- **Parking place:** floor, description and an optional confirmed pin with accuracy. Google Maps is lazy-loaded with a
  run-time key, and parking never waits for a position or a map.
- **Intake:** three stages.
- **Tests:** backend 592, retired channel 82, Playwright 42 passed / 0 failed / 12 skipped (full run after the review
  fixes); CI on the final commit.

## 2026-11-17 — Pre-staging fixes (ADR-0012)
Evidence: [evidence/pre-staging-2026-11-17.md](evidence/pre-staging-2026-11-17.md). Nothing deployed; WhatsApp
still SIMULATED.

- No admin credential from the app: setup codes for admins refused, the in-app second-factor reset removed, and a
  pending code cancelled when a role change involves ADMIN. Admin access goes through a controlled server procedure
  (`manage.py admin_access`) with a requesting admin and a different approver; the last use shows on the Team page.
- My work is a pure read; the app acknowledges a displayed offer with an explicit, CSRF-protected, idempotent
  command that starts the window once and never past the hard limit.
- docs/06, 07 and 09 brought in line with ADR-0011/0012 (IDs kept; AT-61–AT-72, R-74–R-86 added); A1–A8 with
  recommendations; real-device checklist (NOT RUN).
- Tests: backend 521 passed, retired channel 82 passed. Playwright full run 37 passed, 1 failed, 8 skipped; the
  failure was a race in an old test (it read headings before Operations rendered), fixed with a waiting assertion,
  and that file then passed 10/10. CI runs the full suite on the pushed commit.

## 2026-11-17 — Staff app pilot redesign (ADR-0011)
Branch `build/phase-0-2`. Evidence: [evidence/staff-app-2026-11-17.md](evidence/staff-app-2026-11-17.md). Nothing
deployed; WhatsApp still SIMULATED.

- Customers use WhatsApp only; valets and supervisors use a phone/tablet web app. No staff message is queued and no
  staff token issued (`STAFF_CHANNEL=app`); the retired valet conversation stays behind the flag with its tests.
- Valet app on the existing services: My work (offer with countdown, ready, code, delivered, moves, custody) and a
  six-step Register car flow. Offers start their window when the app shows them; the hard limit still releases them.
- Roles consolidated to VALET, SUPERVISOR, ADMIN by a reversible data migration with an audit record per person.
  Admin onboarding with one-time setup codes; sign-in by mobile number.
- Operations (problems first; waiting / on the way / ready; ticket detail with one primary action), Team (device not
  working, register for that valet; people for admins), Dashboard, Settings with an Advanced section.
- Customer help messages stored and raised to the team; Contact customer reveals the number, audited.
- Tests: backend 503 passed (82 cover the retired channel), Playwright 38 passed / 8 skipped (desktop-only), with 48
  phone/tablet screenshots in Arabic and English.

## 2026-11-16 — Review and staging preparation
Branch `build/phase-0-2`. Findings and fixes: [evidence/review-2026-11-16.md](evidence/review-2026-11-16.md).
Decisions needed: [decisions-needed.md](decisions-needed.md). Nothing deployed; WhatsApp still SIMULATED.

- Review (claims re-verified): idempotency keys bound to the request body; CSRF on sign-in/out; `SALLIMHA_ENV` must be
  explicit; relocation custody rebuilt as offer → acceptance → completion by the mover (ADR-0007); settings saves
  versioned; venue time zone authoritative; flat list queries.
- Outages (ADR-0008): declared WhatsApp outage with relayed actions and intake on behalf; recorded system outage
  with two-person reconciliation (actual vs entry time, evidence, holds respected, no double completion).
- Key rotation (ADR-0009): multi-key encryption and hashing with `rotate_keys`; Django secret-key fallbacks.
- Staging preparation: one Docker image, `deploy_check` release gate, private S3 media, backup/restore scripts with
  a local rehearsal, image smoke test, CI image build.
- Tests: see the final hand-over for the counts on the final commit. Mobile (360 px) now runs every operational flow;
  browser zoom is exercised via Chromium page-zoom emulation and CSS layout zoom.

## 2026-11-16 — Phase 1 finished, contract gap closed, Phase 2 built (Gate 2 and Gate 3 locally)
Branch `build/phase-0-2`. Backend suite: **360 passed**. Playwright: **27 passed, 5 skipped** (desktop 1280 px +
mobile 360 px; skips are desktop-only flows). Nothing deployed; WhatsApp is SIMULATED.

Authentication (the two open findings from the paused session, both **fixed**):
- Login throttling uses atomic upsert counters in PostgreSQL (safe under concurrent requests and across workers):
  per (account, network) pair, per network for spraying, and an account-under-attack tightening that never hard-locks
  the real user from a known network. Generic responses kept. 14 regression tests (concurrency, targeted lockout
  abuse, expiry, success). Later Security Guidance findings fixed test-first: proxy misattribution (HIGH →
  `TRUSTED_PROXY_COUNT` required outside dev), IPv6 /64 bucketing, IPv4-mapped/NAT64/6to4/Teredo unwrapping.
- MFA (TOTP) for manager and above: admin-issued enrolment only (no trust-on-first-use), replay protection,
  lock after five failures, session epoch invalidation on role change, deactivation and re-enrolment.

Phase 1 completion:
- Console UI: login (password → code), live view (attention first, requests, team, shifts), ticket panel with
  exception actions, development simulator; Arabic RTL / English LTR; 360 px layouts; loading, error and stale
  states (stale data disables every action). Brand tokens and fonts as approved.
- Worker restart test (SIGKILL + restart on real PostgreSQL) and Gate 2 evidence: [evidence/gate-2.md](evidence/gate-2.md).
- Simulator and demo seeding cannot run outside local/test: settings refuse `SIMULATOR_ENABLED` and the fake
  transport, `demo_totp` refuses, the simulator routes are not registered, and the console hides the link.

API contract gap: every endpoint has request and response serializers; `contracts/openapi.yaml` is generated with
`--fail-on-warn`, committed and checked for drift in CI; the console's TypeScript types are generated from it and
also drift-checked. Tests assert every route documents its request and 200 response.

Phase 2 (Tasks 2.1–2.7): incidents (supervisor opens/annotates, manager resolves), safety holds, assisted request and
handover, relocation, unclaimed proposal/approval with venue key hooks kept until explicit release, carryover
register, staff directory with bounded role grants and deactivation, MFA issue, configuration (timings, retention,
message wording with reset), retention preview/apply with hold protection, dead letters and unknown-outcome sends
with explicit replay, opening check, outage handling (503 without false success), event create/close, reports and
CSV exports (no phones for managers; audited admin-only phone export; formula-injection guard). Full role-based
console (AT-59) and design QA matrix (AT-53). Evidence: [evidence/gate-3.md](evidence/gate-3.md).
Runbook drafts: [runbooks/](runbooks/README.md). Local demo: README "Local demo".

Limits: real WhatsApp BLOCKED (inputs in [staging-inputs.md](staging-inputs.md)); `FIELD_ENCRYPTION_KEY`/`HASH_KEY`
rotation not supported yet; backup restore not rehearsed (needs hosting); runbook owners not named.

## 2026-11-15 — Phase 1 core slices (Tasks 1.0–1.7)
Branch `build/phase-0-2`. Backend suite: **241 passed** on Django 6.1.3 / PostgreSQL 18.7 (local Docker), plus 4 Playwright brand tests.

Completed:
- Core: phone parsing (Arabic/Persian digits, international), Fernet field encryption, keyed hashes, append-only audit (DB trigger), idempotency, log masking.
- Data model with DB-enforced invariants (ADR-0003): one open shift per person, one live task per valet and per vehicle, one open request per ticket, venue key hooks unique across events, cancellation only before parking starts, same-event composite FKs. Mutation run proved each constraint test fails without its constraint.
- Messaging: signed webhook inbox (two secrets), outbox with leases/backoff/dead letters/replay, DELIVERY_UNKNOWN without blind resend, monotonic statuses, 24 h window selection, worker loop + heartbeat.
- Intake/parking, guest request, dispatch, ready/code/handover, custody transfer, withdrawal (before and after acceptance), phone correction, ratings, alerts.
- Valet and guest WhatsApp conversations (SIMULATED); full journey intake → request → offer → accept → ready → code → delivered → rating passes end to end.

Evidence highlights:
| Scenario | Result |
|---|---|
| AT-08 two dispatchers race | PASS (real concurrent PostgreSQL transactions) |
| AT-09 intake vs retrieval capacity | PASS (real concurrency) |
| AT-10 repeated taps (sequential and concurrent) | PASS / PASS (SIMULATED webhooks) |
| AT-11 accept races expiry | PASS (real concurrency) |
| AT-25 / AT-26 outbox recovery, lost response | PASS (SIMULATED transport) |
| AT-27 out-of-order statuses | PASS (SIMULATED) |
| AT-01–07, 12–19, 23, 32, 35, 37–39, 42, 49, 50, 54–57, 60 | PASS (domain) / PASS (SIMULATED) where WhatsApp is involved |

Findings fixed along the way:
- Race tests found two real deadlocks → canonical lock order ticket → request → task → shift → key → tokens and `FOR NO KEY UPDATE` row locks (ADR-0003 revised).
- Security Guidance commit reviews (LLM review **confirmed running**): 9 MEDIUM findings across masking (exception text, JSON keys, bypasses, linear-time, placeholder injection, colon boundary), short-number phone masking and a shift-start privilege escalation — each fixed with a failing test first.

Blockers / limits:
- Real WhatsApp: BLOCKED (no sender, token or approved templates). Cloud API request builder is contract-tested only.
- Media is stored privately on the local filesystem; S3-compatible storage is a staging item.
- Superpowers 7.0.2 installed but this session still runs 7.0.0 (needs a fresh session); Impeccable hooks still UNVERIFIED.

## 2026-11-15 — Phase 0 foundation
- Approved decisions recorded in docs/01, 02, 04, 06, 07, ADR-0001–0006, docs/11 (WhatsApp platform facts from official docs).
- Compose PostgreSQL 18.7; Django 6.1.3 + DRF 3.18.3 verified (pytest-django 4.14 and drf-spectacular 0.30 work on 6.1.3 despite older classifiers).
- Brand font inheritance fixed (tokens.css v1.0.1) and verified at 360 px and 1280 px in Chromium/Chrome.
- CI (GitHub Actions): backend + web + e2e green on run 43707738541.

## 2026-11-15 — Initial review (no application code)
- Repository was empty apart from the handoff pack; inspection, matrix, ADRs and plan written and approved.

## 2026-11-15 — Session paused (usage limit) — state and remaining work
Done since the last entry: console API (Task 1.8, 256+ tests), login lockout, dev simulator API and synthetic demo seed (Task 1.9 backend). Branch `build/phase-0-2` is pushed.

**Open security findings at that time (Security Guidance review of f58a19b, both MEDIUM) — since fixed, see the 2026-11-16 entry:**
1. Login lockout check-then-insert race lets parallel attempts exceed the 5-failure cap → record the attempt before `authenticate()` and check the count after inserting.
2. The username-only lockout key lets anyone lock out a known user → hard-lock on (IP, user) only; use delays or an IP-only limit for spraying.

**Remaining Phase 1 work (at that time; done since):** Task 1.9 console UI (login, live view, ticket panel, simulator page, Playwright e2e for RTL/360 px/stale banner/simulated full flow); Task 1.10 worker-process restart test and Gate 2 evidence table.
**Phase 2 (not started at that time; built since):** incidents and holds, assisted handover, relocation, unclaimed carryover and key release, MFA and role grants, configuration/retention/dead-letter view/opening check, reports and exports, full role-based console UI, runbook drafts, `make demo` script.
**Not done at that time:** final whole-branch review; Impeccable detector run on the UI.
