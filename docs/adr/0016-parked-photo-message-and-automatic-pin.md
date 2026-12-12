# ADR-0016 — Parked message with the car's photo and Request my car; automatic parking pin

- Status: **Accepted 2026-12-07**, from the owner's request and approval of 7 Dec 2026. **Amended by ADR-0023
  (2026-12-12):** the parked message's image is now the customer's digital card, without the car photo. Drop-off
  photos are still taken and kept for the team; they are no longer sent to the customer.
  (`docs/superpowers/specs/2026-12-07-parked-photo-and-auto-pin-design.md`).
- Amends:
  - **ADR-0013, the pin "asked when the valet taps, never in the background":** the parking form now follows the
    phone's position while it is open.
  - **docs/04's customer copy for "Registered" and "Parked".**
- Unchanged:
  - The pin rules (gps ≤ 150 m with its accuracy, or a placed pin; never the venue centre).
  - **Parked** never waits for a position.
  - Who can request a car, and how a request is checked.
  - The open list and handover (ADR-0014).

## Decisions
1. **First message.** "We have received your car and are parking it now", with the ticket number and venue. It keeps
   the **Request my car** button, so an early request is still held until parking ends (AT-04).
2. **Parked message.**
   - "Your car is parked", with the **Request my car** button, sent with the car's **first drop-off photo** (the
     lowest-numbered intake photo not deleted). No extra photo is taken.
   - Templates: `guest_parked_photo` has an IMAGE header. `guest_parked` is the text version, used when there is no
     photo (a supervisor excused the photos) or when the photo can't be sent at the time of sending: deleted,
     unreadable, not JPEG/PNG, or over 5 MB.
   - The outbox kind stays `guest.parked`. The photo is referenced by `__photo_id` and read only at send time. The
     message is dropped as obsolete if the number it was queued for has been corrected meanwhile.
3. **The photo leaves only to Meta, never through a public link.**
   - The Cloud transport uploads it to `/{phone-number-id}/media` and sends it by id. Meta keeps uploaded media for 30
     days.
   - An upload failure, or an upload with an unknown outcome, is retried; no message is sent without its photo.
   - Inside the 24-hour window the photo is the reply-buttons message's image header (Meta's documented shape, read
     7 Dec 2026). Outside it, it is the template's header parameter, which is **to be confirmed on staging**.
4. **Automatic pin.**
   - While the parking form is open and the page is visible, the phone's position is watched (high accuracy). Each
     usable reading (fresh, ≤ 150 m) replaces the automatic pin, so the pin follows the valet to the spot. **Parked**
     saves the latest one.
   - When the page is hidden (screen locked, another app), the watch stops and an automatic pin is dropped: a sleeping
     phone could otherwise keep the drop-off point. It is taken again from new readings on return.
   - Placing the pin on the map or tapping **Remove** stops the automatic updates. **Locate me again** resumes them.
   - The browser asks the valet for location permission. If they refuse, parking is saved without a pin, as before.

## Consequences and limits
- **Underground or indoors** the last usable reading may be where the signal was lost, for example a garage entrance.
  The pin shows its accuracy and the zone, spot and description stay authoritative (ADR-0013).
- **Battery:** the watch runs only while the parking form is open.
- **Not verified on real handsets (BLOCKED until staging):**
  - how often iPhone and Android deliver updates to a web page;
  - whether the permission prompt appears only once per site;
  - the photo template's approval and how it displays in WhatsApp.
- **Retention:** deleting intake photos (docs/runbooks/retention-deletion.md) removes them from our storage. Copies
  uploaded to Meta expire there after 30 days.
