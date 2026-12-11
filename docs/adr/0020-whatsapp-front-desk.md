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
