# ADR-0021: Customer page at the site root

- Status: accepted by the owner on 2026-12-11.
- Request: "a page for customers, like info page, social media, a big whatsapp widget, and the Ministry of Commerce
  verification as we have a commercial registration. This page will be the interface of the project that we will put
  in the WhatsApp and social media." Layout approved from a text sketch; registered Arabic name supplied.
- PRODUCT.md listed "marketing" as out of scope for V1. The owner's request outranks that default; this ADR records the
  change.

## Decision
- **Where:** `/` shows the customer page to anyone not signed in.
  - Signed-in staff are sent to their screens as before.
  - Staff sign in at `/login`, linked as "Team sign-in" in the page footer.
  - The page is its own code chunk: staff screens never load it, and it never loads them.
- **Content:**
  - the brand line and what and where (valet parking for events in Madinah);
  - what guests receive on WhatsApp, using the product's real message wording with a labelled sample ticket number;
  - how organisers book (on WhatsApp; a price comes afterwards);
  - phone switched off;
  - the registration;
  - a closing WhatsApp action.

  The owner has no social accounts yet, and no photos, prices or metrics are shown. Each is added when the owner
  supplies it.
- **WhatsApp:**
  - one large action in the first viewport, with the QR code beside it on wide screens;
  - one in the organisers' section and one in the close;
  - a floating button on phones, shown while neither of the page's own actions is on screen.

  All of them use the front desk's public number and ready message (`WHATSAPP_DISPLAY_NUMBER`). These come from
  `GET /api/public/contact`, which needs no sign-in and returns only the number, the text, the link and the QR code.
- **Registration:**
  - the registered name "مؤسسة فريق سلمهم لصف السيارات" (in English, fariq salammahum Establishment);
  - registration number 7055500784;
  - Madinah;
  - a link to the official Saudi Business Center record, the URL the certificate's QR code carries:
    `qr.saudibusiness.gov.sa/viewcr?...`.

  No government emblem is used: on a private site it could read as an official endorsement.
- **Look:**
  - The brand's plum and gold. The gold emblem, cropped unscaled from the supplied logo, sits on plum, where the
    logo's purple lettering would not read.
  - The guest steps sat on a white ticket stub, with stamps that turned gold in turn; since 2026-12-14 a phone-shaped
    video stands there instead (amendment below).
- **Link previews:** `og:` tags give a title, a description and `brand/assets/og-image.png`, the supplied logo centred
  on paper at its own size.

## Later
- Social links, when accounts exist.
- Photos.
- Sharper emblem artwork from the owner's vector originals.
- A page for the planned system-rental offer.

## Amendment 2026-12-14: a video in the hero instead of the ticket stub

- The owner's words: "make the aspect ratio like a phone so it plays in phone place in the home page"; "our added value
  is speed service and WhatsApp is the tool, so selling the efficiency is better"; "add motions and transitions and a
  music or voice over (like tap and send or click sounds)".
- **The video:** 56 seconds, 1080 × 2340 (19.5:9), in the visitor's language (`/video/sallimhum-ar.mp4`, `/video/sallimhum-en.mp4`,
  with a poster for each). It replaces the ticket stub in the hero.
- **The four steps:** book on the website, drop-off at the door, request from the seat, ready before the door.
- **Real screens:** the steps run on the guest's WhatsApp and the valet app, with the product's own messages and card for
  a sample ticket. «مثال توضيحي برقم تذكرة تجريبي» is shown on the video and under it.
- **Speed without numbers:** the times on the messages are illustrative. No times saved and no counts are claimed.
- **Sound:** synthesised music and interface cues, so there is nothing to license.
- **Playback:**
  - The video starts muted (browsers allow only that) and loops.
  - Pause and Sound buttons are always there.
  - With reduced motion preferred, it does not start by itself.
- **Source:** `marketing/video` (README). Change the words there and render both languages again.
- **2026-12-14, later:** the page explains the service in its own words, with the video as an illustration. The owner's
  words: "the video not suppose to be the main source of information the website is".
  - A "كيف تعمل الخدمة / How it works" section follows the hero, with the same four steps in words and what each side
    gains (organiser, guests, valet team).
  - The hero line now speaks of speed instead of WhatsApp.
  - The video's frame is `.lp-device`. Its first name, `.lp-phone`, was already the phone-off section's class, which
    turned that section into a tall dark box.
- **2026-12-14, the video's structure:** the owner did not want the frame split between a caption area and the screen.
  - Each step now opens with a full-screen card: step number, title, what happens, and where the example plays.
  - The real screens follow at full size, with a small label over the status bar saying whose screen it is.
  - The frame is 19.5:9 (1080 × 2340), and the page's phone frame is a little larger: up to 350 px on phones, 390 px
    on wide screens.
