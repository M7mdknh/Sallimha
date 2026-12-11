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
  - The guest steps sit on a white ticket stub, and their stamps turn gold in turn as the stub comes into view.
- **Link previews:** `og:` tags give a title, a description and `brand/assets/og-image.png`, the supplied logo centred
  on paper at its own size.

## Later
- Social links, when accounts exist.
- Photos.
- Sharper emblem artwork from the owner's vector originals.
- A page for the planned system-rental offer.
