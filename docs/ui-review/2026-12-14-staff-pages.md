# Staff pages UI review — 14 December 2026

Branch `feature/ui-review`. This covers every page that a valet, supervisor or admin can reach in `apps/web`.
The review changed presentation, layout, copy and front-end usability only. Business behaviour, permissions, states,
API calls and the backend are unchanged.

## How it was reviewed

- **App under test.** A private copy of the app: API on 127.0.0.1:8200, Vite on 127.0.0.1:5280 and database
  `sallimha_ui`, filled by `seed_demo --reset --with-activity`. That data is synthetic: two parked cars, one
  waiting on the open list and one being brought back, plus a half-finished registration.
- **Screenshots.** A throwaway Playwright script, run in Chrome, signed in as admin, supervisor and the three demo
  valets. It captured each role's pages at 360, 390, 768 and 1280 px wide, in Arabic and in English, before and
  after the changes: 320 screenshots per set. For each page it also recorded:
  - horizontal overflow;
  - interactive targets smaller than 44 px;
  - form controls with no label;
  - the first 25 keyboard Tab stops, and whether each one shows a focus ring (Arabic, 390 and 1280 px).
- **Hidden states.** A second script opened what a page load does not show: a ticket's More actions, Deactivate,
  Close project, Apply deletion, the valet's Correct details and Start over, and the parking step. It never
  submitted a destructive step.
- **Impeccable.** Context was loaded with `impeccable context`, and the polish, audit, craft-floor and operate
  references were applied within DESIGN.md. The Operate mode and the surface brief for `App.tsx` were used. The
  detector (`impeccable detect`) ran on the source files only, in regex mode, so its rendered rules (contrast, tiny
  text and the other element rules) did not run. It found one issue, a `border-left` on the drawn Saudi plate
  (`styles.css` around line 490). That is a false positive: it is the plate's divider, not a card accent. The
  skill's interview step did not run because this review was done by a subagent with no way to ask questions; the
  direction comes from DESIGN.md, PRODUCT.md and the surface brief.
- **web-design-guidelines.** The Vercel Web Interface Guidelines (fetched fresh) were checked against the
  staff-app code with targeted greps for each rule, together with the rendered audit. It was not a line-by-line
  review of every file. The findings that applied are folded into the page sections below:
  - no `touch-action` or tap highlight on any control;
  - an icon-only button with no name on phones;
  - default browser link colours;
  - icons that do not match their action.

  The code already does well on:
  - icons are `aria-hidden` unless labelled;
  - no `transition: all`;
  - focus is visible on every Tab stop that was measured;
  - images have dimensions, apart from the thumbnails of photos taken in the app;
  - form controls have labels (the audit found no unlabeled control).
- **Contrast of the new colour pairs,** calculated from the token values (WCAG formula):

  | Pair | Contrast |
  |---|---|
  | danger `#B42332` on white | 6.51 : 1 |
  | danger on the danger tint (hover, open state) | 5.56 : 1 |
  | danger on paper | 5.93 : 1 |
  | purple `#62429B` on white | 7.58 : 1 |
  | purple on paper | 6.90 : 1 |
  | purple on the info tint | 6.59 : 1 |

  All pass AA for normal text.
- **Extra overflow pass.** Every page was also captured at 640 and 1024 px, in both languages, to mirror the
  widths in `layout.spec.ts` and `zoom.spec.ts`.
- **What did not run.**
  - The Playwright e2e suite, because it uses the other engineer's ports and database.
  - The first five commits (`a6fa340` to `084a8d1`) were typechecked and built together as a batch, not commit by
    commit; all of their CSS landed in `a6fa340`. Every later commit was built on its own. `tsc --noEmit` and
    `vite build` pass at HEAD.

### Evidence

Everything is under `/tmp/claude-1000/-home-muhammad-Sallimha/44702051-a32a-4359-bf3b-53d6572b93a0/scratchpad/ui-review/`:

| What | Folders |
|---|---|
| Page screenshots, before / after | `before/{ar,en}/`, `after/{ar,en}/` |
| Per-page audit (overflow, small targets, unlabeled controls, focus order) | `before/audit.json`, `after/audit.json` |
| Interaction states, before / after | `before-states/`, `after-states/` |

The file names give the width, the role and the page, for example `390-admin-team.png`.

Caveats on comparing the two sets:

- The "before" set was taken at about 02:40 and the "after" set on a freshly re-seeded database. Elapsed times
  and ordering differ.
- Both sets were taken in the same order: page screenshots first, then the state script. The state script moves
  valet Sara from the photos step to the parking step, so her register screen is the photos step in both page
  sets.
- The "before" capture of admin English at 768 and 1280 was retaken, because a CSS edit was briefly live during
  the first run.

### Measured before and after (all 320 page captures in each set)

| Check | Before | After |
|---|---|---|
| Pages with horizontal page overflow | 0 | 0 |
| Form controls with no label | 0 | 0 |
| Tab stops with an empty accessible name (the sign-out button on phones) | 34 | 0 |
| Targets under 44 px | 574 | 406 |
| Tab stops with no detectable focus ring | 12 | 10 |

What remains under 44 px:
- the brand logo link in the top bar (32 px tall);
- the inline "Place location", "All places" and breadcrumb links;
- the team-glance pills;
- the dashboard's "Show as a table" summary;
- the opening-check summary line;
- Leaflet's own map controls and attribution.

The 10 that remain are all dashboard chart points. The script reads `outline` and `box-shadow`, so it does not
see the chart points' own focus style (an SVG fill and stroke); those are false positives. The two date-time
fields (Project settings, Outages) were a real gap. They were fixed in `4fa8b7f`, and re-measured by keyboard
Tab at HEAD.

The changed pages were re-shot at HEAD:
- admin: Live, ticket, Project settings, Outages, place pages, Team, Key tags and Dashboard;
- supervisor: Live, ticket, Outages, Team and Operations.

That covers every width and both languages. The extra pass at 640 and 1024 px found no overflow on any page for
any role.

## Findings and changes, page by page

### Every staff page (shell and shared components)

**Top bar menu.**
- *Problem (admin, 360 and 390 px, Arabic and English).* The five sections scroll sideways with no cue. On
  Settings pages the highlighted Settings item was clipped off screen. English needed 434 px of the 360–390 px
  available.
- *Change.*
  - Tighter links at phone width. An admin's five sections now fit in Arabic at 390 px. A supervisor's three
    sections already fitted, and still fit at 320 px.
  - The current section always scrolls into view.
  - The menu fades at the start, the end or both, wherever sections are hidden past the edge.

**Sign out (supervisor and admin, below 600 px, both languages).**
- *Problem.* The button's text is hidden on phones, which left it with no accessible name. The audit showed an
  empty name in the Tab order.
- *Change.* It now has an `aria-label`.

**Destructive actions (all roles).**
- *Problem.* The triggers of destructive flows looked identical to harmless actions:
  - **Deactivate**, **Close project**, **Remove place/project**, **Delete project**: grey text;
  - **Apply deletion now**: an ordinary outlined button;
  - valet **Start over**: muted grey;
  - the ticket's **Withdraw request**, **Cancel** and **Safety hold**: the same outlined button as "Correct guest
    number".
- *Change.* There are two new variants:
  - `.btn-danger-quiet` for triggers;
  - `.btn-danger-outline` for a destructive choice among neutral ones.

  The ticket's destructive actions are listed last, after a rule. The confirm steps are unchanged: still
  `.btn-danger` behind a confirmation, with the same labels, so the e2e specs that click "تأكيد" still match.

**Icons.**
- *Problem.* Search used the key icon and Print used the paper-plane (send) icon.
- *Change.* Added `search` (magnifier) and `print` (printer) to the one icon set, with the same stroke and grid.

**Status tags (valet open list, Operations queue, all sizes).** At 14 px the late badge first wrapped to two
lines in the queue's wait column. That column is now 84 to 88 px, measured to keep "Very late" and "متأخر جدًا"
on one line at 360 px (`e8f7a2e`).

- *Problem.* "متأخر جدًا / Very late" and "أنت ركنتها / You parked it" were 12 px. DESIGN.md says operational copy
  is never below 14 px.
- *Change.* They are now 14 px and bold.

**Queue filter chips.**
- *Problem.* They were 40 px tall.
- *Change.* They are now 44 px.

**Links.**
- *Problem.* Place location, Open in Google Maps and Open in maps used the browser's default blue and visited
  purple.
- *Change.* They now use the brand purple. The rule is scoped to `.app` and `.valet-app` with zero specificity,
  so the customer page is untouched.

**Interaction feel.**
- *Change.*
  - `touch-action: manipulation` and no grey tap flash on staff controls;
  - a 1 px pressed state on buttons, turned off under reduced motion;
  - balanced heading wrap.

  All of these are scoped to the staff app, so the customer page keeps its own behaviour.

### Valet: My work (`/work`)

**Two equal next actions** (390 and 360 px, both languages, valet with a car waiting on the open list).
- *Problem.* Two full-weight purple buttons, "سأحضرها / I'll bring it" and "تسجيل سيارة / Register car", competed
  for the next action. ADR-0014 and the code comment say a waiting customer comes first.
- *Change.* When cars are waiting and the valet can take one, Register car becomes the outlined button.
  Otherwise it stays primary.

**Not changed.**
- The fixed bottom tab bar covers the last card in full-page screenshots only. On a real phone the page has
  112 px of bottom padding.
- In English, the event line ("Place location") wraps unevenly when the event name is in Arabic. This is minor
  and was left.

### Valet: Register car (`/register`)

**Photo counter (Arabic).**
- *Problem.* It read "1 / 0" because of right-to-left reordering.
- *Change.* It is laid out left to right and reads "0 / 1".

**Start over (both languages).**
- *Problem.* The trigger was muted grey. Inside the form, Close sat tight under the red confirm.
- *Change.* The trigger uses the danger colour, and Close has a gap above it.

**Parking step, Spot field (Arabic).**
- *Problem.* The placeholder "مثال: 12 أو B-07" was reordered to "B-07 مثال: 12 أو".
- *Change.* Unicode isolates now wrap the Latin examples.

**Not changed.**
- The stage strip, photo grid, plate preview and location picker were fine at 360 px. The audit found no
  overflow and no small targets on valet pages.

### Supervisor and admin: Operations list (`/operations`)

**Place location link.**
- *Problem.* The link touched the bottom edge of its project card.
- *Change.* The card and the link now have an 8 px gap.

### Operations → Cars (`/events/:id`) and the ticket panel (`/events/:id/tickets/:id`)

**Search button.** It now has the magnifier icon.

**Queue filters.** They are now 44 px tall.

**Phone, ticket open (390 and 360 px).**
- *Problem.* About 420 px of the event header (title, team glance, tabs) came before the ticket.
- *Change.* The team glance is hidden while a ticket is open on a phone. The title, freshness line and tabs stay.

**More actions.**
- *Problem.* Five identical outlined buttons, with Withdraw and Safety hold mixed between routine actions.
- *Change.* Destructive actions are outlined in red, placed last and separated by a rule. An open action's
  trigger now looks pressed.

**Not changed.**
- At 768 px the list and detail split leaves the side column mostly empty until a car is chosen. That is how it
  was designed (ADR-0011).
- "السجل (8)" (history) has no chevron, while More actions has one. Minor.

### Operations → Incidents (`/events/:id/incidents`)

**Empty state (both languages).**
- *Problem.* It said only "No incidents for this event", with no next step. It also used "event / المناسبة",
  while the rest of the console says "project / المشروع".
- *Change.* "No incidents in this project. To record one, open the car from Cars, then More actions → Open
  incident."

### Operations → Carryover, Outages

No layout defects found at any size.

**Note (not changed).** Date fields (`datetime-local`) show the browser's `mm/dd/yyyy` pattern in Arabic. That is
native browser UI and follows the browser's locale.

### Team (`/team`, supervisor and admin)

**Tonight's team rows.**
- *Problem.* Each row ran the person's status, job, "done" count and actions together in one wrap.
- *Change.*
  - The actions (Device not working, End shift) sit on their own line under a divider.
  - The current-job link ("استلام #001") was 23 px tall. It is now a 44 px purple link.

**People (admin).**
- *Problem.*
  - Change password, Take off team, the role select and Deactivate wrapped into an unlabelled jumble.
  - The role select had only a hidden label.
  - Deactivate looked harmless.
- *Change.*
  - The actions are on their own line.
  - The role select shows a visible "تغيير الدور / Change role" label.
  - Deactivate uses the danger colour.

**Add person.**
- *Problem.* The closed card left about 40 px of empty space under its summary.
- *Change.* Closed disclosure cards no longer reserve a gap.

### Dashboard (`/dashboard`, admin)

**Full report link (Arabic).**
- *Problem.* Its chevron was at the start of the row and did not point the reading way.
- *Change.* The chevron is at the end and mirrored in Arabic. The places list uses the same fix.

**Not changed.**
- The header's only button is the purple "Add staff". On an operations dashboard that is an odd primary action,
  but changing it would be a product decision, so it is reported, not changed.

### Report (`/events/:id/report`)

**Way back.**
- *Problem.* The page had no way back except the browser.
- *Change.* There is now a "← Back to the project's operations" link.

**Title.**
- *Problem.* "تقرير المناسبة / Event report".
- *Change.* "تقرير المشروع / Project report". `exceptions.spec.ts` is updated to match.

**Not changed.**
- The title does not name the project. That would need another data read, which is outside this review's scope.

### Settings tabs (`/settings`, `/settings/*`, admin)

**Advanced group (phone, both languages).**
- *Problem.* The "Advanced" group label was stranded in the middle of a wrapped row.
- *Change.* On screens narrower than 768 px the group starts its own line.

### Settings → Places and projects (`/settings/operation`, `/settings/places/:id/*`)

**Place page spacing (all sizes).**
- *Problem.* Its cards had no gap between them (Projects and New project were stacked edge to edge).
- *Change.* The place page is now a grid with the standard 16 px gap.

**Tabs.**
- *Problem.* The place's tabs (Projects, Place details, Parking zones, Defaults) used the same filled plum pills
  as the Settings tabs directly above them, so there were two identical tab rows.
- *Change.* They are now underlined second-level tabs with a gold active marker.

**Close project.**
- *Problem.* Grey text.
- *Change.* The danger colour.

**New project.**
- *Problem.* The submit button was outlined although it is the card's only action, and the start field was
  narrower than the name field.
- *Change.* The submit is the primary button, and the fields share the row width.

**Remove place / Remove project trigger.** Now uses the danger colour.

**Add zone.** The code field keeps its compact width.

### Project settings (`/events/:id/settings`, admin)

**Delete project.**
- *Problem.* Grey text.
- *Change.* The danger colour, through the shared removal card.

**Not changed.**
- The page is long on phones (about 4,400 px at 390 px) with no in-page navigation. That is a candidate for a
  future section index; it was not changed.

### Settings → Timings and wording (`/settings`)

**Apply deletion now.**
- *Problem.* It was an ordinary outlined button, although it permanently deletes data.
- *Change.* The trigger uses the danger colour. The confirm step is unchanged.

### Settings → Key tags (`/settings/cards`)

**Spacing (all sizes).**
- *Problem.* The intro text touched the tab divider; the controls had no spacing at all.
- *Change.* The controls are a grid with the standard gap. The From and To fields are at most 220 px wide, while
  the steps and the status line use the full width.

**Print button.**
- *Problem.* It used the paper-plane icon.
- *Change.* It uses a printer icon.

### Settings → Message delivery, WhatsApp status, WhatsApp simulator (development only)

No defects found. The simulator was captured but not reviewed in depth, because it is a development tool.

## Requests page — findings for the other engineer

`apps/web/src/pages/Requests.tsx` was not edited. The demo database has no conversations, car-help requests or
bookings, so every tab was **seen empty only**. The findings below come from the code and from the empty state.
None of them has been checked with real rows.

1. **Tabs do not hold their place.** The tabs are `<a href="#conversations">` links, but `onClick` prevents the
   default and the hash is never read. A reload or a shared link always lands on Customer service. Either read and
   write `location.hash`, or use buttons with `aria-pressed`.
2. **No count per tab.** The top-bar badge adds bookings, car-help and open conversations together, but no tab
   shows its own count. A supervisor cannot tell which tab holds the new item.
3. **Destructive actions look harmless.** These use `btn-quiet`, the same grey text as "Show number":
   - **Reject request** (car help, line ~228);
   - **Decline booking** (line ~355);
   - **Close conversation** (line ~129).

   Decline booking and Close conversation run in one tap, with no confirmation. They should use the new
   `.btn-danger-quiet` trigger (added in `styles.css` on this branch) plus a confirm, or at least the danger colour.
4. **Wrong icons.**
   - After "Show number", the call link uses the `send` (paper-plane) icon (line ~50).
   - `RatingPill` uses a `check` icon for every rating, including POOR (line ~73).
5. **The disabled Move ticket button gives no reason.** It stays disabled until there is a reason and the identity
   box is ticked, with no hint saying so. Add a short hint, or validate on submit as the rest of the console does.
6. **The tab name appears twice.** The `h1` is "الطلبات", the tab is "خدمة العملاء", and the card heading repeats
   "خدمة العملاء". The card `h2` can be visually hidden, as on Incidents.
7. **Empty states do not say what arrives.** "لا محادثات بعد." does not tell a new supervisor what lands here:
   customer WhatsApp messages to the front desk. The same applies to car help and bookings.
8. **Long last message.** `row-meta` has no clamp for `last_text`, so a long message makes the row very tall. The
   existing `.clamp` class would limit it to one line.
9. **Colours outside the brand tokens.**
   - `.thread li.from-team` uses `rgb(212 175 55 / 12%)`, which is not the brand gold `#C6A15B`.
   - `.thread .who` and `.request-facts dt` use `opacity: .75` instead of `var(--sl-muted)`.
10. **Phone layout.** At 360 and 390 px the three tabs wrap onto two rows (Bookings on its own row).
11. **Side effects of this branch.** Three shared changes reach Requests. They are improvements, but they should
    be checked once the page has real rows:
    - links in car-help rows and the map links now use the brand purple instead of the browser's blue;
    - `.btn` now has a pressed state;
    - an open `.btn-secondary[aria-expanded="true"]` is tinted.

## Note for the integrator: shared rules that are not scoped

Most of the new CSS is scoped to the staff app, but these rules are not. After the merge they can also reach the
other engineer's pages, including the booking form:

- the `.btn` transition and its `:active` pressed state;
- `.btn-secondary[aria-expanded="true"]`;
- `.inline-form > .field { flex: 1 1 220px }`;
- the `.field input[type="datetime-local"]:focus-within` ring;
- `.tag` and `.q-late` at 14 px;
- `.filter` at 44 px;
- `details.card:not([open]) { gap: 0 }`.

Today Landing and LandingBooking use none of these classes, but check again after the merge.

## Left undone, and why

- **Not rendered at all:**
  - Requests with data, and the incident detail view (the seed has no incidents);
  - the valet's offer, custody-acknowledgement, move and deliver steps;
  - the custody and hold rows in the ticket panel;
  - archived places and projects.

  The demo seed does not produce these states, and creating them needs actions this review avoided. The CSS they
  share was checked on the pages that do render.
- **The e2e suite was not run**, as instructed (other engineer's ports and database). One spec was edited:
  `exceptions.spec.ts`, the report heading. Specs that select on test ids, classes and labels were checked with
  grep: no label or test id they use was changed, apart from that heading.
- **Product decisions reported, not made:**
  - the Dashboard's primary "Add staff";
  - an in-page index for the long Project settings page;
  - showing the project name on the Report and Incidents titles, which needs an extra data read.
- **Native date fields.** `mm/dd/yyyy` in Arabic is browser UI.
- **200 % zoom and screen readers** were not re-tested; only visible focus and accessible names were checked.
- **The sign-in page** (`/login`) was not captured or reviewed: it comes before any role's pages.
