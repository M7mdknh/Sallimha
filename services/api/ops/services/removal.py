"""Changing and removing places and projects (ADR-0024). Admins only, within their own organisation, audited.

Delete removes a place or project for good only when nothing was ever recorded in it. Otherwise it is archived:
hidden from lists and pickers and read-only, with every record, report and audit entry kept. An open project, or a
place with one, must be closed first. `removal_check` says beforehand which of the three will happen, so the confirm
dialog is truthful; `remove` re-checks under a lock and returns what actually happened."""

from django.db import transaction
from django.db.models import ProtectedError
from django.utils import timezone

from core.audit import audit
from core.errors import DomainError
from ops.models import (
    Alert,
    BookingRequest,
    CarHelpRequest,
    Event,
    EventAssignment,
    Incident,
    KeyOccupancy,
    KeyStation,
    ParkingZone,
    RetrievalRequest,
    Role,
    SafetyHold,
    Shift,
    Task,
    Ticket,
    Venue,
)
from ops.permissions import actor_label, require

DELETE, ARCHIVE, REFUSED = "delete", "archive", "refused"


def _admin(actor, org_id) -> None:
    require(actor, Role.ADMIN)
    if org_id != actor.org_id:
        raise DomainError("forbidden")


def _audit(action, actor, entity_type, entity_id, event_id=None, **summary):
    audit(action, actor_id=actor.id, actor_label=actor_label(actor), channel="console", entity_type=entity_type,
          entity_id=entity_id, event_id=event_id, summary=summary)


# --- history ---------------------------------------------------------------------------------------------------------

def _project_has_history(event) -> bool:
    """Anything recorded while the project ran. Its team, its own extra zones and its hidden-zone choices are set-up,
    not history: they go with it. A booking converted into it is unlinked and can be converted again."""
    return any(model.objects.filter(event=event).exists()
               for model in (Ticket, Shift, Task, RetrievalRequest, Incident, SafetyHold, Alert))


def _place_has_history(venue) -> bool:
    return (Event.objects.filter(venue=venue).exists() or CarHelpRequest.objects.filter(venue=venue).exists()
            or KeyOccupancy.objects.filter(key_station__venue=venue).exists())


def project_check(event) -> dict:
    """What Delete would do now: {"action": delete | archive | refused, "reason": code}."""
    if event.archived_at is not None:
        return {"action": REFUSED, "reason": "already_archived"}
    if not _project_has_history(event):
        return {"action": DELETE, "reason": "empty"}
    if event.status == Event.Status.OPEN:
        return {"action": REFUSED, "reason": "project_open"}
    return {"action": ARCHIVE, "reason": "has_history"}


def place_check(venue) -> dict:
    if venue.archived_at is not None:
        return {"action": REFUSED, "reason": "already_archived"}
    if not _place_has_history(venue):
        return {"action": DELETE, "reason": "empty"}
    if Event.objects.filter(venue=venue, status=Event.Status.OPEN, archived_at__isnull=True).exists():
        return {"action": REFUSED, "reason": "place_has_open_project"}
    return {"action": ARCHIVE, "reason": "has_history"}


# --- projects --------------------------------------------------------------------------------------------------------

def _locked_project(actor, event) -> Event:
    _admin(actor, event.org_id)
    return Event.objects.select_for_update().get(pk=event.pk)  # a plain lock: blocks a shift or ticket racing in


def update_project(actor, event, *, name: str | None = None, starts_at=None) -> Event:
    """A project's name and start time. Moving a project to another place stays out (ADR-0019)."""
    with transaction.atomic():
        event = _locked_project(actor, event)
        if event.archived_at is not None:
            raise DomainError("archived")
        changed = {}
        if name is not None:
            if not name.strip():
                raise DomainError("invalid_input")
            event.name = name.strip()[:160]
            changed["name"] = event.name
        if starts_at is not None:
            event.starts_at = starts_at
            changed["starts_at"] = starts_at.isoformat()
        if changed:
            event.save(update_fields=[k for k in changed])
            _audit("project.update", actor, "event", event.id, event_id=event.id, **changed)
    return event


def remove_project(actor, event) -> str:
    """Deletes an empty project (its team, extra zones and hidden-zone choices with it; a booking converted into it
    becomes convertible again), or archives a closed one with history. Returns "deleted" or "archived"."""
    with transaction.atomic():
        event = _locked_project(actor, event)
        check = project_check(event)
        if check["action"] == REFUSED:
            raise DomainError(check["reason"])
        if check["action"] == DELETE:
            try:
                with transaction.atomic():
                    _audit("project.delete", actor, "event", event.id, event_id=event.id, name=event.name,
                           place=event.venue_id)
                    BookingRequest.objects.filter(event=event).update(
                        event=None, status=BookingRequest.Status.CONTACTED, updated_at=timezone.now())
                    EventAssignment.objects.filter(event=event).delete()
                    event.hidden_zones.clear()
                    ParkingZone.objects.filter(event=event).delete()
                    event.delete()
                    return "deleted"
            except ProtectedError:  # a record not in the history list: keep it, archive instead
                if event.status == Event.Status.OPEN:
                    raise DomainError("project_open") from None
        event.archived_at, event.archived_by = timezone.now(), actor
        event.save(update_fields=["archived_at", "archived_by"])
        _audit("project.archive", actor, "event", event.id, event_id=event.id, name=event.name)
        return "archived"


def restore_project(actor, event) -> Event:
    with transaction.atomic():
        event = _locked_project(actor, event)
        if event.archived_at is None:
            return event
        if Venue.objects.filter(pk=event.venue_id, archived_at__isnull=False).exists():
            raise DomainError("place_archived")  # restore the place first
        event.archived_at, event.archived_by = None, None
        event.save(update_fields=["archived_at", "archived_by"])
        _audit("project.restore", actor, "event", event.id, event_id=event.id)
    return event


# --- places ----------------------------------------------------------------------------------------------------------

def _locked_place(actor, venue) -> Venue:
    _admin(actor, venue.org_id)
    return Venue.objects.select_for_update().get(pk=venue.pk)


def remove_place(actor, venue) -> str:
    """Deletes a place nothing was ever recorded in (its zones and key board with it), or archives one whose projects
    are all closed. Returns "deleted" or "archived"."""
    with transaction.atomic():
        venue = _locked_place(actor, venue)
        check = place_check(venue)
        if check["action"] == REFUSED:
            raise DomainError(check["reason"])
        if check["action"] == DELETE:
            try:
                with transaction.atomic():
                    _audit("place.delete", actor, "venue", venue.id, name=venue.name)
                    ParkingZone.objects.filter(venue=venue).delete()
                    KeyStation.objects.filter(venue=venue).delete()
                    venue.delete()
                    return "deleted"
            except ProtectedError:
                pass  # a record not in the history list: keep it, archive instead
        venue.archived_at, venue.archived_by = timezone.now(), actor
        venue.save(update_fields=["archived_at", "archived_by"])
        _audit("place.archive", actor, "venue", venue.id, name=venue.name)
        return "archived"


def restore_place(actor, venue) -> Venue:
    with transaction.atomic():
        venue = _locked_place(actor, venue)
        if venue.archived_at is not None:
            venue.archived_at, venue.archived_by = None, None
            venue.save(update_fields=["archived_at", "archived_by"])
            _audit("place.restore", actor, "venue", venue.id)
    return venue
