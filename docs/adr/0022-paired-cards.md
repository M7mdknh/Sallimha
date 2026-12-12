# ADR-0022: Paired cards (key tag and customer card)

- Status: accepted by the owner on 2026-12-11. **Amended by ADR-0023 (2026-12-12):** the printed customer card is
  dropped in favour of a digital card on WhatsApp. The key tag and its number stay.
- The owner's words:
  - "to make sure that the person who owns the car is the person standing in front of us we will implement two ends
    cards, one that has a logo in a side and the number in the other side. and for the car owner … a small card that
    have the logo in a side and the QR code for the website with the number matching";
  - "I want the card to be complementary … the traditional way is still valid";
  - "the valet entering the card is required now and the system still run the same way in other processes".
- Amends ADR-0014 (handover check) and the ticket numbering.

## Decision
- **Two printed cards share one number, 001–999:**
  - a **key tag** (30 × 50 mm, punch hole, logo on one side, number on the other) clipped to the key;
  - a **customer card** (86 × 54 mm: the logo on one side; on the other, a QR code to https://www.sallimhom.app and the
    number) kept by the customer.

  The QR code is the same on every card, never a per-card link, so cards work in every project and carry no
  credential.
- **The valet must type the card number when registering a car.**
  - It becomes the ticket number, so the WhatsApp ticket, the key tag and the customer card all show it (`#027`).
  - `POST /api/valet/intake` requires `card_number`.
  - The registration screen asks for it first, and Start over keeps it.
- **Cards are reused.**
  - A number is held, per project, only while its car is still with us: the constraint is
    `uniq_active_display_number_per_event`, which excludes DELIVERED and CANCELLED tickets.
  - A number in use is refused with `card_in_use`, and nothing is registered.
  - Registrations made without a card (the retired WhatsApp flow, setup commands) take the next number a card does not
    hold.
- **Handover:** the valet matches the ticket number with the customer's **card or** their **WhatsApp ticket**, checks the
  plate, then hands over the key. Everything else is unchanged:
  - the phone-off request on WhatsApp;
  - supervisor-assisted handover for someone with neither;
  - safety holds.

  A lost card is handled like any identity question today: by the WhatsApp ticket, or by the supervisor.
- **Printing:** Settings → Paired cards prints A4 sheets for any number range.
  - Key tags: 30 per sheet. Customer cards: 10 per sheet.
  - Each sheet is a front page followed by a back page, whose columns are mirrored for a long-edge double-sided flip.
  - Print at actual size, cut on the hairlines, punch the tag hole, and laminate.

## Not changed
- The supervisor's relayed registration (staff devices down) still numbers automatically. Write the number on its card
  by hand or relay the registration later.
- Two projects open at the same time can use the same numbers, so keep one set of cards per site.
