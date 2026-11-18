# Vehicle catalogue data (ADR-0015)

`vehicle_catalogue_2026_11.json` feeds the make and model lists in the staff app. A data migration loads it, and the
file is never edited in place: an update is a new dated file plus a new migration.

**Sources:**
- [global-car-models](https://github.com/serhatkildaci/global-car-models), MIT licence (see
  `LICENSE-global-car-models.txt`). Used for the brands and models, cleaned:
  - parentheticals removed;
  - "Serisi" → Class/Series;
  - Turkey-only brands (Tofaş, TOGG) dropped.
- [ksa.yallamotor.com](https://ksa.yallamotor.com/new-cars) new-car pages, fetched 19 Nov 2026. Used for:
  - the models sold new in Saudi Arabia for Changan, Haval, Jetour, GAC, Geely, Chery, Hongqi, MG, BYD, Exeed, Tank,
    Great Wall and JAC;
  - the Arabic make names, as written on its Arabic pages. Makes without a verified Arabic name show their Latin
    name.

**Search-only spellings** (`aliases`, never displayed): شيفروليه, مرسيدس-بنز, جمس (GMC), هونداي.

**Not covered:** models are in Latin script only, and the list is not exhaustive. Valets can type a make or model that
is missing. A complete GCC catalogue in Arabic and English is available commercially (for example AlgoDriven's Car
Catalogue API); see ADR-0015.
