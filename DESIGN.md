# Sallimhum brand and interface system

Version 1.1 — 11 December 2026. Colours, fonts and interface rules are as approved on 15 Nov 2026 (v1.0.1 changed only
the CSS font inheritance, ADR-0005 C9). v1.1 records the identity the owner supplied on 7 Dec 2026, the name
سلّمهم / Sallimhum and its gold logo, which replaced the earlier سلّمها / Sallimha proposal, and the customer page
(ADR-0021). This is not a claim of a registered trademark or trademark clearance.

## Brand foundation
- Arabic name: **سلّمهم**. Never split or letter-space Arabic lettering.
- English name: **Sallimhum**. Keep this spelling in the UI and in public content. The repository and code keep the
  original project name, Sallimha.
- Registered establishment: **مؤسسة فريق سلمهم لصف السيارات** (fariq salammahum Establishment), Commercial
  Registration 7055500784, Madinah.
- Descriptor in the logo: **خدمة صف السيارات** / **VALET PARKING**.
- Brand line: **وصلت، والباقي علينا.** English adaptation: **Arrive. We’ll take it from here.** This is a service
  promise in tone, not a guaranteed retrieval time.
- Positioning: a calm, accountable valet service with a clear handoff at every stage.
- Personality: composed, clear, attentive. Operational confidence without luxury clichés or technology jargon.
- Principles: one obvious next action; show real status; preserve accountability; respect the guest's time.

## Logo system
The owner's logo is a round gold emblem of two hands, one receiving and one returning, above the name
**سلمهم**, "VALET PARKING" in purple and "خدمة صف السيارات" in gold. It was supplied as raster images; the files are
cut from them, not traced vectors. Ask the owner for the original vectors before print, signage or larger sizes.

Files in `brand/assets/` (provenance in its README):
- `sallimhum-logo.webp`: the full stacked logo, for **light** surfaces only (the sign-in card). Its purple lettering
  does not read on plum.
- `sallimhum-emblem.webp`: the emblem alone, cropped unscaled from the logo. Used on plum: the customer page.
- `sallimhum-mark-64.png` and `sallimhum-mark-128.png`: the emblem for the app header on plum and the browser tab.
- `og-image.png`: the full logo centred on paper, at 1200 × 630, for link previews.
- The `mark*.svg` and `logo*.svg` files are the earlier Sallimha proposal, kept for history. Do not use them.

Rules:
- Minimum emblem size: 24 CSS px. Below the full logo's legible size (about 160 px wide), show the emblem alone
  with a text accessible name.
- Do not stretch, rotate, recolour, add shadows or glows, or rebuild the wordmark in a font.
- Do not recolour the brand to WhatsApp green.
- Do not place the logo on busy photos.
- Never mirror the logo when the direction switches.
- Never upscale the raster files past their own size.

## Customer page (ADR-0021)
- The site root, for visitors. It is a Persuade surface and keeps the same tokens and faces.
- Plum owns the first viewport and the close, with the gold emblem as the one large object.
- The guest steps sit on a white ticket stub: a dashed tear and a big Western-digit ticket number, labelled as a
  sample.
- The paper ground carries organisers, the phone-off note and the registration badge, a white slip with the emblem.
- Every WhatsApp action is gold with plum text. A floating button appears on phones only while the page's own actions
  are off screen.
- Plum lettering colours: `#E4C68A` for gold text, `#F2EDF7` for body text and `#CFC4DD` for secondary text. Each is
  checked at AA or better.
- No government emblem: the registration links to the official record instead.

## Color tokens
| Token | Hex | Role |
|---|---|---|
| plum | #251B35 | Brand anchor, navigation, primary text on gold |
| purple | #62429B | Primary action and focus accents |
| gold | #C6A15B | Handoff accent, small highlights; not small text on white |
| paper | #F7F4EE | Warm page background |
| surface | #FFFFFF | Cards, dialogs, forms |
| ink | #25202D | Main content |
| muted | #655D70 | Secondary text |
| border | #DCD5E3 | Decorative separators; not sufficient by itself for input/focus boundaries |
| control-border | #857990 | Input boundary where required |
| success | #216E53 | Completed/ready semantic state |
| warning | #8A5B00 | Waiting/late attention |
| danger | #B42332 | Error, critical delay, active safety hold |
| info | #245EA8 | Informational/in-progress state |

Prefer mostly paper/white with plum typography and restrained purple/gold accents. A large operations dashboard should remain light and readable under venue lighting. Use white text on purple/plum; plum text on gold; ink/muted on paper or white. Gold-on-white and white-on-gold are decorative-only, not normal text combinations. Exact computed ratios are in `brand/contrast-report.json`.

Target WCAG AA contrast: normal text ≥4.5:1 and large text ≥3:1. Relevant UI boundaries/focus indicators require adequate non-text contrast too. Pair colors with labels/icons; never distinguish parked, ready and delayed by color alone. Final component accessibility must be tested, not inferred from the palette.

## Typography
Self-host bundled **Noto Sans Arabic** for Arabic and **Noto Sans** for English. Use Regular 400 and Bold 700. Font files and their distribution copyright/license notice are included in `brand/fonts/`; preserve that notice when distributing them. Do not load fonts from an external CDN in production by default.

| Role | Size / line height | Weight |
|---|---|---|
| Brand display / marketing | 40–56 px / 1.35 Arabic, 1.15 English | 700 |
| Screen title | 28–32 px / 1.4 | 700 |
| Section title | 20–24 px / 1.45 | 700 |
| Body / forms | 16 px / 1.65 Arabic, 1.5 English | 400 |
| Supporting text | 14 px / 1.6 | 400 |
| Ticket/status metrics | 28–36 px / 1.2 | 700, tabular numerals |

Font stacks are cross-script — Arabic: `"Noto Sans Arabic", "Noto Sans", sans-serif`; English: `"Noto Sans", "Noto Sans Arabic", sans-serif` — and the language rule applies from `html[lang]`, so Arabic text never falls back to a system font and mixed strings keep both faces.

No Arabic tracking. Do not shrink operational copy below 14 px to fit. Keep phone numbers, collection codes and machine identifiers in isolated LTR spans using `bdi`/`dir=ltr`; render Arabic prose RTL. Normalize input digits internally. Proposed UI default: 0–9 for operational identifiers to match WhatsApp, printed key labels and system exports. Dates/times localize to Asia/Riyadh; store UTC internally.

## Layout and components
- Spacing scale: 4, 8, 12, 16, 24, 32, 48, 64 px.
- Radius: 8 px inputs, 12 px cards, 16 px dialogs. Pills only for statuses and compact chips.
- Light border and restrained shadow; avoid glass panels, gradient-heavy backgrounds and decorative animation in operations.
- One primary action per panel, explicit destructive labels and confirmation for irreversible actions.
- Primary controls at least 44 × 44 CSS px; larger for mobile quick actions. Never put two dangerous/opposite actions tightly adjacent.
- Keyboard focus: visible 2 px purple outline with a light offset gap. On dark surfaces use a light contrasting focus ring.
- Motion: 120–180 ms subtle transitions; honor reduced motion. No auto-animated status that implies live data when disconnected.
- Empty states explain the next useful action. Loading, failed, stale and offline states are separate components.
- Prefer clear iconography plus labels. Never use a car illustration as the only action label.

## Console hierarchy
Supervisor home starts with attention: unaccepted/expired tasks, oldest queued request, failed guest contact, critical delays and safety incidents. Then show state counts, live requests and team availability. Scope the screen visibly to one event. No executive charts above urgent work.

Admin adds the dashboard, event setup, team directory, reports, incident closure, timing/template/retention settings, restricted exports and the WhatsApp status (three roles since ADR-0011). Permission-specific navigation must agree with server authorization.

Each live request row includes ticket, vehicle identifier, elapsed wait, stage, assignee, location/key reference as authorized, and the relevant action. Show timestamp of last refresh and stale banner on connection loss. Full guest phone is revealed only for an authorized operational need and audited when appropriate.

## WhatsApp visual limits and tone
The PDF message cards are visual illustrations, not custom WhatsApp UI or guaranteed template layouts. Actual WhatsApp bubbles, typography, colors and buttons are controlled by WhatsApp. Brand the sender profile, logo and message wording; do not promise a purple chat interface.

Use concise Arabic: “استلمنا طلبك”، “طلبك في الانتظار”، “جارٍ إحضار مركبتك”، “مركبتك جاهزة”. Never say retrieval is underway when only queued. Use “تعذّر إرسال الرسالة. تحقّق من الرقم.” instead of technical provider errors. Staff messages identify the ticket and next action without jargon. See complete bilingual messages in `docs/04_WhatsApp_and_Messages.md`.

## Implementation assets and review
`brand/tokens.json` is the source of palette/spacing/type values; `brand/tokens.css` is the starter CSS mapping. Use semantic names, not scattered raw hex values. The included PDFs and PNG are review references, not app code. Approve the visual direction before creating screen implementations. Any change to the identity should update DESIGN.md, tokens and assets together.

