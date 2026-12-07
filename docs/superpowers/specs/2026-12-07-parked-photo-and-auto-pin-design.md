# Parked message with photo and button; automatic parking pin — design

Date: 7 Dec 2026. Status: proposed; awaiting the owner's approval.

## Intent

The owner wants the customer's WhatsApp messages to follow the car:

1. When the valet confirms the customer's number: "we have received your car and are parking it".
2. When the valet finishes parking: "your car is parked", with a photo of the car.
3. A **Request my car** button, so a single tap brings the car.

They also want the car's location pinned automatically when the valet finishes parking, so the valet no longer has to
tap **Use my location**.

## What exists today (checked in the code)

- **First message (`guest.ticket`):** says "Welcome… your ticket is #012 at {venue}… we will confirm when parking is
  complete". It already carries the **Request my car** button.
- **Parked message (`guest.parked`):** "Your car is parked. Ticket #012". It has no photo and no button.
- **Photos:** the valet takes 4 drop-off photos before parking (`Media`, kind INTAKE). They are stored privately and
  never sent out.
- **Pin:** optional. The valet taps **Use my location** (browser geolocation, accuracy shown) or places the pin on the
  map. ADR-0013 says the location is asked for only when the valet taps.

## Owner's decisions (7 Dec)

- **Photo:** send the **first drop-off photo**. The valet takes no extra photo.
- **Button:** keep **Request my car** on the first message and add it to the parked message. An early request is
  already held until parking ends.

## Design

### 1. Customer messages

- **`guest.ticket` wording:** "We have received your car and are parking it now. Your ticket is {ticket} at {venue}.
  We will send you a photo when it is parked. When you are ready to leave, request your car here." Same variables
  (`ticket`, `venue`), same button.
- **New template `guest.parked_photo`:** an image header (the car), the body "Your car is parked. Ticket {ticket}.
  When you are ready to leave, tap Request my car", and the **Request my car** quick-reply button.
- **`guest.parked`** stays as the text version, now with the same body and button. It is used only when the ticket has
  no drop-off photo (a supervisor excused the photos), so the customer always gets the button.
- **In `complete_parking`:**
  - Issue a `guest_request` token for the active binding and queue `guest.parked_photo` with
    `media_key = <first intake photo's private storage key>`.
  - With no photo, queue `guest.parked`.
  - One dedupe key per ticket, as today.
- **The outbox row** gains a nullable `media_key` field (migration). `OutboundPayload` gains `image: bytes | None` and
  `image_type`. The worker reads the private file only at send time.
- **Cloud transport:**
  - Upload the photo with `POST /{phone-number-id}/media` (multipart: `messaging_product=whatsapp`, `type`, `file`).
    The upload returns an `id`.
  - Send the template with `{"type":"header","parameters":[{"type":"image","image":{"id":…}}]}`.
  - Upload failures are classified like send failures. An upload is not a message, so repeating it is harmless.
  - The send-side header shape comes from the Cloud API messages reference ("either `id` or `link`"). Meta's moved
    template page didn't confirm it, so it is marked **to be confirmed on staging**. All real WhatsApp checks stay
    **BLOCKED**.
- **Fake transport (simulator):** records the attached image on the simulated message (SIMULATED).
- **The photo** never leaves through a public link. The template inventory (catalogue `TEMPLATE_PARAMS`, onboarding
  doc section C) gains `guest.parked_photo` with an IMAGE header, and the contract test keeps the two identical.
- **Relevance hook:** `guest.parked_photo` is sent only while the ticket is still PARKED, the same rule as
  `guest.parked`.

### 2. Automatic pin

- **When the parking form opens** (stage 3, right after Start parking), the valet's phone starts watching its position
  (`watchPosition`, high accuracy). The watch stops when the form closes.
- **Each new reading** that is fresh and within 150 m replaces the automatic pin, so the pin follows the valet to the
  spot. Tapping **Parked** saves the latest reading, source `gps` with its accuracy, exactly as a tapped reading is saved
  today. No server change is needed.
- **Parked never waits** for a position. With no usable reading (permission denied, no signal), parking is saved
  without a pin, as today, and the existing messages explain why.
- **The valet stays in control:**
  - Placing or dragging the pin on the map stops the automatic updates.
  - **Clear** stops them too.
  - **Locate again** resumes them.
- **ADR-0016** records the change to ADR-0013 ("asked only when the valet taps"). The browser asks for location
  permission once.

## Non-goals

- No new photo at the spot.
- No map image in WhatsApp.
- No location sent to the customer.
- No change to who can request a car or how requests are checked.

## Tests

- **Backend:**
  - the ticket wording;
  - parked with a photo queues `guest.parked_photo` with the media key and a working request button, and that button
    requests the car;
  - parked without a photo queues `guest.parked` with the button;
  - the Cloud request body has the image header, and the upload request is built correctly (with no network);
  - the fake transport records the image;
  - the template inventory contract.
- **Browser (Playwright):**
  - with geolocation granted and emulated, the valet parks without tapping **Use my location**, and the saved place has
    a `gps` pin;
  - with permission denied, parking still completes with no pin.

## Changes made while building

- **No migration.** The photo is referenced by a reserved `__photo_id` parameter on the outbox row, following the
  existing `__code_id` precedent, instead of a new `media_key` column.
- **The outbox kind stays `guest.parked`** for both versions. Only the template differs, so the relevance hook, the
  dedupe key and the reports keep working.
- **The parked message is relevant only while the number it goes to is still active** (the advisor's review). A
  corrected number never receives the photo.
- **The automatic pin is dropped when the page is hidden** and taken again when the page is visible. Otherwise a phone
  that slept while driving would save the drop-off point.
