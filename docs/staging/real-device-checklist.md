# Real-device acceptance checklist (AT-72) — status: NOT RUN

Run this in the staging rehearsal (Gate 4) with the actual staff phones and tablets and the venue's Wi-Fi or mobile
data. Browser emulation has already been tested; this checklist covers only what emulation cannot show.

**Setup:**
- At least 2 valet phones (one iPhone and one Android if both are in use) and 1 supervisor tablet.
- 1 customer handset with real WhatsApp.
- Each valet signed in to the app, with screen auto-lock as decided in A5.

Write the device model, OS and browser version next to every line, and record each line as PASS, FAIL or BLOCKED.

## Camera capture
1. Register car → photos: **Take photo** opens the rear camera directly, on each phone model.
2. Take four photos in daylight and four at night or under car-park lighting. The count goes 1→4 and each upload
   finishes within 10 s on venue data. The supervisor sees the four photos on the ticket.
3. Deny camera permission once and note what the phone does instead (a file picker, or nothing). No photo is counted.
   After allowing the camera in the phone's settings, **Take photo** works.
4. Switch to another app mid-upload, then come back. The photo either finishes or shows as failed with a retry.
   It is never shown as saved when it wasn't.

## Locked screens, the open list and handed offers (ADR-0014)
5. Lock the screen of every valet phone, then have the customer request a car. Nothing is assigned. On unlock, each
   free valet's **Cars waiting** shows it, with the wait and, for the valet who parked it, **You parked
   it**. Note whether the optional sound plays with the screen locked, on each phone model.
6. Two valets tap **I'll bring it** on the same car at the same moment. Exactly one gets the car; the other sees
   "another valet has taken it" and the car leaves their list.
7. Leave a request untaken past the late limit. It shows *late* in words on the valets' phones and in Operations,
   and the supervisor gets the issue. The supervisor uses **Hand to a valet**. The chosen valet's phone shows the
   offer with a countdown, and accepting works. Repeat with that phone locked: the offer lapses at the hard limit
   and the car goes back on the list, with the customer's waiting time not reset.
8. Refresh, or open a second tab, during a handed offer. The countdown does not restart.
9. A valet in the middle of registering a car takes a car to bring back. Both cards show; they can finish both in
   either order. They cannot take a second car to bring back.

## Corrections and handover without a code (ADR-0014)
9a. During registration, before **Start parking**, correct the plate, then the customer's number. The customer's
    phone gets the new ticket; the old ticket's request button no longer works. **Start over** cancels the ticket
    (the customer gets the cancellation) and the car's details come back to the first stage.
9b. At handover, the customer shows the ticket on their WhatsApp. The valet compares the ticket number and plate on
    the card with it, then taps **Delivered**. Time how long the handover takes. A safety hold blocks **Delivered**.

## Connectivity loss and recovery
10. Turn on airplane mode on a valet phone that has an accepted task. The "connection lost" banner appears at once,
    the task stays as it was, and a tap on **Car ready** is not shown as done.
11. Turn airplane mode off. The banner clears by itself and the app resumes at the server's step. A tap made while
    offline is either applied once or clearly not applied, never twice.
12. Walk from Wi-Fi to mobile data, and through any dead spots, between the key board and the car park. Note where
    the connection drops and for how long.
13. Supervisor tablet offline for 1 minute. Operations shows that it is stale, and nothing can be submitted until
    the tablet reconnects.
14. A valet phone runs out of battery mid-task. The supervisor marks **Device not working**, records that valet's
    next action, then marks the device working again once it is back. The valet's app resumes at the server's step.

## Location, plate and map (ADR-0013)
15. Beside a parked car at ground level, basement and multi-storey: **Use my location** → note the reported accuracy
    and how long it takes. The pin is kept only at 150 m or better, and an old fix is refused.
16. Deny location permission on one phone. Parking still completes with zone, spot and description.
17. With the real Maps key (docs/staging/google-maps.md): open the map, tap and drag the pin, and check that the venue
    centre is labelled as not the car. **Open in Google Maps** opens the right spot on iPhone and Android.
18. Photograph three real Saudi plates. Enter each in Arabic and in Latin, and check that the preview matches the plate.
    Confirm with the owner how the letter positions of the two rows correspond before any cross-script display is
    added (it is used only as a search key today).

## Car list (ADR-0015)
18a. Register five real cars at the stand, picking make and model from the list. Note any make or model that was
     missing (typed instead), how long picking takes, and whether the list stays readable with the keyboard open.

## Sign-in on real devices
19. A new valet sets their password with a setup code on their own phone, then signs in with the mobile number typed
    the local way (05…).
20. An admin's sign-in goes through the controlled procedure (runbooks/admin-access.md): the second-factor link is
    scanned into an authenticator app on that admin's phone, and sign-in succeeds.

**Exit:** every line PASS, or a FAIL with an owner and a decision before go-live. Record the results in
docs/evidence/ with the date, the devices and the build.
