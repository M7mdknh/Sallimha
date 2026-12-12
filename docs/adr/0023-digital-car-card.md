# ADR-0023: Digital car card on WhatsApp

- Status: direction accepted by the owner on 2026-12-12 (the two choices below). The card's visual design is
  **proposed**: sample images were sent for review and are awaiting the owner's answer.
- The owner's words: "I will remove the cards that we planned to give to drivers, instead I want a "digital card" that
  driver will receive in WhatsApp after the car is parking to match him and deliver his car".
- The owner's choices (2026-12-12):
  - the card carries the car's photo ("Card + car photo");
  - the key tag stays ("Keep the key tag").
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
  - The car's first drop-off photo is drawn below when there is one. Without one (photos excused, deleted, unreadable
    or refused), the card goes alone. The **text version** is used only when the card cannot be drawn.
  - The message text says it is the car's card and to show it to the valet.
- **Drawn when the message is sent, never stored** (`messaging/card.py`):
  - from the ticket as it stands;
  - with the photo read only then (ADR-0016's guarantees: a deleted photo is never sent; the image goes only to Meta's
    media upload, never through a public link);
  - as a JPEG with no metadata copied from the photo.
  - Arabic is shaped by `arabic-reshaper` and `python-bidi` and drawn with Pillow's basic layout. Pillow's wheels do
    not include FriBiDi, so Raqm cannot be relied on in the deployed function.
  - Fonts (Noto, OFL) and the emblem are bundled in `services/api/messaging/card_assets`, because the deployed
    function's root is `services/api`.
- **Every number gets its card.**
  - A phone number corrected after parking (PARKED, RETRIEVING or READY) gets its own card, with the Request my car
    button.
  - The card is still sent while the car is being brought, because the valet checks it at handover.
  - A card queued for a number that has since been corrected is never sent.
- **Handover (ADR-0014):** the valet matches the ticket number and the plate with the car card on the customer's
  WhatsApp, then hands over the key.
  - A customer whose phone is off or lost goes through the supervisor, as before: phone-off car help, or assisted
    handover. There is no printed card to fall back on.

## Consequences
- Meta template: `guest_parked_photo` has new body text. Edit it only when no event is running: an edited template is
  back in review and cannot be sent until it is approved again. Until the edit, Meta sends the old text ("here is its
  photo") with the card image, which still works. `guest_ticket` is unchanged ("we will send you a photo" stays true:
  the card carries the photo).
- **Open question to the owner:** the card is an image, so it can be forwarded or screenshotted, for example to a
  driver collecting the car. Is a forwarded card acceptable at handover, or must the valet see it in the customer's
  chat with our number? Until answered, the valet matches number and plate, as before (ADR-0014).
- New dependencies: `pillow`, `arabic-reshaper`, `python-bidi`.
- **BLOCKED until observed on real phones:**
  - the card as a template image header outside the 24-hour window, and as the reply-buttons header inside it;
  - how the 1200 × 1200 card (1200 × 724 without a photo) is cropped in the chat bubble on Android and iPhone;
  - the card actually drawn on the deployed function (a missing font or library falls back to the text version with
    only a log line, so someone must see the image itself), and its drawing time.
