# ADR-0029: A booking form on the customer page, beside WhatsApp

- Status: accepted by the owner on 2026-12-14.
- The owner's words: "add a simple thing in the first main page, let customers be able to reserve from the page
  alongside with the WhatsApp (keep the WhatsApp process, only add another way there)".
- Amends ADR-0021 (the customer page had WhatsApp as its only way in) and ADR-0020 (bookings came only from the
  WhatsApp front desk). The WhatsApp booking is unchanged.

## Decision

**On the page**
- The "Book Sallimhum for your event" section keeps its WhatsApp button. Under it, after «أو» / "or", a second button
  «عبّئ طلب الحجز هنا» / "Fill in the booking request here" opens the form in place.
- **Questions:** the WhatsApp booking form's own, with the same choices:
  - name, event type, place, date (today to a year ahead, Madinah time), from / until on the half hour (an end at or
    before the start is the next day), expected cars, optional notes;
  - plus the **mobile number** the team will contact, read as Saudi without a country code.
- **Mistakes** are shown at each field, with the first one focused.
- **After sending:** «وصلنا طلبك رقم B-…» / "We received your request B-…" and that the team will contact the number.
- The floating WhatsApp button hides while the form is open, so it never covers a field on a phone.

**On the server: `POST /api/public/booking`**
- No sign-in. The answers are checked as the WhatsApp form's are, then recorded as the same booking request
  (`frontdesk.record_booking`), with `source = WEB` (WhatsApp ones are `WHATSAPP`; migration 0022). It shows in
  Requests → Booking requests with «من الموقع · الرقم غير مؤكَّد» / "From the website · number not confirmed", and is
  converted to a project the same way.
- **Nothing is sent to WhatsApp when the form is sent.** The team's decision is always sent: a confirmation, or an
  apology unless the admin marks the request as spam (ADR-0020 amendment, rule of 2026-12-16). Nobody has confirmed that the number belongs to the person who typed it, and a
  first message outside the 24-hour window would need an approved template. The team contacts the number. Changing
  the booking's status or converting it sends nothing either.

**Against misuse**
- Each number may have 3 new page requests a day (`booking_limit`, 409). They are counted apart from the number's
  WhatsApp requests: someone typing another person's number never uses up that person's WhatsApp allowance.
- A shared WhatsApp pin is only ever added to a WhatsApp booking.
- Each address (IPv6 per /64) may send 5 in 15 minutes (`too_many_requests`, 429). The counter is the sign-in
  limiter's PostgreSQL table, under its own key. Every submission counts, so the deployed server must have the right
  `TRUSTED_PROXY_COUNT`; otherwise every visitor shares the proxy's address and the whole site gets 5 per 15 minutes.
  BLOCKED until checked on the deployed server.
- A hidden field that people leave empty is refused when filled.
- The 409 tells a visitor that a number already sent 3 page requests today. That reveals only page activity.

## Not done
- No confirmation message to the customer on WhatsApp (above).

## Verification
- `tests/messaging/test_web_booking.py`:
  - recorded like the WhatsApp form, nothing sent;
  - refusals per field;
  - the hidden field;
  - the per-number and per-address limits (IPv4 and IPv6);
  - the row the admin sees.
- `tests/e2e/customer-page.spec.ts`, desktop and phone: empty send shows the mistakes; a filled form gets a reference;
  the booking appears in the admin's booking requests. PASS locally. Nothing in it touches WhatsApp.

## Amendment 2026-12-16: events that end after midnight

Owner: most events end the next morning (start 15/12 at 7 PM, end 16/12 at 2 AM); a same-day morning end still
matters.

- **Rule (unchanged):** an end at or before the start is the next day; an end after the start is the same day. So
  7 PM → 2 AM is the next morning, and 1 AM → 5 AM or 9 AM → 11 AM stay on the same day. Nothing is guessed from the
  hour alone.
- **Website form:** the end is chosen after the start. Its list has the rest of that day, then «صباح اليوم التالي» up
  to noon, each group under its real date; every next-morning time says so. Changing the start clears the end.
- **Customer's summary on WhatsApp** (form, one message or chat): the end names its day, e.g. «2:00 ص (صباح الأربعاء 16
  ديسمبر)».
- **Requests page:** the team sees the same, with the date.
- **WhatsApp form (Flow), new version:** its end list is the same day's times, then «صباح اليوم التالي» up to noon,
  each saying so (ids `HH:MM+1`), with a line under it: «تنتهي بعد منتصف الليل؟ اختر من «صباح اليوم التالي».». A Flow
  cannot change a list after another answer, so both groups are always there. The app sends that list only with
  `WHATSAPP_BOOKING_FLOW_NEXT_DAY=true`, set together with the new version's `WHATSAPP_BOOKING_FLOW_ID` (an older
  form declares exactly its own data and may not open with more). Old answers (`HH:MM`) still follow the rule above.
- **Not done:** a converted project still records only its start (the project has no end time to fill).
