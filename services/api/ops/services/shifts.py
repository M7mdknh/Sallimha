"""Shift attendance and derived availability (docs/01 §1, docs/02 Staff availability)."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.audit import audit
from core.context import staff_app, staff_channel
from core.errors import DomainError
from ops.models import LIVE_TASK_STATUSES, EventAssignment, Role, Shift, Task, UnavailablePeriod
from ops.permissions import actor_label, has_role, require

JOB_TYPES = (Task.Type.RETRIEVAL, Task.Type.RELOCATION)


def live_task(staff):
    """Any live task. A valet may hold one car to bring back or move and one registration (ADR-0014)."""
    return Task.objects.filter(assignee=staff, status__in=LIVE_TASK_STATUSES).order_by("id").first()


def live_job(staff):
    """The live car to bring back or move (offers count)."""
    return Task.objects.filter(assignee=staff, status__in=LIVE_TASK_STATUSES, type__in=JOB_TYPES).first()


def live_intake(staff):
    return Task.objects.filter(assignee=staff, status__in=LIVE_TASK_STATUSES, type=Task.Type.INTAKE).first()


def holds_job(staff) -> bool:
    """Busy for a car to bring back or move. The retired WhatsApp flow keeps one live task of any kind."""
    return (live_job(staff) if staff_app() else live_task(staff)) is not None


def holds_registration(staff) -> bool:
    """Busy for a new registration. The retired WhatsApp flow keeps one live task of any kind."""
    return (live_intake(staff) if staff_app() else live_task(staff)) is not None


def open_shift_for(staff, event=None, *, lock=False):
    qs = Shift.objects.filter(staff=staff, ended_at__isnull=True)
    if event is not None:
        qs = qs.filter(event=event)
    if lock:
        qs = qs.select_for_update(no_key=True)
    return qs.first()


def start_shift(actor, event, staff, now=None) -> Shift:
    now = now or timezone.now()
    require(actor, Role.SUPERVISOR, event)
    if staff.org_id != event.org_id:
        raise DomainError("forbidden")
    if not staff.enabled:
        raise DomainError("staff_disabled")
    if event.status != event.Status.OPEN:
        raise DomainError("event_closed")
    assigned = EventAssignment.objects.filter(event=event, staff=staff).exists()
    if not assigned and staff.role != Role.VALET and not has_role(actor, Role.ADMIN):
        # Adding supervisor-level staff to an event grants event scope: manager+ only.
        raise DomainError("forbidden")
    try:
        with transaction.atomic():
            if not assigned:
                EventAssignment.objects.create(event=event, staff=staff, assigned_by=actor)
            shift = Shift.objects.create(event=event, staff=staff, started_at=now, started_by=actor)
            audit("shift.start", actor_id=actor.id, actor_label=actor_label(actor), channel="console",
                  entity_type="shift", entity_id=shift.id, event_id=event.id, summary={"staff_id": staff.id})
    except IntegrityError as exc:
        raise DomainError("shift_already_open") from exc
    from messaging import notify  # local import: messaging depends on ops

    notify.shift_started(shift)
    return shift


def projects_to_enter(staff):
    """The open projects a valet may check in to (ADR-0030): on the project's team, the project open and not
    archived, the place with it."""
    from ops.models import Event

    return (Event.objects.filter(org_id=staff.org_id, status=Event.Status.OPEN, archived_at__isnull=True,
                                 assignments__staff=staff)
            .select_related("venue").order_by("starts_at", "id"))


def check_in(staff, event, now=None) -> Shift:
    """A valet enters a project from the app (ADR-0030): starts their own shift there. Only a project whose team they
    are on, open and not archived; one open shift per person (the database constraint decides between two taps). A
    repeat for the project they are already in returns that shift."""
    now = now or timezone.now()
    if staff.role != Role.VALET or not staff.enabled:
        raise DomainError("forbidden")
    if event.org_id != staff.org_id or not EventAssignment.objects.filter(event=event, staff=staff).exists():
        raise DomainError("not_on_project_team")
    if event.status != event.Status.OPEN or event.archived_at is not None:
        raise DomainError("event_closed")
    current = open_shift_for(staff)
    if current is not None:
        if current.event_id == event.id:
            return current
        raise DomainError("shift_already_open", project=current.event.name)
    try:
        with transaction.atomic():
            shift = Shift.objects.create(event=event, staff=staff, started_at=now, started_by=staff)
            audit("shift.check_in", actor_id=staff.id, actor_label=actor_label(staff), channel="console",
                  entity_type="shift", entity_id=shift.id, event_id=event.id, summary={"staff_id": staff.id})
    except IntegrityError:
        current = open_shift_for(staff)
        if current is not None and current.event_id == event.id:
            return current
        raise DomainError("shift_already_open") from None
    from messaging import notify  # local import: messaging depends on ops

    notify.shift_started(shift)
    return shift


def check_out(staff, now=None) -> Shift | None:
    """A valet leaves their project from the app (ADR-0030). Refused while they hold a car (the same rule as a
    supervisor ending the shift: custody is never left open); None when there is no shift to leave."""
    now = now or timezone.now()
    with transaction.atomic():
        shift = open_shift_for(staff, lock=True)
        if shift is None:
            return None
        if live_task(staff) is not None:
            raise DomainError("custody_open")
        UnavailablePeriod.objects.filter(shift=shift, ended_at__isnull=True).update(ended_at=now)
        shift.ended_at = now
        shift.ended_by = staff
        shift.save(update_fields=["ended_at", "ended_by"])
        audit("shift.check_out", actor_id=staff.id, actor_label=actor_label(staff), channel="console",
              entity_type="shift", entity_id=shift.id, event_id=shift.event_id, summary={"staff_id": staff.id})
    return shift


def end_shift(actor, shift, now=None) -> Shift:
    now = now or timezone.now()
    require(actor, Role.SUPERVISOR, shift.event)
    with transaction.atomic():
        shift = Shift.objects.select_for_update(no_key=True).get(pk=shift.pk)
        if shift.ended_at is not None:
            return shift
        if live_task(shift.staff) is not None:
            raise DomainError("custody_open")
        UnavailablePeriod.objects.filter(shift=shift, ended_at__isnull=True).update(ended_at=now)
        shift.ended_at = now
        shift.ended_by = actor
        shift.save(update_fields=["ended_at", "ended_by"])
        audit("shift.end", actor_id=actor.id, actor_label=actor_label(actor), channel="console",
              entity_type="shift", entity_id=shift.id, event_id=shift.event_id, summary={"staff_id": shift.staff_id})
    return shift


def set_availability(staff, available: bool, now=None) -> str:
    """Valet preference. Returns available | unavailable | break_pending | no_shift."""
    now = now or timezone.now()
    with transaction.atomic():
        shift = open_shift_for(staff, lock=True)
        if shift is None:
            return "no_shift"
        busy = live_task(staff) is not None
        if available:
            UnavailablePeriod.objects.filter(shift=shift, ended_at__isnull=True).update(ended_at=now)
            changed = shift.availability != Shift.Availability.AVAILABLE or shift.break_pending
            shift.availability = Shift.Availability.AVAILABLE
            shift.break_pending = False
            if shift.idle_since is None or changed:
                shift.idle_since = None if busy else now
            shift.save(update_fields=["availability", "break_pending", "idle_since"])
            result = "available"
        elif busy:
            shift.break_pending = True
            shift.save(update_fields=["break_pending"])
            result = "break_pending"
        else:
            if shift.availability != Shift.Availability.UNAVAILABLE:
                UnavailablePeriod.objects.create(shift=shift, started_at=now)
            shift.availability = Shift.Availability.UNAVAILABLE
            shift.save(update_fields=["availability"])
            result = "unavailable"
        audit(f"availability.{result}", actor_id=staff.id, actor_label=actor_label(staff), channel=staff_channel(),
              entity_type="shift", entity_id=shift.id, event_id=shift.event_id)
    return result


def set_assisted(actor, shift, on: bool, reason: str = "", now=None) -> Shift:
    """Staff connectivity loss (ADR-0011): a supervisor marks that this valet's device is not working, so the
    supervisor may record what the valet reports in person or by radio. Cleared the same way."""
    now = now or timezone.now()
    require(actor, Role.SUPERVISOR, shift.event)
    if on and not reason.strip():
        raise DomainError("reason_required")
    with transaction.atomic():
        shift = Shift.objects.select_for_update(no_key=True).get(pk=shift.pk)
        if shift.ended_at is not None:
            raise DomainError("invalid_state")
        if bool(shift.assisted_since) != bool(on):
            shift.assisted_since = now if on else None
            shift.save(update_fields=["assisted_since"])
            audit("shift.assisted_on" if on else "shift.assisted_off", actor_id=actor.id,
                  actor_label=actor_label(actor), channel="console", entity_type="shift", entity_id=shift.id,
                  event_id=shift.event_id, summary={"staff_id": shift.staff_id, "reason": reason.strip()[:200]})
    return shift


def is_assisted(staff, event) -> bool:
    shift = open_shift_for(staff, event)
    return bool(shift and shift.assisted_since)


def on_task_released(staff, now=None) -> None:
    """Called inside the transaction that ends a valet's live task."""
    now = now or timezone.now()
    shift = open_shift_for(staff, lock=True)
    if shift is None:
        return
    if live_task(staff) is not None:
        return  # the other job is still live (ADR-0014): a pending break and idleness wait for it
    shift.idle_since = now
    if shift.break_pending:
        shift.break_pending = False
        shift.availability = Shift.Availability.UNAVAILABLE
        UnavailablePeriod.objects.create(shift=shift, started_at=now)
    shift.save(update_fields=["idle_since", "break_pending", "availability"])


def on_duty(staff, event) -> bool:
    """Enabled, on an open shift of this event, marked available and not waiting for a break."""
    if not staff.enabled:
        return False
    shift = open_shift_for(staff, event)
    return bool(shift and shift.availability == Shift.Availability.AVAILABLE and not shift.break_pending)


def is_available(staff, event) -> bool:
    """Free for a car to bring back or move."""
    if not staff.enabled:
        return False
    shift = open_shift_for(staff, event)
    return bool(
        shift
        and shift.availability == Shift.Availability.AVAILABLE
        and not shift.break_pending
        and not holds_job(staff)
    )
