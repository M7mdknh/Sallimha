# ADR-0019: Places and projects (parent defaults, per-project changes)

- Status: accepted by the owner on 2026-12-11 ("yes, build it").
- The owner's words: "I like the idea of having a place so settings would be easy, but also I might assign different
  valets or add extra zone or remove some … like I am adding projects inside a place, something like a parent and
  sub-sections."
- Amends:
  - ADR-0013 (zones were add-only, per venue);
  - ADR-0015 (zones per venue);
  - docs/01 operating settings (until now one set for the whole organisation).
- Keeps ADR-0005 C1: key hooks belong to the place.

## Terms
- **Place** is the existing `Venue`.
- **Project** is the existing `Event` (an operation).

The data model keeps those names. The app shows **Place / مكان** and **Project / مشروع**.

## Decision
Settings resolve in three layers. For each value, the nearest one that is set wins:

**company settings (Settings page) ← place ← project**

| Setting | Company | Place | Project |
|---|---|---|---|
| Timings (offer window, warnings…) | ✓ | override per key | override per key |
| WhatsApp texts | ✓ | override per message | override per message |
| Pickup point (AR/EN) | — | ✓ (default) | override |
| Key board (hook count), time zone | — | ✓ only | — (C1: carryover between projects keeps working) |
| Zones | — | the place's zones | + extra zones for the project only; hide a place zone for the project |
| Team | — | — | ✓; a new project's team is copied from the last project at that place |
| Data retention | ✓ only | — | — |

Further rules:
- **Following the parent.** A project follows its place for every value it has not changed. Changing a place default
  therefore changes every project there that has not changed that value. Clearing a project's value ("reset") makes it
  follow the place again.
- **Zones are edited, never deleted.**
  - The code is fixed once created, because tickets refer to it.
  - The Arabic and English names can be renamed.
  - A zone can be turned off and on. Off means no new car is parked there; cars already parked there keep it.
  - Hiding a place zone in one project has the same effect as turning it off, for that project only.
  - A project's extra zone code may not repeat a place zone code at that place.
- **Who sees what.** Valets choose from the zones the project shows, and every server-side parking, move and outage
  entry is checked against the same list.
- **Permissions.** Places and projects are created and changed by admins only, within their own organisation. Every
  change is audited.
- **Places.** An admin can add places, each with its own key board. The key-board hook count can be raised, or
  lowered only while no unreleased key is on a hook above the new count.

## Consequences
- Issued offers keep their stored deadlines. New offers use the timings in force when they are made.
- Message texts are resolved when a message is rendered, using the ticket's project. Messages to staff use the
  company texts.
- Closed projects keep their records. Their settings are still shown as they now resolve: stored records such as
  deadlines and messages already sent are unaffected.
- Not done: copying a project's settings onto another project, and moving a project between places.

## Amendment: Operations by project, places with a location, clearer parent and child pages (2026-12-11)
- The owner's words:
  - "Operations page should be by project … for admin, but for the supervisor and valet it is only the ones we
    assigned him to";
  - "the place we add a place we have to give the location (matching the WhatsApp processes as well)";
  - "re-organise it to be clear and more usable to add the parent and child".
- Location choice: a map you tap, "A is good, start building".

**Operations**
- Operations always opens on one card per open project, with its live counts: parked, requests in progress and open
  incidents.
- Admins see every open project. Supervisors see the projects they are assigned to; this is the existing server
  scope, `events_for`. Valets keep working in the one project their shift is in.
- Each project is worked on its own page, with **All projects** to go back.
- The top navigation's Operations always leads to the list.

**Places**
- **Settings → Places and projects** is a list of places. Each place shows its open and total projects, and a warning
  when its location is missing.
- A place opens its own page, `/settings/places/<id>/<tab>`, with four tabs:
  - **Projects** (the default): its projects and **New project**;
  - **Details**: name, key hooks, pickup point, and the location on the map;
  - **Zones**;
  - **Defaults**: timings and messages.
- A project's settings show "All places › place › project".

**Adding a place**
- Adding a place takes two steps:
  1. The name and the **location**. The location is required: the API refuses a place without one.
  2. The key hooks and the pickup point.
- The location is picked on a map: Leaflet 1.9.4 with OpenStreetMap tiles, no key and no cost, attribution shown.
  There are four ways to set it:
  - tap the map;
  - paste a Google Maps link or "lat, lng";
  - press **My current location**;
  - press Search, which sends the text to OpenStreetMap's Nominatim, never as you type, per their usage policy.
- The location is the same field the parking map opens on. The separate "Venue map centre" section is removed.

**From WhatsApp**
- A booking turned into a new place takes the location the customer shared on WhatsApp.
- Without a shared location, the admin sets one on the map. The server refuses with `place_location_required`
  otherwise.

**Privacy and limits**
- Map tiles and searches go from the admin's browser to OpenStreetMap; no customer data is sent.
- Places that existed before this amendment keep working without a location, and show the warning until one is set.
