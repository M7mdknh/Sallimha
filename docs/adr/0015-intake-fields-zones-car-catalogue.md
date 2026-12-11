# ADR-0015 — No floor or "no plate" at intake, zones added by admins, make and model from a catalogue

- Status: **Accepted 2026-11-19**, from the user's message of 19 Nov 2026 (screenshots of the parking stage and the
  plate field).
- Amended by ADR-0019 (2026-12-11): zones can be renamed and turned off, and each project adds or hides zones.
- Supersedes:
  - **ADR-0013 decision 4's "no readable plate" path:** a plate is now always entered.
  - **The floor field at parking (ADR-0013 decision 5).**
  - **The free-text "make and colour" description in the valet app.**
- Unchanged:
  - Saudi and other plates (ADR-0013).
  - Zone and spot required, with the short description and optional pin.
  - Corrections, Start over, two jobs and the open list (ADR-0014).
  - The supervisor's relayed registration, which may still describe a car in words.
  - The retired valet WhatsApp flow.

## Decisions
1. **No floor at parking or moves.** The server still accepts it, and places recorded earlier still show it.
2. **No "no plate / unreadable".** The app and the supervisor's forms offer a Saudi plate or a plate as written. The
   server refuses `plate_kind=NONE` for new entries (`plate_required`). Older tickets keep their data, and a correction
   opens them as "other plate".
3. **Zones added by admins.**
   - Settings → **Parking zones**: per venue, the zone list and an Add form.
   - `POST /api/venues/<id>/zones`, admin only, audited as `venue.zone_added`.
   - The code is 1–6 Latin letters or digits, stored upper-case and unique per venue whatever the case. Arabic and
     English names are required.
   - Valets see a new zone at once. Zones cannot yet be removed or renamed (not asked; offered as a follow-up).
4. **Make, model and colour from lists.**
   - **Data:** the catalogue is a local table (`VehicleMake`, `VehicleModel`), loaded by migration 0013 from the dated
     file `ops/data/vehicle_catalogue_2026_11.json`. It is never edited in place; an update is a new file plus a
     migration.
   - **Contents:** 101 makes and 1,950 models, built from:
     - the MIT-licensed global-car-models list (cleaned);
     - the Saudi new-car pages of ksa.yallamotor.com, for the Chinese brands sold in the Kingdom and for 41 Arabic
       make names.
   - Search-only spellings include the everyday جمس for GMC. Licences and provenance are in `ops/data/README.md`.
   - **The valet app:**
     - A searchable list (Arabic or Latin; hamza forms, ة/ه, ى/ي, digits and spaces ignored), keyboard and screen
       reader friendly.
     - The make is required. The model is optional and filtered by the make. The colour is chosen from 14 fixed
       colours.
     - When a car is missing from the list, the valet uses what they typed, marked as not from the list, so nobody is
       blocked.
   - **The server:**
     - Checks the make (picked or typed, at least two characters) and that a picked model belongs to the make.
     - Refusals: `vehicle_make_required`, `vehicle_model_invalid`.
     - Stores `vehicle_make`, `vehicle_model` and `vehicle_colour` on the ticket.
     - Composes the description in the valet's language (for example "تويوتا Camry أبيض").
   - Corrections open with the car as picked.
   - **Why a local table and not a live API:** the venue's connection must not decide whether a car can be
     registered, and the free APIs do not cover the Saudi market (NHTSA vPIC is US-only; the free list lacked
     Changan, Haval and Jetour).
   - **A complete GCC catalogue in Arabic and English** is sold by AlgoDriven (Car Catalogue API; pricing on
     request) and Database Atlas (a downloadable GCC file). Neither was signed up for: purchase needs the owner's
     approval.
5. **Google Maps.** Nothing changes in the code. The owner provides a browser key and a Map ID (see the report and
   docs/staging/google-maps.md). Without them, parking still works with the zone, spot and description.

## Consequences
- **Tests:** `tests/app/test_vehicle_catalogue.py` and `tests/app/test_zones.py`; the no-plate test is replaced by
  `plate_required`; every app test now picks a car from the catalogue; Playwright picks from the lists.
- **Acceptance tests:** AT-88 to AT-90 are new; AT-01 and AT-03 are unchanged.
- **Models are in Latin script only**, and Arabic make names cover the 41 verified makes. Others show their Latin
  name.
