# 07 — Decisions, assumptions and sources

## Approved business direction
Paperless WhatsApp guest ticket; phone captured during registration; no required guest QR/app; location and parking-valet tracking; original valet priority only when available; automatic alternative assignment; supervisor monitoring/exception role; immediate ticket; receipt check; automatic availability; acceptance timeout; queue; collection verification; preserved photos/audit; one request/assignee at a time.

### Approved 15 Nov 2026 (after initial review)
Brand identity approved as supplied (font-inheritance fix only); venue-owned key hooks whose occupancy survives event closure; request withdrawal semantics; cancellation only before parking starts with guest-has-vehicle-and-keys confirmation; explicit staff receipt confirmation; ADR-0006 valet WhatsApp contract; supervisor console = monitoring, shift operations and exceptions without manual routine dispatch; Django 6.1 (latest patch) with 6.2 LTS upgrade plan; AT-35–AT-60. Recorded in ADR-0001 and ADR-0005/0006.

### Approved 17 Nov 2026 — staff app pilot ([ADR-0011](adr/0011-staff-app-and-three-roles.md))
User mandate "focused redesign for a small-team pilot", superseding the requirement that valets use WhatsApp exclusively: customers use WhatsApp only (ticket, request, status, code, feedback, help); valets and supervisors use a phone/tablet web app; three roles VALET, SUPERVISOR, ADMIN with an explicit, audited data migration of manager/admin/super admin to ADMIN; existing backend services and every invariant reused; Contact customer with scoped, audited phone access; staff device not working separate from a customer WhatsApp outage and from a whole-system outage; onboarding with one-time setup codes; no offline-sync platform; simulator development-only.

### Approved 17 Nov 2026 — before staging ([ADR-0012](adr/0012-admin-access-and-offer-acknowledgement.md))
User review of the ADR-0011 build: no admin-to-admin credential reset in normal staff management (valets and supervisors keep routine onboarding and reset); a controlled admin recovery procedure that names two people and cannot silently defeat two-person verification; My work reads without side effects and an authenticated, CSRF-protected, idempotent acknowledgement when the app displays an offer, which never restarts or extends its deadline, with the hard reservation expiry preserved. Also: "Do not assume that every former manager should retain full admin access in the pilot" (decision A1).

### Approved 18 Nov 2026 — valets choose their work ([ADR-0014](adr/0014-valet-choice-corrections-handover.md))
- **Background:** the user's report after testing the demo. A registration could not be fixed or abandoned, and the
  seeded ticket #003 was the cause.
- **Valet corrections:** the registering valet corrects the car's details until parking is recorded, and the number
  or message language, or starts over, until Start parking.
- **Two jobs:** a valet may hold one car to bring back or move plus one registration.
- **Choosing work (user's answer: "open list, everyone at once"):** valets choose from one open list; the first tap
  wins; the parker's car is marked, not prioritised.
- **Untaken requests:** the supervisor is alerted and may hand the request to a named valet.
- **Handover:** no collection code in the staff app. The user chose this after the trade-off was stated: the code
  guarded against a stranger claiming a car with another person's ticket.
- **CLAUDE.md:** the user approved updating its three affected rules.
- **This replaces:**
  - original-valet priority and automatic alternative assignment (in the app);
  - one live task per valet;
  - the code at handover (in the app).
- **The retired valet WhatsApp flow** keeps the previous behaviour.

### Approved 19 Nov 2026 — intake fields, zones and the car list ([ADR-0015](adr/0015-intake-fields-zones-car-catalogue.md))
- **Removed:** the floor field at parking, and the "no plate / unreadable" option.
- **Zones:** admins add parking zones.
- **Car list:** the make and model are picked from searchable lists rather than typed. The user asked for an API.
  - The free APIs do not cover the Saudi market, so a local catalogue was built from a MIT-licensed list plus Saudi
    model pages.
  - A paid GCC Arabic/English catalogue (AlgoDriven, Database Atlas) is the recommended upgrade and needs approval.
- **Google Maps:** the owner will provide the browser key.

## Preserved from original operating documentation
Events and separate shift activation; one active shift/person; ~~WhatsApp valet channel~~; ~~role hierarchy~~; ~~manager~~ incident closure; admin-only guest-phone export; ~~super-admin~~ WhatsApp connection; stage timing; server-held photos; ratings; filtered reports; configurable messages; retention zero means never delete; honest cancellation and unclaimed outcomes.

**Superseded 17 Nov 2026 (ADR-0011):** the WhatsApp valet channel became the staff web app (the retired flow stays in the code behind `STAFF_CHANNEL=whatsapp` until the pilot confirms it can be deleted); the five-role hierarchy became VALET / SUPERVISOR / ADMIN; manager incident closure, carryover approval and outage declaration are ADMIN; the super-admin WhatsApp connection view is ADMIN (credentials stay in the hosting secret store).

## Proposed defaults requiring review, not misrepresented as prior approval
| Choice | Recommendation / reason |
|---|---|
| Brand | Refined plum/gold Sallimha identity in DESIGN.md; visual proposal for review |
| Stack | React/TypeScript + Django/DRF + PostgreSQL + worker + private object storage |
| Scope | One organization, multiple venues/events; no public SaaS billing/onboarding |
| Staff surface | ~~Preserve WhatsApp; web registration app is not a V1 prerequisite~~ — superseded: staff web app approved 17 Nov 2026 (ADR-0011) |
| Offer timeout | 30 s instead of old guide's 90 s; pilot-configurable |
| Dispatch | Staff app: open list, oldest first, first take wins; a supervisor hands over requests nobody took (ADR-0014). Retired flow: affinity then longest-idle |
| Phone correction | Registering valet before Start parking; supervisor after (ADR-0014) |
| Vehicle identity | Plate always entered; make and model from the catalogue or typed (ADR-0015) |
| Unclaimed | Admin (formerly manager) approves custody before close; stronger than original supervisor guide |
| Handover code | Retired flow only; the staff app compares ticket number and plate with the customer's WhatsApp ticket (ADR-0014) |
| Busy definition | Per valet one car to bring back or move plus one registration; offers count (ADR-0014) |
| Audit | Application-append-only with operational controls; no absolute immutability claim |
| Recovery/load goals | Pilot targets in architecture document, not demonstrated SLAs |
| Offer window in the app | 30 s from the app's explicit acknowledgement, capped by the 60 s hard limit from reservation (ADR-0012) |
| Valet password | 8 characters minimum for valets, 12 for supervisors and admins (decision A2) |
| Admin access | Controlled server procedure with a requesting admin and a different approver; who may approve and who holds server access are owner decisions (A7, A8) |

## Original inconsistencies resolved
- Journey deck placed guest linking after intake in its overview; valet guide issued QR immediately. Final user instruction replaces mandatory scan with phone capture and immediate ticket.
- Opening a ticket was described as “any number” in one guide and “any message” in another. New structured interaction uses an explicit new-vehicle action and field context.
- Valet guide broadly said non-excellent ratings go to supervisors; journey deck explicitly recorded neutral silently. This pack uses neutral silent, poor immediate alert.
- A summary line implied parking before photos, while detailed instructions required photos before movement. This pack consistently requires photos first.
- Original immutable-record wording is treated as a product control objective, not proof that a database administrator cannot alter storage.

## Inputs still needed before production
Repository/source availability; hosting accounts/budget and approved region; WhatsApp Business sender/provider, template approvals (customer templates only) and credentials; staff phones/tablets for the real-device rehearsal; the staff-app pilot decisions A1–A8 (docs/decisions-needed.md); actual venue parking/key layout; forecast peak traffic; retention/legal policy owner; operational support contacts; domain; backup/monitoring ownership. These are deployment inputs, not reasons to ask for old PDFs again.

## Source provenance
User-provided operational guides were read in full: `رحلة-المركبة.pdf` (14 pages), `١-الفاليت.pdf` (19), `٢-المشرف.pdf` (11), `٣-المدير.pdf` (14), `٤-الأدمن_.pdf` (8). User sketch `Notes_261115_042845.pdf` has one substantive diagram and a blank second page. This handoff consolidates their content; they are not dependencies and are not bundled.

The 42-tool guide was used only for tool selection. Its install/pricing claims are not product requirements. The user pasted a readiness report; it is not an independent audit performed by this pack's author.

## External implementation references
Checked 15 November 2026. Reverify time-sensitive provider behavior at implementation.
- WhatsApp Business Messaging Policy: https://business.whatsapp.com/policy
- WhatsApp incoming messages and outgoing status webhook reference: https://developers.facebook.com/documentation/business-messaging/whatsapp/webhooks/reference/messages
- PostgreSQL locking: https://www.postgresql.org/docs/current/explicit-locking.html
- Django transactions: https://docs.djangoproject.com/en/stable/topics/db/transactions/
- W3C text contrast: https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
- Noto Arabic font project/license: https://github.com/notofonts/arabic
- Superpowers: https://github.com/obra/superpowers
- Impeccable: https://github.com/pbakaus/impeccable
- Playwright MCP: https://github.com/microsoft/playwright-mcp
- Context7: https://github.com/upstash/context7
- Security Guidance: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/security-guidance

These links support platform facts and tooling. Dispatch policy, brand identity, data design and deployment targets are this pack's design proposals implementing the agreed business intent. No trademark clearance, compliance certification or production performance certification has been performed.

