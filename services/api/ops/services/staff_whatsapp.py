"""WhatsApp for valets, as a notice only (ADR-0028): the work itself stays in the app (ADR-0011).

- When a customer's request joins the open list, every valet on shift in that project and not on a break gets a
  WhatsApp alert with an "Open the app" link. Taking the request is the same as before: from the app's list, by
  whoever is free; the alert assigns nobody.
- A valet is a customer only while no project they are assigned to is open: meanwhile their own messages to our
  WhatsApp get a short staff reply with the same link instead of the customer menu, and their number cannot be a
  customer's ticket number at their project."""

from django.conf import settings

from core.crypto import keyed_hash_candidates
from core.errors import DomainError
from messaging import outbox
from ops.models import Event, EventAssignment, Role, Shift, Staff

APP_LINK_UI = "open_app"


def app_url() -> str:
    return f"{settings.PUBLIC_APP_URL.rstrip('/')}/work"


def _valets_with_phone(e164: str):
    return Staff.objects.filter(phone_hash__in=keyed_hash_candidates(e164, "phone"), enabled=True, role=Role.VALET)


def on_duty_valet(e164: str | None) -> Staff | None:
    """The valet writing from this number while a project they are assigned to is open (not archived)."""
    if not e164:
        return None
    open_projects = EventAssignment.objects.filter(event__status=Event.Status.OPEN, event__archived_at__isnull=True)
    return _valets_with_phone(e164).filter(pk__in=open_projects.values("staff_id")).first()


def refuse_staff_number(event, e164: str) -> None:
    """A valet on this project's team cannot be its customer (`guest_is_staff`)."""
    if _valets_with_phone(e164).filter(assignments__event=event).exists():
        raise DomainError("guest_is_staff")


def alert_valets(req, now) -> int:
    """Queues the alert for a request that has just joined the open list. Call inside the request's transaction.
    Returns how many valets were alerted. Dropped at send time if the request was taken meanwhile. Nothing is queued
    until VALET_WHATSAPP_ALERTS is on (after the template's approval)."""
    if not settings.VALET_WHATSAPP_ALERTS:
        return 0
    ticket = req.ticket
    shifts = (Shift.objects.filter(event_id=req.event_id, ended_at__isnull=True, staff__role=Role.VALET,
                                   staff__enabled=True, availability=Shift.Availability.AVAILABLE,
                                   break_pending=False).select_related("staff"))
    count = 0
    for shift in shifts:
        row = outbox.enqueue(
            "valet.request_alert", staff=shift.staff, ticket=ticket, template="valet.request_alert",
            params={"ticket": f"#{ticket.display_number:03d}", "venue": ticket.event.venue.name,
                    "__ui": {"kind": "url", "url": app_url(), "cta_key": APP_LINK_UI}},
            dedupe_key=f"valet.request_alert:{req.id}:{shift.staff_id}", now=now)
        count += row is not None
    return count


def alert_park(ticket, now) -> int:
    """ADR-0031: a car the supervisor took in waits to be parked. Same audience and link as the request alert, its own
    switch (its templates are approved separately); dropped at send time once a valet took it or it left the list."""
    if not settings.VALET_PARK_ALERTS:
        return 0
    shifts = (Shift.objects.filter(event_id=ticket.event_id, ended_at__isnull=True, staff__role=Role.VALET,
                                   staff__enabled=True, availability=Shift.Availability.AVAILABLE,
                                   break_pending=False).select_related("staff"))
    count = 0
    for shift in shifts:
        row = outbox.enqueue(
            "valet.park_alert", staff=shift.staff, ticket=ticket, template="valet.park_alert",
            params={"ticket": f"#{ticket.display_number:03d}", "venue": ticket.event.venue.name,
                    "__ui": {"kind": "url", "url": app_url(), "cta_key": APP_LINK_UI}},
            dedupe_key=f"valet.park_alert:{ticket.id}:{shift.staff_id}", now=now)
        count += row is not None
    return count


def reply_on_duty(staff, inb) -> None:
    """The staff reply to a valet who writes while on a project: the app link, never the customer menu."""
    outbox.note_inbound(staff=staff, at=inb.timestamp)  # their message opens the window for this reply
    outbox.enqueue("valet.on_duty", staff=staff, template="valet.on_duty",
                   params={"__ui": {"kind": "url", "url": app_url(), "cta_key": APP_LINK_UI}},
                   dedupe_key=f"valet.on_duty:{inb.provider_message_id}")
