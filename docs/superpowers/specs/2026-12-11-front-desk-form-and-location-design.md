# Front desk v2: booking form, location, clearer menu, back and cancel (design)

- Date: 2026-12-11. Extends ADR-0020.
- The owner's words: "display a calendar or time slots (from - to), because writing them is not efficient"; "when
  asking for the place, the location must be sent as well and shall appear appropriately in the web site";
  "(اطلب سيارتي (جوالي خارج الخدمة"; "a go back button when I entered a place by mistake or cancelled my customer
  service"; "check best practices to design an overall better experience". Approach A chosen ("build A").

## Approaches
- **A. A WhatsApp Flow (chosen).** A form inside WhatsApp with a calendar and from/to time lists. It needs
  business verification (the owner confirmed) and a Flow published once in WhatsApp Manager.
- B. Chat lists (dates and hourly times, at most 10 rows each). No Meta setup, but clumsy. This stays as the fallback
  while no Flow is configured.

## Customer journey
1. **Menu** (always an interactive list, so each row can have a second line):
   - ticket holders only: **اطلب سيارتي** / "Request my car", second line "التذكرة على هذا الرقم";
   - **احجز سلّمهم** / "Book Sallimhum";
   - **اطلب سيارتي** with the second line **جوالي خارج الخدمة** / "Request my car", second line "My phone is off";
   - **تواصل معنا** / "Talk to us".
2. **Booking**
   1. The bot sends a Flow button, "Fill in the booking". The form has two screens:
      - screen 1: name, event type (list), place name, expected cars;
      - screen 2: date (calendar, from today to a year ahead), **from** and **to** (30-minute lists; a "to" earlier
        than "from" means the next day), notes (optional).
   2. On Submit, the bot asks for the **location** with WhatsApp's "Send location" button. The customer can also
      choose **Skip**.
   3. The bot shows a summary with **Send**, **Edit** (reopens the form with the typed fields filled in; type, cars, date and times are picked
      again, build decision) and **Cancel**.
3. **Phone off**
   1. Place: the places running a project now, or **Another place**. Another place asks for the location pin, or for
      the name to be typed.
   2. Then the original number, then the plate.
4. **Talk to us**
   - The opening message has an **End conversation** button. It closes the conversation and returns the customer to
     the menu.
5. **Every question** has **رجوع** (back to the previous question) and **إلغاء** (cancel, back to the menu). Each
   question also shows its progress, for example "(2 of 4)".
   - Typed text where a choice is expected gets the buttons again.
   - Confirmations carry a reference number, for example "B-1042".
   - The support reply sets an expectation of when someone will answer.

## Website
- **Bookings** shows:
  - the date, the from–to times and the place name;
  - an **Open in Maps** link built from the shared pin (`https://www.google.com/maps?q=lat,lng`, no key);
  - the address, when WhatsApp sends one.
- **Car help** shows the pin in the same way, when one was shared.

## Data
- `BookingRequest` gains: date, start time, end time, ends-next-day, latitude, longitude, location name, location
  address. The old text fields stay for older rows and for the fallback.
- `CarHelpRequest` gains latitude, longitude, location name and location address.
- Inbound parsing gains:
  - `location` messages;
  - Flow replies (`interactive.nfm_reply`, response JSON). The exact shape is to be confirmed against Meta's Flows
    webhook documentation during the build.

## Setup (BLOCKED until the owner does it)
1. Publish the Flow JSON from the repository in WhatsApp Manager → Flows.
2. Put the Flow's id in Vercel as `WHATSAPP_BOOKING_FLOW_ID` (Config).

Without that id, booking uses the chat questions. Real-phone checks stay BLOCKED until they have been done.

## Left to the builder
- Wording in both languages, within WhatsApp's limits: buttons 20 characters, list rows 24, row descriptions 72.
- Time slots every 30 minutes.
- The exact progress wording.
