# Security Guidance findings on the ADR-0014 commits: resolution (19 Nov 2026)

The Security Guidance plugin's commit review raised two findings on 18 Nov 2026. Neither is a false positive. One was
fixed in code. The other is a risk the owner accepted, recorded in ADR-0014 and `docs/decisions-needed.md` V2.

## 1. MEDIUM: authorization regression in `services/api/ops/services/retrieval.py` (phone correction)
- **Finding:** commit `0960e29` folded a valet path into `correct_guest_phone`.
  - It no longer started with `require(actor, SUPERVISOR, event)`.
  - Anyone who was not a supervisor of the event was treated as "the valet" and stopped only later, by the
    intake-owner check under the lock.
  - Advice: keep the supervisor check as the default and make the valet path a separate, explicit function.
- **Exploitable at the time?** No. The later owner check refused every caller but the valet who owns the live
  registration, and the endpoint looked the ticket up through that valet's own live intake (404 otherwise). The
  structure was fragile, though: one removed line would have opened the reissue to any signed-in staff member.
- **Resolution (code):** commit `3d97a9b`.
  - `correct_guest_phone` starts with `require(actor, Role.SUPERVISOR, ticket.event)` again.
  - The valet path is `correct_phone_while_registering`, an explicit function. It is used only by
    `POST /api/valet/tickets/<id>/phone`, and it requires the live intake owner and no Start parking.
  - Both share `_reissue`, so the old ticket link is always revoked.
- **Evidence:** `tests/app/test_corrections.py::test_the_supervisor_correction_refuses_a_valet_and_the_valet_correction_refuses_anyone_else`.
  - It covers: a valet calling the supervisor function (`forbidden`); another valet or a supervisor calling the valet
    function (`not_intake_owner`); nothing changed.
  - It was checked by mutation. Removing the `require` line makes the test fail; restoring it makes it pass.
  - Existing tests also cover the endpoint for another valet (404) and the refusal after Start parking.
- **Residual risk (owner's choice, decision V3):** the registering valet may redirect the ticket before Start parking
  without a supervisor prompt. This is audited as `guest.phone_corrected` with `by_valet: true`.

## 2. HIGH: handover without proof in `services/api/ops/services/handover.py`
- **Finding:** commit `3d97a9b` lets the staff app close a handover with one tap and no server-verified code.
  Advice: keep a code or token, or route to the supervisor's assisted handover.
- **Status:** a real reduction in assurance. Not a false positive and not a defect: it implements the owner's
  explicit decision of 18 Nov 2026 ("remove it").
  - Before the owner chose, they were told the code guarded against a stranger claiming a car with another person's
    ticket.
- **What remains in place:**
  - The valet compares the ticket number and plate shown large on the card with the customer's WhatsApp ticket.
  - A safety hold still blocks handover (`deliver` returns `blocked`; tested).
  - Each delivery is audited with `verification: ticket_shown`.
  - The supervisor's assisted handover remains for disputes.
- **Recorded in:** ADR-0014 "Security trade-offs", decision V2 (with a lighter option: the last four digits of the
  customer's number, checked by the server), and CLAUDE.md as updated with the owner's approval.
- **Not changed** without a new decision from the owner.
