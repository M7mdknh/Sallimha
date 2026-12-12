# ADR-0023: Digital car card on WhatsApp

- Status: accepted by the owner on 2026-12-12, including the card's design from the sample images.
- The owner's words: "I will remove the cards that we planned to give to drivers, instead I want a "digital card" that
  driver will receive in WhatsApp after the car is parking to match him and deliver his car".
- The owner's choices (2026-12-12):
  - the key tag stays ("Keep the key tag");
  - after seeing the samples: "the card is good, but no need for the car pic", so the card carries no photo;
  - a forwarded card is acceptable at handover ("yes it is ok").
- Amends:
  - ADR-0022: the printed customer card is dropped;
  - ADR-0016: the parked message's image;
  - ADR-0014: the handover wording.

## Decision
- **No printed customer card.** The **key tag** stays (ADR-0022):
  - the valet types its number at registration, and the ticket takes it (`card_number` in the API, unchanged);
  - Settings → **Key tags** prints only the tags.
- **The digital card** is the image in "Your car is parked" (`guest.parked`, template `guest_parked_photo`):
  - plum band with the emblem;
  - "بطاقة سيارتك / Your car card";
  - the ticket number, large (the key tag's number);
  - the plate in a plate-shaped box;
  - make, model and colour in the customer's language;
  - the venue;
  - "Show this card to the valet when you collect your car".
  - **No car photo.** Drop-off photos are still taken and kept for the team, but are no longer sent to the customer.
    The **text version** is used only when the card cannot be drawn.
  - The message text says it is the car's card and to show it to the valet.
- **Drawn when the message is sent, never stored** (`messaging/card.py`):
  - from the ticket as it stands;
  - as a JPEG that goes only to Meta's media upload, never through a public link (as ADR-0016's photo did).
  - Arabic is shaped by `arabic-reshaper` and `python-bidi` and drawn with Pillow's basic layout. Pillow's wheels do
    not include FriBiDi, so Raqm cannot be relied on in the deployed function.
  - Fonts (Noto, OFL) and the emblem are bundled in `services/api/messaging/card_assets`, because the deployed
    function's root is `services/api`.
- **Every number gets its card.**
  - A phone number corrected after parking (PARKED, RETRIEVING or READY) gets its own card, with the Request my car
    button.
  - The card is still sent while the car is being brought, because the valet checks it at handover.
  - A card queued for a number that has since been corrected is never sent.
- **Handover (ADR-0014):** the valet matches the ticket number and the plate with the car card, then hands over the
  key. A **forwarded card is accepted**, for example by a driver collecting the car for the customer.
  - A customer whose phone is off or lost goes through the supervisor, as before: phone-off car help, or assisted
    handover. There is no printed card to fall back on.

## Consequences
- Meta templates: `guest_ticket` ("we will send you your car card") and `guest_parked_photo` ("here is its card …
  show the card to the valet") have new body text. Edit them only when no event is running: an edited template is
  back in review and cannot be sent until it is approved again. Until the edits, Meta sends the old text ("a photo",
  "here is its photo") with the card image, which still works.
- A forwarded or screenshotted card collects the car: the card is as good as a key to whoever holds it, like the
  printed card it replaces. A customer who loses control of it (a wrong forward) tells the team, and the supervisor
  checks identity at handover.
- New dependencies: `pillow`, `arabic-reshaper`, `python-bidi`.
- **BLOCKED until observed on real phones:**
  - the card as a template image header outside the 24-hour window, and as the reply-buttons header inside it;
  - how the 1200 × 724 card is cropped in the chat bubble on Android and iPhone;
  - the card actually drawn on the deployed function (a missing font or library falls back to the text version with
    only a log line, so someone must see the image itself), and its drawing time.
