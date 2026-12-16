# ADR-0020: WhatsApp front desk (bookings, phone-died car help, customer service)

- Status: accepted by the owner on 2026-12-11 ("approved, build it").
- The owner's words:
  - "I will share the number (+966551989418) for people to reserve our service … ask for a language and the
    service they want."
  - "… ran out of battery and cannot request their cars, so they can give us the detail of the car and we bring it."
  - "… customer service which we can contact them personally … anyone that have WhatsApp business in our registered
    number to be in contact."
- Extends ADR-0011: WhatsApp is the customers' channel. Nothing changes for staff.

## Decision
**One number.** The number that sends tickets is also the front desk. A message from someone without an active
ticket starts the front desk. A customer with an active ticket keeps today's behaviour: a free-text message reaches
the project's team. "menu"/"القائمة" opens the front desk for anyone.

**Conversation.** The ready message is a wa.me link or QR code with the text already filled in. It leads to a
language choice (Arabic or English, remembered per number), then a menu. The menu uses reply buttons, or a list when
it has more than three options (WhatsApp's limits). It offers:
1. **Request my car** (only with an active ticket). This uses the existing request path.
2. **Book Sallimhum.** The bot asks, one question at a time, for:
   - contact name;
   - event type (list);
   - place;
   - date, start time and end time;
   - expected cars (list: under 50, 50–150, 150–300, 300+);
   - notes (or skip).

   It then shows a summary with **Send** or **Start over**. A sent booking is a **booking request**, which an admin
   marks contacted or declined, or turns into a project in an existing or new place. There is no pricing yet.
3. **My phone died — bring my car.** The bot asks for the place (places running a project now, or typed), the
   original number and the plate. The app looks for an active ticket with that plate and that original number.
   - It **never requests a car automatically.**
   - A supervisor of that project checks the person in person, then moves the ticket to the new number. This is the
     existing supervisor phone correction, which revokes the old credentials and sends a new ticket. The customer
     then requests the car as usual.
4. **Talk to us.** This opens a **conversation** and hands the chat to people: while the conversation is open, the
   bot does not answer that number (except "menu").
   - Admins and supervisors reply in the app. Replies are sent only inside WhatsApp's 24-hour customer window;
     otherwise the app offers Call.
   - With Meta's WhatsApp Business app **coexistence** on the same number, the team can also reply from the Business
     app and its linked devices (up to four). Those replies arrive as `smb_message_echoes` webhooks and are shown in
     the thread.

Further rules:
- An unfinished booking or car-help conversation expires after 24 hours without a message.
- Bot messages and staff replies are session messages only, never templates: they always answer a customer who
  wrote within 24 hours.

## External dependency (BLOCKED until observed)
Meta offers coexistence only through Embedded Signup by a **Solution Partner or Tech Provider** (Meta,
onboarding-business-app-users, read 2026-12-11). Eligibility for Saudi numbers is not documented. After onboarding:
- the Business app loses broadcast lists, disappearing messages and live location in one-to-one chats;
- throughput is fixed at 20 messages per second.

Until the owner arranges onboarding through a partner, replies are typed in the app.

## Safety and data
- No car is handed over from a WhatsApp claim alone.
- Phone numbers are encrypted at rest and shown masked, with an audited reveal.
- Free-text answers are length-limited and never used as instructions.
- Front-desk records count as guest contact data for retention.
- The installation's first organisation owns the number. This is one organisation per installation, as today.

## Amendments after the pre-push review (2026-12-11)
Five independent reviews checked:
- each file on its own;
- how the files connect;
- the screens;
- the product against the owner's requests;
- security.

**Security found nothing exploitable.** The confirmed defects were fixed, with tests (tests/messaging/test_front_desk_review.py). The rules now are:

**Conversations**
- A ticket holder's text goes to the front desk while they are in a front-desk step or an open conversation.
- Only "menu"/"القائمة" opens the menu for ticket holders; their greetings still reach the project team.
- An unfinished step expires 24 h after the customer's last message, timed from the message itself.
- A sender without a phone number (WhatsApp user id only) is ignored by the front desk.

**Customer service**
- An unanswered customer is told once, after 30 minutes, that the team is busy.
- A conversation idle for 24 h closes.
- A conversation opened from the Business app (echo) claims no reply window.
- Replies are replay-safe, so a double tap sends once.

**Phone died**
- An unmatched request alerts the open projects (all of them when the place was typed), and every supervisor sees unmatched requests.
- A repeat from the same number updates the open request.
- **Move ticket to this number** requires the supervisor's "ID and car key checked" confirmation and a request under 12 hours old. It is locked, so it happens once.

**Bookings**
- At most 3 new requests per number in 24 hours.
- A converted booking cannot be reset or converted again.

**Data**
- Retention counts from the last change and clears front-desk reply texts.
- Failed front-desk replies appear among the failed messages.
- Company wording applies to front-desk messages.

## Amendment: front desk v2 (2026-12-11)
- The owner's words:
  - "display a calendar or time slots (from - to), because writing them is not efficient";
  - "the location must be sent as well and shall appear appropriately in the web site";
  - "(اطلب سيارتي (جوالي خارج الخدمة";
  - "a go back button";
  - "build A".
- Design: docs/superpowers/specs/2026-12-11-front-desk-form-and-location-design.md.

**Booking form**
- Booking uses a **WhatsApp Flow**, `infra/whatsapp/booking-flow.json`, when `WHATSAPP_BOOKING_FLOW_ID` is set.
  - Screen 1: name, event type, venue, expected cars.
  - Screen 2: a calendar (today to a year ahead, sent with the form because a Flow without an endpoint has no clock),
    **from** and **to** in 30-minute slots, and notes.
  - A "to" at or before "from" is the next day.
  - The answers are checked again on arrival. An incomplete or out-of-range form is sent back.
  - **Edit** and a sent-back form refill only the typed fields (name, venue, notes); the customer picks the type, cars,
    date and times again. An empty or stale value in a list or the calendar could stop a Flow from opening.
- Without the setting, the chat questions remain, now with a location step.

**Location**
- After the form, or after a typed venue, the bot sends WhatsApp's **Send location** request, with a companion
  message offering Skip, Back and Cancel. That message type carries only its own button.
- Stored: the pin's coordinates, name and address. The team sees an **Open in Google Maps** link; no Maps key is used.
- A pin shared during a customer-service conversation reaches the team as a Maps link.
- Shared pins (bookings and car help) are cleared with the other guest contact data at retention; a booking's pin can
  be a home.

**Menu**
- The menu is always a list, so every option has a second line:
  - ticket holders only: "اطلب سيارتي الآن", second line "تذكرتك على هذا الرقم";
  - "احجز سلّمهم";
  - "اطلب سيارتي", second line **جوالي خارج الخدمة**;
  - "تواصل معنا".
- WhatsApp limits list rows to 24 characters and second lines to 72.

**Navigation**
- Every question has **رجوع** (Back): to the previous question, or from the first question to the menu.
- From the second question on, it also has **إلغاء** (Cancel): to the menu, with the answers cleared.
- Every question shows "الخطوة n من m".
- Customer service has **إنهاء المحادثة** (End chat), which closes the conversation by the customer.
- Typed text, or an old button from an earlier question, asks the current question again with its buttons.
- The place list is capped at 7 places, so it stays within WhatsApp's 10 rows.

**References**
- Confirmations carry a reference, `B-<id>` for bookings and `H-<id>` for car help. The team sees the same reference.

**BLOCKED until observed on a real phone:**
- the Flow published from `booking-flow.json` and validated by Meta's Flow Builder;
- the location request;
- list second lines.

The simulator stands in for both the Flow and the location request (SIMULATED).

## Amendment 2026-12-12: booking in one message while the form waits for verification

Meta requires business verification before the booking form (Flow) can be published, so the chat is the booking path
for now. On a real phone the earlier one-question-at-a-time booking was too long, and an answer could be lost (below).
Decided with the owner: the booking is one message, answered once. The form remains the target: setting
`WHATSAPP_BOOKING_FLOW_ID` switches to it with no other change.

**The booking**
- "احجز سلّمهم" sends:
  - the instructions, with **Cancel** (no Back);
  - then a plain message listing the labels (name, event type, place, location link, date, time from–to, approximate
    cars, notes), easy to copy.
- The customer writes after each label and sends it once.
- The reply is recorded at once, with no summary or confirm step.
- The customer gets the reference and what was understood (name, type, place, date, time, cars), and is told the team
  will correct anything misread.
- If no location was written, a **Send location** request follows (optional). A pin sent next is added to that booking
  if it is still new and has no location. Anything else written next opens the menu.
- A reply of fewer than 15 characters with no label answered, such as a greeting, is asked again.

**Reading the reply** (`messaging/flows/booking_text.py`)
- Each line is read on its own.
  - A known label, in Arabic or English, names the answer. An answer on the line after an empty label also counts.
  - Any other line goes to the notes, so nothing written is lost.
- Event type comes from keywords (زواج, مؤتمر, حفل, فندق …). Anything else is "other".
- Cars: the largest number written decides the range. With no number, it is shown as "not given".
- Dates are read in these forms; anything else is kept as written:
  - words: اليوم, بكرة, today, tomorrow;
  - day first: 25/12, 25-12-2026;
  - ISO: 2026-12-25;
  - a day and a month name: 20 ديسمبر, Dec 20.
  - Without a year, the next such day is used. Only today up to a year ahead counts (Gregorian).
- Times are read in forms such as "من 8 م إلى 1 ص", "8:30pm to 11", "8 - 12" and "٨ مساءً".
  - A start without am or pm is evening, except for a conference.
  - An end without am or pm is the next one after the start.
  - What cannot be read is kept as written.
- Read dates and times are stored like the form's, so the team sees a real date and times.

**An answer is not lost in an open customer-service conversation**
- Before: after «تواصل معنا», the conversation stayed open, and everything typed later went silently to the team,
  including the answer to a booking question.
- Now: while the customer is answering a question, the bot takes the answer. Between questions, what they write
  goes to the team as before.

**Language**
- The menu always ends with the other language: «English» / «العربية», second line "Continue in English" /
  "المتابعة بالعربية".

**Car help** is unchanged: one question at a time, each with Back, Cancel and progress.

**BLOCKED until observed on a real phone:**
- copying the listed message;
- the location request after the booking.

## Amendment 2026-12-12 (later): the booking form is the booking path

The owner published the Flow from `infra/whatsapp/booking-flow.json` unchanged: "the flow is done now please implement
it instead of the previous method". Setting `WHATSAPP_BOOKING_FLOW_ID` makes the form the booking path. The phone test
of the chat booking (too long; answers lost; Back not wanted) shaped the form path too:

- «احجز سلّمهم» sends the form with **Cancel** only (no Back, no progress line).
- A completed form is **recorded at once**: no location step, summary, Edit or Send.
  - The customer gets the reference and what was understood (`frontdesk.book_received`).
  - A **Send location** request follows; it is optional, and a pin sent next is added to that booking.
- **A completed form is never lost.**
  - It is accepted between questions, even after Cancel, from the menu, or with a customer-service conversation open.
    The form was already open on the customer's phone, and filling it in is a clear request.
  - During a car-help question, the question is asked again instead.
  - An incomplete or out-of-range form is sent back, filled in with what was valid, as before.
- The one-message chat booking stays only as the path when `WHATSAPP_BOOKING_FLOW_ID` is not set, so a deployment
  without it still takes bookings. Removing the variable and redeploying switches back.
- **Owner confirmed (2026-12-12):** "it is ok to send to me as is, but I can modify and in case any issue I can
  contact the customer". The team corrects details in **Create project** and reaches the customer with **Show number**
  on Requests → Booking requests (both existing).
- Retired: the `book_location` step, the booking summary, **Edit**, **Skip** and **Send** buttons, and the
  `frontdesk.book_location`, `book_location_alt`, `book_summary`, `book_sent` and `location_shared` messages.

**BLOCKED until observed on a real phone:**
- the published Flow opening from «تعبئة الحجز» with today's date range and the lists in the customer's language;
- a submitted form arriving as a booking with its reference;
- the location request after it.

## Amendment 2026-12-12 (latest): language first, Start over, no Cancel

The owner's words: "make the language choice the first step, then start the choices do not put it inside the choices";
"after one processes finished, give a button to start over (with the same language question)"; "also remove the
cancellation in the middle of the process".

- **Language first, every time.** A greeting, «القائمة» / "menu", or Start over asks the language (the bilingual
  welcome with «العربية» / «English»), then shows the menu. This includes ticket holders, who are no longer taken
  straight to the menu in their ticket's language. The menu no longer has a language row.
- **Start over** («ابدأ من جديد» / "Start over") is the button on the last message of a finished request:
  - booking received (`book_received`; the optional pin request follows it);
  - location added (`book_pin_thanks`);
  - daily booking limit (`book_limit`);
  - car help received (`help_sent`);
  - customer-service conversation ended by the customer (`support_ended`, which no longer shows the menu).

  It leads to the language question.
- **No Cancel in the middle of a request.**
  - The booking form and the one-message booking are sent with no buttons; the "Changed your mind?" message is gone.
  - Car-help questions keep **Back** only: from the first question, Back returns to the menu.
  - Typing «القائمة» or a greeting still starts again.
  - A Cancel button tapped on an older message starts again at the language question.
- Retired: `frontdesk.cancelled`, `frontdesk.book_form_alt`, the `cancel` button, the `menu_lang_*` rows.

## Amendment 2026-12-13: closing message and optional rating

Owner: when the team ends a conversation the customer got no thanks and no Start over; after it, offer a rating and
notes, optional, "the form flow is good idea … two button one for the review and the other one is start from the
beginning".

- **Closing message** (`support_ended`): a thank-you with two buttons, **Rate our service** and **Start over**. Sent
  when the customer taps End chat, and when the team closes the conversation in the app, inside WhatsApp's 24-hour
  window only (it is a session message; there is no template for it). A conversation closed later, or closed for
  being idle for 24 hours, says nothing.
- **Rating**: once per conversation, by its own number only; optional.
  - With `WHATSAPP_RATING_FLOW_ID`, a one-screen WhatsApp Flow (`infra/whatsapp/rating-flow.json`): three choices
    (Excellent / Okay / Poor, the same scale as the car-delivery rating) and an optional note.
  - Without it, three buttons and no note.
  - The conversation's id travels in the form's `flow_token` (`sallimhum-rating-<id>`) and in the buttons, and is
    also kept on the customer's chat state. That Meta returns `flow_token` inside `response_json` is **unverified**;
    the kept id covers it either way.
- **Where it shows**: the rating as a pill on the conversation (list and page) and the note on the conversation page,
  in Requests → Conversations.

## Amendment 2026-12-14: the customer hears the decision on a booking

- The owner's words: "Customers must have confirmation or decline messages (in WhatsApp) for their reservation
  requests".
- **Confirmation (`booking.confirmed`):** sent when an admin turns a booking into a project. It gives:
  - the reference (B-…);
  - the project's start at its place («الخميس 14 يناير 2027، 8:00 م»);
  - the place's name;
  - that the team will contact the customer before the event.
- **Apology (`booking.declined`):** sent when an admin declines a booking. It gives the reference, and invites the
  customer to reply for another date. The reply reaches the front desk as usual.
- **Delivery:**
  - The message goes to the number that sent the request, in the request's language.
  - It is queued in the same transaction as the decision (dedupe key).
  - The apology is sent once per booking. Declining again after reopening sends nothing more.
  - The confirmation is sent once per project. A booking whose project was deleted and that is converted again
    confirms the new project's date and place.
  - Deleting a project does not message the customer.
  - Inside the 24-hour window it is a plain message; after it, the approved Utility template. In Arabic that is
    `booking_confirmed_ar` / `booking_declined_ar`; in English `booking_confirmed` / `booking_declined`. New templates
    get one template per language from the start, so a language Meta recategorises never blocks the other.
- **Only decisions send:** "Contacted" sends nothing. Supervisors cannot decide (403).
- **Customer-page bookings** (ADR-0029) are told like WhatsApp ones, without being marked «تم التواصل» first.
  - The owner's words (2026-12-16): "make sure when someone reserve from the website, they still get approve or
    reject on their requests".
  - Their number was typed by whoever filled in the form, so a junk request may carry a stranger's number. Declining
    such a booking offers «طلب مزعج — اعتذر دون رسالة»: the admin's explicit call, audited (`customer_told: false`).
    Without it, the apology is sent.
  - This replaces the 2026-12-14 rule (told only after «تم التواصل»), which left website customers without an answer
    whenever the team decided straight away. The security review's concern, no message to a stranger's typed number,
    is now handled by the admin's spam choice rather than a status the team must remember to set.
- **In the app:**
  - «اعتذار عن الحجز» now asks once more, because it messages the customer.
  - The project form says that creating the project sends the confirmation.
- **BLOCKED:** until the four templates are approved and the messages are observed on a real phone. Before approval, a
  decision outside the window fails to send and shows in the messages needing attention.
