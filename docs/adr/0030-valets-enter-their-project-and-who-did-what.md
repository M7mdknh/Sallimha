# ADR-0030: Valets enter their project; the project shows who did what

- Status: accepted by the owner on 2026-12-16.
- The owner's words: "let the valet enters the project first (separate the work per project and make tracing more
  reasonable), as the current approach doesn't show which project they are working in"; "make sure the dashboard of
  the supervisor and admin is reflecting the work in sync also to see who delivers what".
- The owner's choices (2026-12-16): "Valet checks in"; "On the live project page".
- Amends the roles table (docs/02): a valet may start and end **their own** shift. Shifts stayed supervisor-only until
  now (ADR-0003 #2's one open shift per person is unchanged).

## Decision

**A valet enters a project first**
- **No shift:** the app opens on «اختر مشروعك»: the open, not archived projects whose team the valet is on, each with
  its place, start time and map link, and «دخول المشروع». Tapping it starts the valet's own shift there.
  - The service is `shifts.check_in`, separate from the supervisor's `start_shift`.
  - Valets only, enabled, on the project's team, project open.
  - One open shift per person: the database constraint decides between two taps. Entering the project they are
    already in returns that shift.
  - The audit entry is `shift.check_in`.
- **Not on any open project's team:** they are told to ask the supervisor. The team is still set by admins and the
  project's supervisors (ADR-0025).
- **In a project:** a plum bar at the top of My work, «تعمل الآن في» + project + place, with «مغادرة المشروع».
  - Leaving asks once, and is refused while the valet holds a car (`custody_open`, the same rule as a supervisor
    ending the shift).
  - The service is `shifts.check_out`; the audit entry is `shift.check_out`.
- **Scope** comes from the open shift on the server, as before: the open list, registrations and recent work are that
  project's. Nothing in the app chooses a project on its own.
- **Supervisors** can still start and end shifts from the project page.

**Who did what, in step with the work**
- `GET /api/events/{id}/team-work` (supervisors of the project, admins) and the admin dashboard read the same rows
  (`reports.team_work`).
- **Team:** everyone who worked a shift in the project, those who already left included («غادر المشروع» and when).
  For each: what they are handling now, and the cars they registered, parked and handed over.
  - Before this, the dashboard listed open shifts only, so a valet's counts disappeared when their shift ended and
    never added up to the totals.
- **Car log:** each car, latest activity first (up to 100): who registered it and when, who parked it and when, who
  is bringing it now, who handed it over and when.
- **Where it shows:**
  - the supervisor's live project page, «من أنجز ماذا», refreshed every 5 s;
  - the admin dashboard, whose refresh went from 10 s to 5 s.

## Verification
- `tests/ops/test_valet_projects.py`:
  - the picker lists only open projects of the team;
  - entering; a repeat tap; a second project refused;
  - off-team, another organisation, closed project, supervisor: all refused;
  - leaving refused while holding a car, then done and audited;
  - a valet who left keeps their counts; the car log names; dashboard and supervisor read the same rows;
  - scope by project.
- e2e:
  - `roles.spec.ts`: a new valet enters the project, sees the project bar and the open list, leaves, and the picker
    is back;
  - `valet-app.spec.ts`: after a real registration, parking and handover, the supervisor's «من أنجز ماذا» names
    the valet as parker and handover.
