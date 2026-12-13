# ADR-0028: WhatsApp alerts to valets for new requests; a valet is a customer only off-project

- Status: accepted by the owner on 2026-12-13.
- The owner's words: "I want all valets (who are active and assigned to a project) to receive notification through
  WhatsApp when a driver calls for his car (of course they should have a button to direct them to the website the
  process is the same, WhatsApp is to notify). Valets can be customers only when they are not in the duration of a
  project they assign to."
- The owner's choices (2026-12-13):
  - "Valets on shift there";
  - "Staff reply + no own ticket";
  - "While the project is open".
- Amends ADR-0011 ("no staff WhatsApp"): WhatsApp now carries notices to staff. The work stays in the app.

## Decision

**The alert**
- **When:** a customer's request joins the open list, either requested while the car is parked or when parking
  ends after an early request. One WhatsApp message goes to every valet with an open shift in that project who is
  available and not waiting for a break.
- **Content:** "New car request: ticket #… at <place>", with an **Open the app** link to `<PUBLIC_APP_URL>/work`.
- **The process is unchanged (ADR-0014).** Valets take the request from the app's open list. The alert assigns
  nobody, and nothing is done on WhatsApp.
- **Message type:**
  - inside a valet's 24-hour window: Meta's interactive call-to-action URL message;
  - otherwise: the approved Utility template `valet_request_alert`, whose button holds a static link.
- **Dropped at send time** once the request has left the open list, or the valet's shift has ended. A request put
  back on the list after an offer lapses is not announced again.

**A valet is a customer only while none of their projects is open**
- While a project they are assigned to is open, a message from their number gets a short staff reply with the same
  link. They don't get the customer front desk, a ticket, or a car request.
- Their number cannot be a customer's ticket number at their own project (`guest_is_staff`). This applies to
  registration, number correction and the supervisor's outage recording.
- Once their projects are closed, they are customers like anyone else.

**Setting:** `PUBLIC_APP_URL` (default `https://www.sallimhom.app`). It must match the URL in the approved template.

## Consequences
- **Cost:** Meta charges each `valet_request_alert` sent as a template (outside the window): one per valet on shift
  per request. Replies inside a window are free.
- **Owner action:** create the `valet_request_alert` template, Utility category, in Arabic and English, exactly as
  in the onboarding guide's template table, and wait for approval. Until then, alerts outside the window fail at
  Meta and are reported like any failed message. The app still works without them.
- **BLOCKED until observed on real phones:**
  - the alert in both forms;
  - the link opening the valet app;
  - the staff reply.
