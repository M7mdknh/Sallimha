"""Retention (docs/05): 0 means never delete. Separate periods for guest contact, intake photos and resolved
incident evidence. Open disputes, active holds and unclaimed custody protect evidence. Deletion is previewed,
authorized (admin+) and audited with counts only — never personal data."""

from datetime import timedelta

from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from core.audit import audit
from core.crypto import encrypt_text
from core.errors import DomainError
from ops.models import CarryoverCase, GuestBinding, GuestMessage, Incident, Media, Role, SafetyHold, Ticket
from ops.permissions import actor_label, require
from ops.services.config import retention_days
from ops.services.media import delete_private

CLOSED = [Ticket.State.DELIVERED, Ticket.State.CANCELLED]
# Personal fields of a stored webhook item: the customer's number (as sender, or as the recipient of a status), their
# WhatsApp user id and what they wrote. The rest (ids, kind, times) stays for the delivery record.
INBOX_PERSONAL = ("from_phone", "from_user_id", "text", "recipient_phone")


def _redact_contact_traces(cutoff) -> tuple[int, int]:
    """Guest-contact retention beyond bindings (B05-07, B02-02): webhook items handled before the cutoff, and
    finished replies to senders with no ticket. One installation serves one organisation (bootstrap_site), so these
    unscoped tables follow its period. A redacted inbox row can no longer be replayed."""
    from messaging.models import MessageOutbox, WebhookInbox

    inbox = 0
    rows = (WebhookInbox.objects.filter(status__in=[WebhookInbox.Status.PROCESSED, WebhookInbox.Status.DEAD],
                                        received_at__lt=cutoff).exclude(payload__has_key="redacted"))
    for row in rows.iterator():
        payload = {**row.payload, **{key: None for key in INBOX_PERSONAL if key in row.payload}, "redacted": True}
        WebhookInbox.objects.filter(pk=row.pk).update(payload=payload)
        inbox += 1
    # The outbox requires a recipient (staff, binding or a number), so the number becomes an encrypted empty value.
    replies = (MessageOutbox.objects.filter(binding__isnull=True, staff__isnull=True, created_at__lt=cutoff)
               .exclude(status__in=[MessageOutbox.Status.PENDING, MessageOutbox.Status.SENDING])
               .exclude(to_phone_hash="").update(to_phone_enc=encrypt_text(""), to_phone_hash="", params={}))
    return inbox, replies


def _redact_front_desk(cutoff) -> int:
    """Front desk records (ADR-0020) count as guest contact: finished bookings, resolved car-help requests and closed
    conversations lose their numbers, names and texts after the period, and any location the customer shared (a
    booking's pin can be a home); open ones are kept whatever their age. The bot's per-number state is deleted. Counts
    only are audited."""
    from messaging.models import Conversation
    from ops.models import BookingRequest, CarHelpRequest, SupportMessage, SupportThread

    empty = encrypt_text("")
    bookings = (BookingRequest.objects.filter(status__in=["CONVERTED", "DECLINED", "CONTACTED"], updated_at__lt=cutoff)
                .exclude(phone_hash="").update(phone_enc=empty, phone_hash="", contact_name="redacted", notes="",
                                               latitude=None, longitude=None, location_name="", location_address=""))
    helps = (CarHelpRequest.objects.filter(status__in=["MOVED", "REJECTED"], resolved_at__lt=cutoff)
             .exclude(phone_hash="").update(phone_enc=empty, phone_hash="", original_phone_enc=empty,
                                            original_phone_hash="", latitude=None, longitude=None,
                                            location_name="", location_address=""))
    closed = SupportThread.objects.filter(status="CLOSED", closed_at__lt=cutoff).exclude(phone_hash="")
    SupportMessage.objects.filter(thread__in=closed).delete()
    threads = closed.update(phone_enc=empty, phone_hash="")
    Conversation.objects.filter(party_key__startswith="guest:", updated_at__lt=cutoff).delete()
    return bookings + helps + threads


def _protected_tickets():
    """Tickets whose evidence must survive: open incidents, active holds, unclaimed custody not released.
    Existence subqueries — a join-based isnull test would treat tickets without holds as protected."""
    ticket = OuterRef("pk")
    return (Exists(Incident.objects.filter(ticket=ticket, status__in=["OPEN", "IN_REVIEW"]))
            | Exists(SafetyHold.objects.filter(ticket=ticket, cleared_at__isnull=True))
            | Exists(CarryoverCase.objects.filter(ticket=ticket, status__in=["PROPOSED", "APPROVED"])))


def _closed_before(org, cutoff):
    return (Ticket.objects.filter(event__org=org, state__in=CLOSED)
            .filter(Q(delivered_at__lt=cutoff) | Q(cancelled_at__lt=cutoff))
            .exclude(_protected_tickets()).values("id"))


def _querysets(org, now):
    days = retention_days(org)
    qs = {}
    if days["guest_contact"]:
        qs["guest_contact"] = GuestBinding.objects.filter(
            ticket_id__in=_closed_before(org, now - timedelta(days=days["guest_contact"]))).exclude(
            phone_masked="redacted")
    if days["intake_photos"]:
        qs["intake_photos"] = Media.objects.filter(
            kind=Media.Kind.INTAKE, deleted_at__isnull=True,
            ticket_id__in=_closed_before(org, now - timedelta(days=days["intake_photos"])))
    if days["incident_evidence"]:
        resolved = Incident.objects.filter(event__org=org, status="RESOLVED",
                                           resolved_at__lt=now - timedelta(days=days["incident_evidence"]))
        qs["incident_evidence"] = Media.objects.filter(kind=Media.Kind.INCIDENT, deleted_at__isnull=True,
                                                       incident_id__in=resolved.values("id")).exclude(
            ticket__in=Ticket.objects.filter(_protected_tickets()))
    return days, qs


def preview(org, now=None) -> dict:
    days, qs = _querysets(org, now or timezone.now())
    return {key: {"days": days[key], "eligible": qs[key].count() if key in qs else 0} for key in days}


def apply(actor, org, now=None) -> dict:
    now = now or timezone.now()
    require(actor, Role.ADMIN)
    if actor.org_id != org.id:
        raise DomainError("forbidden")
    with transaction.atomic():
        days, qs = _querysets(org, now)
        result = {"guest_contact": 0, "intake_photos": 0, "incident_evidence": 0, "guest_inbox": 0,
                  "guest_replies": 0, "front_desk": 0}
        if days["guest_contact"]:
            result["guest_inbox"], result["guest_replies"] = _redact_contact_traces(
                now - timedelta(days=days["guest_contact"]))
            result["front_desk"] = _redact_front_desk(now - timedelta(days=days["guest_contact"]))
        if "guest_contact" in qs:
            GuestMessage.objects.filter(binding_id__in=list(qs["guest_contact"].values_list("id", flat=True))).delete()
            result["guest_contact"] = qs["guest_contact"].update(
                phone_enc="", phone_hash="", phone_masked="redacted", wa_user_id="")
        for key in ("intake_photos", "incident_evidence"):
            if key in qs:
                rows = list(qs[key])
                for media in rows:
                    delete_private(media.storage_key)
                result[key] = Media.objects.filter(pk__in=[m.pk for m in rows]).update(deleted_at=now)
        audit("retention.apply", actor_id=actor.id, actor_label=actor_label(actor), channel="console",
              entity_type="org", entity_id=org.id, summary=result)
    return result
