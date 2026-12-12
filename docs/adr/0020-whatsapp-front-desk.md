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

## Amendment 2026-12-12: booking by chat while the form waits for verification

Meta requires business verification before the booking form (Flow) can be published, so the chat questions are the
booking path for now. They were made quicker and clearer. The form remains the target: setting
`WHATSAPP_BOOKING_FLOW_ID` switches to it with no other change.

**Date**
- A list of today and the next seven days ("السبت 12 ديسمبر", second line اليوم / غدًا), plus Back and Cancel.
- The customer can also type a date:
  - words: اليوم, بكرة, بعد بكرة, today, tomorrow;
  - numbers, day first: 25/12, 25-12-2026, 2026-12-25;
  - a day and a month name: 20 ديسمبر, Dec 20.
- Arabic-Indic digits are accepted.
- Without a year, the next such day is used.
- Only today up to a year ahead counts, in the Gregorian calendar (as in the form).
- A date that cannot be read, or has passed, is asked again with the same list.

**Start time**
- Eight times suited to the type of event:
  - weddings and parties: 4 pm to 11 pm;
  - conferences: from 7 am;
  - other events: a spread through the day.
- The customer can also type a time: "8:30 م", "٨ مساءً", "8 ونص م", "8pm", "20:30".
- A typed time with no am or pm, such as "8:30", gets two buttons, 8:30 am and 8:30 pm.

**End time**
- Offered as durations from the start: 2, 3, 4, 5, 6, 8 and 12 hours.
- Each row shows the clock time, with a second line such as "5 ساعات · اليوم التالي".
- A typed end with no am or pm is whichever comes next after the start.
- An end equal to the start is asked again.

**What the team sees**
- Chat answers are now stored like the form's (ISO date, "HH:MM"), so the team sees the real date and times.
- An end at or before the start is the next day.

**Edit**
- On the summary, Edit opens a list of the answers, each with its current value as the second line.
- Choosing one asks only that question and returns to the summary.
  - Time asks for the start, then the end.
  - Place asks for the place, then its location.
- Back from that question returns to the summary unchanged.
- With the form, Edit still reopens the form.

**Payloads:** `desk:date:<ISO date>`, `desk:start:<HH:MM>`, `desk:until:<HH:MM>` and `desk:fix:<answer>`. Each is
accepted only on its own question:
- a date must be within the offered eight days;
- a time must be a valid HH:MM.

`desk:end` stays End chat.

**BLOCKED until observed on a real phone:** the list rows and their second lines, as above.
