# ADR-0024: Changing and removing places and projects; the place's location for staff

- Status: accepted by the owner on 2026-12-12.
- The owner's words:
  - "for the admin, give a choice to modify any place or project even may delete them";
  - "valets and advisors should have the location of the place when they assign (even if the customer did not
    provide a location, the link must be exist in a place)".
- The owner's choices (2026-12-12):
  - "Delete if empty, else archive";
  - "Required to open a project".
- Amends ADR-0019 (places and projects, and its location amendment).

## Decision

**Changing**
- Places were already editable on their Details tab (name, key hooks, pickup point, location).
- A project's **name and start time** can now be changed on its settings page. The start is in the place's
  wall-clock time.
- Moving a project to another place stays out of scope (ADR-0019).

**Delete**
- Admins only, within their own organisation. Every action is audited, and the audit row keeps the name.
- The server says beforehand what Delete will do, and the confirm button says the same:
  - **Deleted for good** when nothing was ever recorded.
    - A project is empty when it has no tickets, shifts, tasks, retrieval requests, incidents, safety holds or alerts.
      Its team, its own extra zones and its hidden-zone choices are deleted with it. A booking converted into it is
      unlinked and returns to "contacted", so it can be converted again.
    - A place is empty when it has no projects, no car-help request naming it and no key ever hung on its board. Its
      zones and key board are deleted with it.
  - **Archived** when it has history: hidden from lists and pickers and read-only, with every record, report and
    audit entry kept. It can be restored; a project in an archived place is restored after its place.
  - **Refused** while a project with history is open, or a place has an open project: close it first.
- If any other record still points at it, the delete is undone and the place or project is archived instead. It is
  never half-deleted.
- **Archived projects and places:**
  - are left out of the Operations and Places lists;
  - are never visible to supervisors or valets;
  - can't have a project opened in them, for an archived place.
- Admins still reach an archived project's settings and report:
  - places: Settings → Places and projects → **Show archived**;
  - projects: a place's **Archived projects** list.
- Retention keeps processing archived projects: they are not filtered out there.

**Location**
- A project opens only in a place with a location (`place_location_required`), from the console and from a
  converted booking alike. Saving a place never clears its location.
- Places created before locations were required keep their open projects running. The admin sees the "location not
  set" warning until one is set.
- Valets see **Place location** (a Google Maps link to the place's pin) on My work, both before their shift and
  during it. Supervisors and admins see it on each Operations project card and on the live project page.
- The link is always the **place's** location, never a customer's booking pin. A legacy place with no location
  shows "location not set".

## Consequences
- New fields: `archived_at` and `archived_by` on places and projects. Migration 0019 is additive.
- New endpoints:
  - `GET`/`POST /api/venues/<id>/removal` and `/api/events/<id>/removal`: the check, and delete or archive;
  - `POST /api/venues/<id>/restore` and `/api/events/<id>/restore`;
  - `POST /api/events/<id>/details`.
- `?archived=1` on the places and projects lists includes archived rows.
- BLOCKED until observed on a real phone: the map link opening Google Maps from the valet app on iPhone and Android.
