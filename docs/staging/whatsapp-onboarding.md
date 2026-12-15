# WhatsApp onboarding checklist — Sallimha

Prepared 2026-11-16 from Meta's developer documentation (sources at the end) and docs/11. **Nothing here has been
exercised with a real account yet: every result stays BLOCKED until it is done on staging.** Secrets (access token,
app secret, verify token, two-step PIN) go straight into the hosting secret store by the account owner — never into
chat, tickets or this repository.

## A. Required for testing (staging)
| # | Step | Who | Done when |
|---|---|---|---|
| A1 | Meta account for the owner with two-factor authentication; a **Meta Business portfolio** for Sallimha (business.facebook.com). Verification is not needed yet | Owner | Portfolio exists |
| A2 | In the App Dashboard, **create an app** with the use case "Connect with customers through WhatsApp", linked to the portfolio. Meta creates a WhatsApp Business Account (WABA) and a **test business number** | Owner | API Setup page shows the test number |
| A3 | **Staging sender:** either Meta's test number (only allow-listed recipients, test display name) or — recommended for the real journey — a **dedicated staging number** that is not on the WhatsApp app, can receive SMS or a voice call, registered with a **two-step PIN** (owner keeps the PIN). A new portfolio may register **2 numbers** until it is verified | Owner | Number shows "Connected" |
| A4 | **System user** in Business Settings with the app and the WABA assigned (full control); generate a **permanent token** with `whatsapp_business_messaging` and `whatsapp_business_management` → secret store as `WHATSAPP_ACCESS_TOKEN`. Phone number ID → `WHATSAPP_PHONE_NUMBER_ID` | Owner | Token stored; never pasted in chat |
| A5 | App secret (App settings → Basic) → `WHATSAPP_APP_SECRET`. A random verify token chosen by the owner → `WHATSAPP_VERIFY_TOKEN` | Owner | Both in the secret store |
| A6 | **Webhook:** callback URL `https://<staging-host>/webhooks/whatsapp`, the verify token, subscribe the app to the WABA and to the **`messages`** field (delivers messages and statuses). Meta's GET verification must succeed; our server checks `X-Hub-Signature-256` on every POST | Me, once staging runs | `deploy_check` shows WhatsApp PASS; signed test webhook accepted, unsigned refused |
| A7 | **Templates** (list in section C): submit Arabic and English versions, category **Utility**, with quick-reply buttons where listed. `guest_ready` (collection code) belongs to the retired valet flow and is not submitted for the pilot | Me drafts, owner submits | All approved |
| A8 | **Test phones:** 3 customer handsets (synthetic people, real phones) and 3 staff phones or tablets for the web app. With Meta's test number every customer number must be on the allow-list in API Setup | Owner provides handsets | Numbers registered |
| A9 | **Real journey on staging** (Gate 4): valet app intake → customer's WhatsApp ticket → parking → request → open list in the valet app → **I'll bring it** → **Car ready** (`guest_car_ready`) → ticket number and plate compared → **Delivered** → rating; plus a request handed to a valet by the supervisor; plus customer help, a withdrawal, a phone correction, a customer-WhatsApp outage drill and recovery. Also check the invisible left-to-right isolation marks (U+2066/U+2069) around the ticket number and code (AT-38): Meta accepts them in template variables and session text, the number shows in the right order in Arabic and English on Android and iPhone, nothing visible appears around it, and the ticket-choice buttons (`تذكرة #012`, not isolated: B14-04) read correctly. Also check the parked message (ADR-0016): `guest_parked_photo` is approved with an IMAGE header and arrives with the digital card and the **Request my car** button, both outside the 24-hour window (template) and inside it (reply buttons with an image header); tapping that button requests the car; the image is the digital card (ADR-0023): number, plate, car and venue, the same with or without drop-off photos, with the button. Record each result as PASS only when observed on real phones | Me with owner's testers | Evidence in docs/evidence |
| A10 | **Front desk on staging** (ADR-0020): from a phone with no ticket, open the wa.me link (Settings → WhatsApp) → the ready message → language buttons → menu (a **list** with second lines: Book Sallimhum, Request my car / My phone is off, Talk to us; with an active ticket also Request my car now) → a full **booking** (form or chat questions, location, summary, Send) appears under Requests → Booking requests and becomes a project; **phone died** from a second phone finds the ticket by plate and original number, alerts the supervisor and never requests the car; after **Move ticket to this number** the second phone receives the ticket and requests the car; **Talk to us**: the question appears under Requests, a reply typed in the app arrives on the phone, and after 24 h the app refuses to reply. Session messages only: no template is needed for the front desk | Me with owner's testers | Evidence in docs/evidence |
| A11 | **Optional: replies from the WhatsApp Business app (coexistence).** Only through a Meta **Solution Partner or Tech Provider** (Embedded Signup); eligibility for Saudi numbers to be confirmed with the partner. After onboarding subscribe the **`smb_message_echoes`** field too (also `history`, `smb_app_state_sync`, `account_update`). Check: a reply typed in the Business app (or a linked device, up to four; not WhatsApp for Windows or WearOS) appears in the app's conversation and the bot stays quiet. Trade-offs: broadcast lists, disappearing messages and live location stop in the Business app; throughput fixed at 20 msg/s | Owner decides and arranges with a partner | BLOCKED until observed |
| A12 | **Booking form (WhatsApp Flow).** (1) WhatsApp Manager → Account tools → **Flows** → **Create Flow**: name "Sallimhum booking", category **Other**, no endpoint. (2) Open the JSON editor and replace its contents with `infra/whatsapp/booking-flow.json` → **Save**; the Builder shows any error (send it to me) and a preview. (3) **Publish**. (4) Copy the **Flow ID** → Vercel → Environment Variables → `WHATSAPP_BOOKING_FLOW_ID` (Config, Production) → Redeploy. Check: Book Sallimhum → "Fill in booking" opens the form with the calendar and from/to lists; after Submit the bot asks for the location (Send location button); the booking appears under Requests → Booking requests with date, times and **Open in Google Maps**. After Submit the booking is recorded at once (reference shown), then an optional Send location request (ADR-0020 amendment 2026-12-12, later). Until the ID is set, booking uses the one-message chat | Owner (steps 1–4), me (check) | BLOCKED until observed |
| A13 | **Rating form (WhatsApp Flow), optional.** (1) WhatsApp Manager → Account tools → **Flows** → **Create Flow**: name "Sallimhum rating", category **Survey** (or Other), no endpoint. (2) JSON editor → replace with `infra/whatsapp/rating-flow.json` → **Save** → **Publish**. (3) Copy the **Flow ID** → Vercel → `WHATSAPP_RATING_FLOW_ID` (Production) → Redeploy. Check: open Talk to us, write a message, close the conversation from the app → the customer gets the thank-you with Rate our service and Start over → Rate opens the form → after Send, the rating shows on the conversation in Requests. Until the ID is set, Rate shows three buttons (no note) | Owner (steps 1–3), me (check) | BLOCKED until observed |

Limits that apply while testing: a new, unverified portfolio may start **250** business-initiated messages per
24 hours (shared by all its numbers) and register 2 numbers.

## B. Additionally required for production
| # | Step | Notes |
|---|---|---|
| B1 | **Business verification** of the portfolio (legal documents of the Saudi entity) | Raises the limit to **2,000** per 24 h and allows up to 20 numbers; later tiers (10,000, 100,000, unlimited) scale automatically with volume and quality |
| B2 | **Production number** (dedicated, not on the WhatsApp app), registered with a two-step PIN; **display name** "Sallimhum / سلّمهم" approved (renamed 7 Dec 2026) | Separate from the staging number |
| B3 | **Payment method** on the WABA (owner adds it in Meta Business Manager) | Meta charges per message since 1 July 2025; rates differ by recipient country (Saudi Arabia has its own rates). Per Meta's pricing page, service messages are charged beyond 1,000 free per number per month and utility templates sent inside an open window are charged from 1 October 2026 — confirm the current Saudi rate card before go-live |
| B4 | Templates approved in the **production** WABA (approvals do not carry over from a separate staging WABA) | Same list as section C |
| B5 | Quality rating and messaging-limit monitoring (Meta Business Manager) | Add to the on-call checklist |
| B6 | Privacy policy URL and business profile (Arabic/English), opt-in recorded at intake (already implemented) | Messaging policy |

## C. Template inventory (sent when the recipient has not written in the last 24 hours)
The app sends a free-form message when the 24-hour window is open and otherwise the approved template of the same
name (dots become underscores: `guest.ticket` → `guest_ticket`). Each needs Arabic **and** English versions. Each
language is its own template (2026-12-16): the English text under the name below (language **English**, `en`), the
Arabic text under the same name with `_ar` (`guest_delivered` and `guest_delivered_ar`), as for the booking and
valet-alert templates. Copy-paste texts: [guest-templates-checklist.md](guest-templates-checklist.md). Staff
work in the web app (ADR-0011); their one template is the new-request alert (ADR-0028). A customer's free-text message is answered with
`guest.help_received` inside the 24-hour window that their message opened (no template needed).

| Template | Recipient | Variables | Buttons |
|---|---|---|---|
| `guest_ticket` | Guest (always outside a window: first message). **Body changed 2026-12-12** ("سنرسل لك بطاقة سيارتك" instead of "صورتها"): edit the approved template to match **only when no event is running**, and check it is Active before the next event | ticket, venue | Request my car |
| `guest_parked` | Guest (used only when the digital card cannot be drawn) | ticket | Request my car |
| `guest_parked_photo` | Guest; image header: the customer's digital card (ADR-0023: number, plate, car, venue; no car photo). **Body changed 2026-12-12** ("وهذه بطاقتها … أظهر البطاقة للفاليه"): edit the approved template to match **only when no event is running**. An edited template goes back to review and cannot be sent until it is approved again; check it is Active before the next event | ticket | Request my car |
| `guest_car_ready` | Guest | pickup_point, ticket | — (ADR-0014: the staff app's ready message, no code) |
| `guest_ready` | Guest | pickup_point, code | — (retired valet WhatsApp flow only; not needed for the app pilot) |
| `guest_accepted` | Guest | — | — |
| `guest_delivered` | Guest | — | **Flow** button «قيّم الخدمة» / "Rate our service" opening the rating Flow (2026-12-16; needs `WHATSAPP_RATING_FLOW_ID`, else three quick replies Excellent / Okay / Poor are sent) |
| `guest_withdrawn` | Guest | ticket | — |
| `guest_cancelled` | Guest | ticket | — |
| `valet_request_alert` | Valets on shift in that project, not on a break (ADR-0028). Category **Utility**, two templates: **English** under `valet_request_alert` (approved), **Arabic** under `valet_request_alert_ar` (Meta moved the Arabic version of the first one to Marketing, which cannot be undone). Body ar: «*طلب سيارة جديد* / رقم التذكرة: *{{1}}* / المكان: *{{2}}* / العميل ينتظر سيارته. افتح التطبيق واختر الطلب من القائمة لإحضارها.» Body en: "*New car request* / Ticket: *{{1}}* / Place: *{{2}}* / A customer is waiting for their car. Open the app and pick the request from the list to bring it." (/ = new line) | ticket, venue | **Visit website** button, static URL `https://www.sallimhom.app/work`, text «افتح التطبيق» / "Open the app" (must match `PUBLIC_APP_URL`) |
| `booking_confirmed` | The number that sent a booking request (WhatsApp or the customer page), when an admin turns it into a project (ADR-0020 amendment 2026-12-14). Category **Utility**, two templates: **Arabic** `booking_confirmed_ar`, **English** `booking_confirmed`. Body ar: «*تم تأكيد حجزك* رقم {{1}} / / الموعد: *{{2}}* / المكان: *{{3}}* / / سيتواصل معك فريقنا قبل المناسبة لترتيب التفاصيل.» Body en: "*Your booking {{1}} is confirmed* / / Date: *{{2}}* / Place: *{{3}}* / / Our team will contact you before the event to arrange the details." (/ = new line). Samples: B-24, «الخميس 14 يناير 2027، 8:00 م» / "Thursday 14 January 2027, 8:00 pm", «قاعة الضيافة» / "Hospitality Hall" | ref, date, place | — |
| `booking_declined` | The number that sent a booking request, when an admin declines it. Category **Utility**, two templates: **Arabic** `booking_declined_ar`, **English** `booking_declined`. Body ar: «نعتذر، لم نتمكن من قبول طلب الحجز رقم {{1}}. إن رغبت بموعد آخر فردّ على هذه الرسالة، ويسعدنا خدمتك.» Body en: "We are sorry: we could not accept booking request {{1}}. If you would like another date, reply to this message and we will be glad to help." Sample: B-24 | ref | — |

Staging checks for templates: variable order or names must match what the app sends (the request builder sends
body parameters in the order listed, which is the order the variables appear in the copy); a button tap on a template must open the 24-hour window (docs/11 item 5).

## Sources (read 2026-11-16)
- [Cloud API get started](https://developers.facebook.com/docs/whatsapp/cloud-api/get-started) — app creation, test
  number, system-user token permissions.
- [Business phone numbers](https://developers.facebook.com/docs/whatsapp/cloud-api/phone-numbers) — number
  requirements, SMS/voice verification, two-step PIN, 2 numbers until verified (then 20).
- [Messaging limits](https://developers.facebook.com/docs/whatsapp/messaging-limits) — 250 → 2,000 → 10,000 →
  100,000 → unlimited, per business portfolio.
- [Pricing](https://developers.facebook.com/docs/whatsapp/pricing) — per-message pricing, category and country rates.
- docs/11_WhatsApp_Platform_Verification.md — webhook signature, buttons, 24-hour window, sender identity.
