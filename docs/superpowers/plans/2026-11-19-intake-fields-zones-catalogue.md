# Intake fields, zones and the car catalogue — plan and ledger (2026-11-19)

Source: the user's message of 19 Nov 2026 (two screenshots of the parking stage and the plate field):
- "the floor is not a good input at the stage"
- "dividing places in zones is good but give me the option to increase them"
- "for the car type and name, search for an API ... a drop box with the ability to search on the list not to
  mistype"
- "Remove the لا توجد / غير مقروءة"
- for the location: "when you finish everything tell me the api you need for me to put it"

Decisions go in ADR-0015. Executed inline (no subagents); TDD per task; ledger below.

## Global constraints
- The server is the authority for every field; the app only helps entry.
- Nothing is purchased or signed up for. Paid car-data sources (AlgoDriven, Database Atlas) are a recommendation that
  needs the owner's approval.
- Car data is local (no runtime call to a third party at the venue). Sources are recorded with their licences.
- The existing ADR-0013 and ADR-0014 behaviour is unchanged unless named here. The retired valet WhatsApp flow is
  untouched.

## Tasks
1. **Floor:** removed from the parking and move forms. The server still accepts it, so old data still shows.
2. **No-plate option:** removed from the app and the supervisor's forms. The server refuses `plate_kind=NONE` for new
   entries (`plate_required`). Old tickets keep their data.
3. **Zones:** `POST /api/venues/<id>/zones` (admin, audited; the code is unique per venue; Arabic and English
   labels). Settings lists each venue's zones with an Add form. Valets see the new zone at once.
4. **Car catalogue:**
   - **Data:** `VehicleMake` (English name, Arabic name where verified, search aliases) and `VehicleModel`, loaded by
     a data migration from `ops/data/vehicle_catalogue_2026_11.json`. Sources:
     - the MIT-licensed global-car-models list, cleaned;
     - ksa.yallamotor.com new-car pages for Chinese brands sold in Saudi Arabia, and for the Arabic make names.
   - **Read:** `GET /api/vehicles/catalogue`.
   - **Ticket:** `vehicle_make`, `vehicle_model` and `vehicle_colour` are stored. The description is composed by the
     server in the valet's language.
   - **Valet intake and correction:** require a make, either from the list or typed as "not in the list". A model is
     optional and must belong to the make. The colour comes from a fixed list.
   - **App:** a searchable combobox (Arabic and Latin search, keyboard, screen reader), the model filtered by make,
     and colour choices.
5. **Docs and checks:** ADR-0015; specs, walkthrough, tests and screenshots. Google Maps: tell the owner exactly which
   key and settings to provide.

## Ledger
Task 1-2: complete (aaca39b, tests: tests/app + outage API pass; tsc ok)
Task 3: complete (19b7f1e, tests: test_zones 8, schema, staging pass)
Task 3: Ruling: zones can be added, not removed or renamed — the user asked to increase them; hiding a zone added by mistake is offered as a follow-up — cost if wrong: a mistaken zone stays visible until that exists.
Task 4-5: complete (a56834b, backend 654, legacy 88)
