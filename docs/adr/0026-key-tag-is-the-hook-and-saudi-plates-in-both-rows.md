# ADR-0026: The key tag's number is the hook; Saudi plates in both rows

- Status: accepted by the owner on 2026-12-13.
- The owner's words:
  - "the option «رقم الخطاف» has unclear function … it suppose to match the medal number, but when I put a different
    number it crashes, it suppose to make sure that it is the same. Also make sure both inputs have the same title";
  - "the options 'spot' needs an example";
  - "I want the Saudi plates to be both Arabic and English (translated automatically based on the official way —
    which also will rejects any non-existing letters like خ ف ز)".
- The owner's choices:
  - "Tag number = hook";
  - "J B A (mirrored)" for a plate whose Arabic letters read «ا ب ح».
- Amends:
  - ADR-0022: the key tag;
  - ADR-0005 C1: hooks on the place's key board;
  - ADR-0013: plate entry.

## Decision

**Key tag = hook**
- At parking, the field is **«رقم الميدالية» / Key tag number**, the same title as at registration. Its hint says it
  is the number on the tag clipped to the key.
- The typed number must be the ticket's number, or it is refused with `tag_mismatch` and nothing is saved. The
  message tells the valet to check the tag on the key.
- The key hangs on the hook with that same number, so the place's hook count no longer limits it (tags are
  001–999). A hook already holding another key (`hook_occupied`) is reported to the supervisor.
- The same rule applies when a car is moved and at a custody handover with a new place: the key keeps its tag's
  hook.
- The supervisor's outage recording takes the key tag's number as the ticket number and the hook. A number still in
  use is refused with `card_in_use`.
- The spot field shows an example: «مثال: 12 أو B-07» / "e.g. 12 or B-07".

**Saudi plates in both rows**
- **Entry:** the valet types the three letters in either script, in reading order, and the digits. Letters not on
  Saudi plates are refused (`plate_letter_unknown`), for example خ, ف, ز, ث, C and Q.
- **The 17 letters:** ا A, ب B, ح J, د D, ر R, س S, ص X, ط T, ع E, ق G, ك K, ل L, م Z, ن N, هـ H, و U, ى V (Wikipedia,
  "Vehicle registration plates of Saudi Arabia").
- **The English row is written left to right while the Arabic is read right to left**, so the English letters are the
  Arabic ones in reverse reading order: «ا ب ح» ↔ "J B A". Wikipedia states the direction; the owner confirmed the
  example.
- **Stored and shown:** `ا ب ح ١٢٣٤ | J B A 1234`, the Arabic row with Eastern Arabic digits and the English row
  with Western digits. The valet's preview draws the two rows like the plate: digits on the left, letters on the
  right, Arabic above.
- **On the customer's digital card** (ADR-0023), the plate is drawn like a Saudi plate, as the owner asked ("make
  the plate in the digital card design as a Saudi plate"):
  - white, with a black border;
  - the Arabic row above the English row, digits on the left and letters on the right, with the plate's dividing
    lines;
  - the side strip with «السعودية» and K S A.

  The national emblem is left out on purpose, so the card can never pass for an official plate. Other plates stay
  in a plain box.
- **The search key is the English row** (`JBA1234`). A search typed in Arabic (in reading order) or in English finds
  the same car.
- **Migration 0020** rewrites existing Saudi plates once into the two rows and the new key.

## Consequences
- The place's "key hooks" figure is now informational for parking. It still limits nothing else.
- BLOCKED until observed: a real plate checked against the two-row display at a venue.

## Amendment 2026-12-17: a hook still holding an earlier project's key
Hooks belong to the place and keep a key across projects until it is released (ADR-0005 C1), while card numbers are
checked per project. A card whose hook still held another car's key was accepted at registration and refused only at
parking («خطاف هذا الرقم مشغول»), as the owner found. Now the registration (valet or supervisor) refuses such a card
(`card_hook_held`, naming the car and project), and a refusal at parking names the car holding the hook. The admin
frees it with «تحرير المفتاح والمركبة» under Carryover.
