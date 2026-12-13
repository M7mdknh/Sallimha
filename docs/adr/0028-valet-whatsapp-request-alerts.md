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
  - inside a valet's 24-hour window: Meta's interactive call-to-action URL message, `type: cta_url` with
    `display_text` and `url` ([Meta, Interactive CTA URL messages](https://developers.facebook.com/documentation/business-messaging/whatsapp/messages/interactive-cta-url-messages/),
    read 2026-12-13);
  - otherwise: the approved Utility template, `valet_request_alert` in English and `valet_request_alert_ar` in
    Arabic (Meta moved the first one's Arabic version to Marketing on 2026-12-13; a template's category cannot be
    changed afterwards, so Arabic has its own Utility template; `catalogue.TEMPLATE_NAMES`), whose "Visit website" button holds a static
    link. Nothing is sent for that button at send time. That a static URL button needs no send-time component is
    **unverified** in Meta's docs and must be confirmed on staging.
- **Off until approved:** nothing is queued until `VALET_WHATSAPP_ALERTS` is on. Like the booking Flow ID, the owner
  sets it after Meta approves the template, so that no alert fails before then.
- **Dropped at send time** once the request has left the open list, or the valet's shift has ended. A request put
  back on the list after an offer lapses is not announced again.

**A valet is a customer only while none of their projects is open**
- While a project they are assigned to is open, a message from their number gets a short staff reply with the same
  link. They don't get the customer front desk, a ticket, or a car request.
- **Exception:** a valet whose own car we hold (registered at a project they don't work on) keeps that ticket
  working, Request my car included. A sender with an active ticket always reaches the customer flow.
- Their number cannot be a customer's ticket number at their own project (`guest_is_staff`). It is checked where
  every customer number is bound to a ticket, so registration, number correction (car help's move to a new number
  included) and the supervisor's outage recording all refuse it. The app shows it at the customer-number field.
- Once their projects are closed, they are customers like anyone else.

**Settings:**
- `PUBLIC_APP_URL` (default `https://www.sallimhom.app`). It must match the URL in the approved template.
- `VALET_WHATSAPP_ALERTS` (off by default).

## Consequences
- **Cost:** Meta charges each `valet_request_alert` sent as a template (outside the window): one per valet on shift
  per request. For example, 80 requests at the end of an event with 8 valets on shift is up to 640 paid messages,
  and 80 alerts on each valet's phone. Messages inside a valet's 24-hour window are free.
- **Owner action:**
  1. Create the templates (`valet_request_alert` in English, `valet_request_alert_ar` in Arabic), Utility, exactly as in the onboarding
     guide's template table.
  2. After approval, set `VALET_WHATSAPP_ALERTS=true` in Vercel and redeploy.

  The app works the same without the alerts.
- **BLOCKED until observed on real phones:**
  - the alert in both forms;
  - the link opening the valet app;
  - the staff reply.
