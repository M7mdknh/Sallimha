# Dead-letter replay

**Owner:** on-call technical — _to be named_; admin on duty.

## Signs
- Opening check counts messages needing attention.
- **Settings → Advanced → Message delivery** (admins) lists rows marked **Not delivered** (permanent failure) or **Delivery unknown** (the request
  reached the provider but the answer was lost).

## Steps (admin)
1. Open **Settings → Advanced → Message delivery**. Each row shows the message type, ticket, recipient ("guest")
   and the failure class.
2. **Not delivered:** fix the cause first (for example a template not approved, or a number that cannot
   receive WhatsApp). Only customers receive messages; staff work in the app. Then **Send again**. The same message row is re-queued once; a second replay does nothing.
3. **Delivery unknown:** ask the recipient whether it arrived. Only if it did not, choose **Send again**, then
   **Send again anyway**. This may duplicate a message, which is why the worker never does it automatically.
4. If the message is no longer relevant (the guest already left), leave it and note it in an incident.

## Evidence
Each replay is audited (`outbox.replay`, with the previous status). Replays only affect your organisation's
messages.

## Incoming customer messages that could not be processed (technical owner)
A customer's WhatsApp message (for example **Request my car**) is retried for about 13 minutes. If it still cannot be
processed, the row becomes dead and the event of every active ticket the sender holds gets a critical alert:
"A customer's message could not be processed". Meta does not send it again.

1. **Supervisor:** contact the customer and act for them (for example **Supervisor-assisted request** on the ticket).
2. **Technical owner, on the server:** find the cause in the worker log (`inbox item <id> failed`), fix it, then:
   ```
   manage.py inbox_dead                                     # id, kind, time, attempts, error; no numbers or text
   manage.py inbox_dead --replay <id> --operator "your name"
   ```
   The worker processes it on its next pass. If the supervisor already acted for the customer, replaying a request
   is answered with "already recorded"; it never creates a second request (one open request per ticket).
3. Each replay is audited (`inbox.replay`, with the operator's name). A dead row older than the guest-contact
   retention period has been redacted and cannot be replayed: act for the customer instead.
