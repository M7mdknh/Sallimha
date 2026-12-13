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
  (`frontdesk.record_booking`). It shows in Requests → Booking requests and is converted to a project the same way.
- The audit entry `frontdesk.booking` carries `source: "web"` (WhatsApp ones carry `"whatsapp"`).
- **Nothing is sent to WhatsApp.** Nobody has confirmed that the number belongs to the person who typed it, and a
  first message outside the 24-hour window would need an approved template. The team contacts the number.

**Against misuse**
- Each number keeps the WhatsApp limit of 3 new requests a day (`booking_limit`, 409).
- Each address (IPv6 per /64) may send 5 in 15 minutes (`too_many_requests`, 429). The counter is the sign-in
  limiter's PostgreSQL table, under its own key.
- A hidden field that people leave empty is refused when filled.

## Not done
- No mark on the booking row in Requests showing it came from the page: that needs a migration, left until asked.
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
