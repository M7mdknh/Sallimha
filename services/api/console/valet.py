"""Read model for the valet app (ADR-0011): one answer to "what do I do now?".

A valet sees their own shift, their own live task and that task's ticket — with the customer's number masked — and
nothing else. Everything here is derived from the same rows the services lock and change."""

from core.models import AuditEvent
from core.views_health import whatsapp_status
from ops.models import (
    CustodyTransfer,
    EventAssignment,
    KeyOccupancy,
    KeyStation,
    Media,
    RetrievalRequest,
    Shift,
    Task,
    Ticket,
)
from ops.services import guest_messages, holds, intake, location, places, shifts, vehicles
from ops.services.outage import active_whatsapp_outage

RECENT = 5


def _t(ticket) -> str:
    return f"#{ticket.display_number:03d}"


def _availability(shift) -> str:
    if shift.break_pending:
        return "break_pending"
    return "available" if shift.availability == Shift.Availability.AVAILABLE else "unavailable"


def _pending_transfer(staff, ticket, kind):
    return (CustodyTransfer.objects.filter(ticket=ticket, kind=kind, to_staff=staff, acknowledged_at__isnull=True)
            .select_related("from_staff").order_by("-id").first())


def _intake_step(staff, ticket, photos: int, task=None) -> tuple[str, CustodyTransfer | None]:
    if task is not None and task.status == Task.Status.OFFERED:
        return "offer", None  # a waiting car the supervisor offered (ADR-0031)
    transfer = _pending_transfer(staff, ticket, CustodyTransfer.Kind.INTAKE_HANDOFF)
    if transfer is not None:
        return "custody_ack", transfer
    if ticket.parking_started_at is not None:
        return "park", None
    if photos < intake.REQUIRED_PHOTOS and not ticket.photos_exception_reason:
        return "photos", None
    return "start_parking", None  # no receipt question (ADR-0013): the message status is shown instead


def _retrieval_step(staff, task, ticket) -> tuple[str, CustodyTransfer | None]:
    if task.status == Task.Status.OFFERED:
        return "offer", None
    if task.status == Task.Status.RESERVED:
        return "custody_ack", _pending_transfer(staff, ticket, CustodyTransfer.Kind.RETRIEVAL_TRANSFER)
    if ticket.state == Ticket.State.READY:
        return "deliver", None  # no collection code (ADR-0014)
    return "bring", None


def _entry(ticket) -> dict:
    """The structured entry behind the displayed plate. A Saudi plate is stored as both rows, "ا ب ح ١٢٣٤ | J B A
    1234" (ADR-0026): the correction form gets the Arabic letters in reading order and the Western digits. Plates from
    before ADR-0026 are "letters digits"."""
    letters, digits, text = "", "", ""
    if ticket.plate_kind == Ticket.PlateKind.SAUDI:
        arabic_row, bar, english_row = ticket.vehicle_plate.partition(" | ")
        if bar:
            letters, digits = arabic_row.rpartition(" ")[0], english_row.rpartition(" ")[2]
        else:
            letters, _, digits = ticket.vehicle_plate.rpartition(" ")
    elif ticket.plate_kind == Ticket.PlateKind.OTHER:
        text = ticket.vehicle_plate
    return {"plate_kind": ticket.plate_kind or Ticket.PlateKind.OTHER, "plate_letters": letters,
            "plate_digits": digits, "plate_text": text, "vehicle_description": ticket.vehicle_description,
            "plate_missing_reason": ticket.vehicle_exception_reason if ticket.plate_kind == Ticket.PlateKind.NONE
            else "", "language": ticket.guest_language if ticket.guest_language in ("ar", "en") else "ar",
            **vehicles.picked(ticket)}


def _move_reason(task) -> str:
    row = AuditEvent.objects.filter(action="relocation.offer", entity_type="ticket", entity_id=task.ticket_id,
                                    summary__task_id=task.id).first()
    return (row.summary or {}).get("reason", "") if row else ""


def _task(staff, task) -> dict:
    ticket = task.ticket
    photos = Media.objects.filter(ticket=ticket, kind=Media.Kind.INTAKE, deleted_at__isnull=True).count()
    if task.type == Task.Type.INTAKE:
        step, transfer = _intake_step(staff, ticket, photos, task)
    elif task.type == Task.Type.RETRIEVAL:
        step, transfer = _retrieval_step(staff, task, ticket)
    else:
        step, transfer = ("offer" if task.status == Task.Status.OFFERED else "move"), None
    binding = ticket.bindings.filter(revoked_at__isnull=True).first()
    occupancy = KeyOccupancy.objects.filter(ticket=ticket, released_at__isnull=True).first()
    zone = ticket.location_zone
    deadline = None
    if task.status == Task.Status.OFFERED:
        deadline = min(d for d in (task.offer_deadline, task.hard_deadline) if d) if task.hard_deadline else None
    return {
        "id": task.id, "type": task.type, "status": task.status, "step": step, "deadline": deadline,
        "shown": task.offer_sent_at is not None,
        "reason": _move_reason(task) if task.type == Task.Type.RELOCATION else "",
        "ticket": {
            "id": ticket.id, "number": _t(ticket),
            "vehicle": " ".join(p for p in (ticket.vehicle_plate, ticket.vehicle_description) if p) or "—",
            "location": f"{zone.code} {ticket.location_detail}".strip() if zone else "",
            "place": location.describe(ticket) if zone else None,
            "hook": occupancy.hook_number if occupancy else None,
            "phone_masked": binding.phone_masked if binding else None,
            "photos": photos, "photos_required": intake.REQUIRED_PHOTOS,
            "contact_state": ticket.contact_state, "state": ticket.state,
            "message": guest_messages.ticket_message(ticket),
            "early_request": RetrievalRequest.objects.filter(
                ticket=ticket, state=RetrievalRequest.State.WAITING_FOR_PARKING).exists(),
            "handover_blocked": holds.handover_blocked(ticket),
            "entry": _entry(ticket) if task.type == Task.Type.INTAKE else None,
            "parking_started": ticket.parking_started_at is not None,
        },
        "custody": ({"transfer_id": transfer.id, "vehicle_location": transfer.vehicle_location,
                     "key_location": transfer.key_location,
                     "from_name": transfer.from_staff.full_name if transfer.from_staff_id else ""}
                    if transfer is not None else None),
    }


def _requests(staff, shift, now) -> tuple[list[dict], bool]:
    """The open list (ADR-0014): every waiting request of the valet's operation, longest wait first, the same for
    every valet except the "you parked it" mark. A read only."""
    from ops.services.dispatch import open_requests, timings

    if shift is None:
        return [], False
    cfg = timings(shift.event)
    rows = []
    for req in open_requests(shift.event).select_related("ticket", "ticket__location_zone"):
        ticket = req.ticket
        waited = max(0, int((now - req.requested_at).total_seconds()))
        occupancy = KeyOccupancy.objects.filter(ticket=ticket, released_at__isnull=True).first()
        zone = ticket.location_zone
        rows.append({
            "request_id": req.id, "ticket": _t(ticket),
            "vehicle": " ".join(p for p in (ticket.vehicle_plate, ticket.vehicle_description) if p) or "—",
            "location": f"{zone.code} {ticket.location_detail}".strip() if zone else "",
            "hook": occupancy.hook_number if occupancy else None, "waited_s": waited,
            "level": ("very_late" if waited >= cfg["wait_critical_s"] else
                      "late" if waited >= cfg["wait_warning_s"] else "ok"),
            "mine": ticket.parked_by_id == staff.id,
        })
    return rows, shifts.on_duty(staff, shift.event) and not shifts.holds_job(staff)


def _venue(event) -> dict:
    station = KeyStation.objects.filter(venue_id=event.venue_id).order_by("id").first()
    zones = places.zones_for(event)  # the project's zones (ADR-0019)
    venue = event.venue
    centre = ({"lat": float(venue.latitude), "lng": float(venue.longitude)}
              if venue.latitude is not None and venue.longitude is not None else None)
    return {"zones": [{"code": z.code, "label_ar": z.label_ar, "label_en": z.label_en} for z in zones],
            "hook_count": station.hook_count if station else 0,
            "centre": centre}  # where the map opens: never a car's position (ADR-0013)


def work(staff, now) -> dict:
    shift = shifts.open_shift_for(staff)
    live = list(Task.objects.filter(assignee=staff, status__in=["RESERVED", "OFFERED", "ACCEPTED"])
                .select_related("ticket", "ticket__location_zone", "event").order_by("id"))
    task = next((t for t in live if t.type != Task.Type.INTAKE), None)  # the car to bring back or move
    registering = next((t for t in live if t.type == Task.Type.INTAKE), None)
    assigned, projects = None, []
    if shift is None:
        projects = [{"id": e.id, "name": e.name, "venue": e.venue.name, "maps_url": places.maps_url(e.venue),
                     "starts_at": e.starts_at} for e in shifts.projects_to_enter(staff)]
        row = (EventAssignment.objects.filter(staff=staff, event__status="OPEN", event__archived_at__isnull=True)
               .select_related("event__venue").order_by("-event__starts_at").first())
        assigned = ({"event": row.event.name, "venue": row.event.venue.name,
                     "maps_url": places.maps_url(row.event.venue)} if row else None)
    first = task or registering
    event = shift.event if shift is not None else (first.event if first is not None else None)
    recent = []
    if shift is not None:
        done = (Task.objects.filter(assignee=staff, event=shift.event, status=Task.Status.COMPLETED,
                                    completed_at__gte=shift.started_at)
                .select_related("ticket").order_by("-completed_at")[:RECENT])
        recent = [{"ticket": _t(t.ticket), "type": t.type, "at": t.completed_at} for t in done]
    delayed = whatsapp_status() == "degraded" or active_whatsapp_outage(staff.org) is not None
    requests, can_take = _requests(staff, shift, now)
    waiting = []
    if shift is not None:
        waiting = [{"ticket_id": t.id, "ticket": _t(t),
                    "vehicle": " ".join(p for p in (t.vehicle_plate, t.vehicle_description) if p) or "—",
                    "waited_s": max(0, int((now - t.created_at).total_seconds()))}
                   for t in intake.waiting_cars(shift.event)]
    return {
        "server_time": now,
        "me": {"id": staff.id, "name": staff.full_name},
        "shift": ({"id": shift.id, "availability": _availability(shift), "assisted": shift.assisted_since is not None,
                   "event": {"id": shift.event_id, "name": shift.event.name, "venue": shift.event.venue.name,
                             "maps_url": places.maps_url(shift.event.venue)}}
                  if shift is not None else None),
        "assigned": assigned,
        "projects": projects,
        "venue": _venue(event) if event is not None else None,
        "customer_messages": "delayed" if delayed else "ok",
        "task": _task(staff, task) if task is not None else None,
        "intake": _task(staff, registering) if registering is not None else None,
        "requests": requests, "can_take": can_take,
        "waiting": waiting,
        "can_park": bool(shift) and shifts.on_duty(staff, shift.event) and not shifts.holds_registration(staff),
        "recent": recent,
    }
