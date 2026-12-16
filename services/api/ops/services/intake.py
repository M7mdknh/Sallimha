"""Vehicle intake and parking (docs/01 §2–§3, docs/04 intake table, ADR-0005 C1/C3/C4)."""

import re
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from core.audit import audit
from core.context import staff_channel
from core.crypto import encrypt_text, keyed_hash
from core.errors import DomainError
from core.locks import lock_event
from core.phone import ParsedPhone, PhoneInvalid, parse_phone
from core.plate import PlateInvalid, other_plate, saudi_plate, search_key
from messaging import outbox
from ops.models import (
    LIVE_TASK_STATUSES,
    CustodyTransfer,
    Event,
    GuestBinding,
    KeyOccupancy,
    KeyStation,
    Media,
    RetrievalRequest,
    Role,
    Task,
    Ticket,
)
from ops.permissions import actor_label, can_access_event, has_role
from ops.services import places, shifts, tokens
from ops.services.alerts import raise_alert
from ops.services.media import store_private

REQUIRED_PHOTOS = 1  # at least one drop-off photo; more may be added until parking starts (ADR-0025)
_PLATE = re.compile(r"^\s*((?:[A-Za-zء-ي]{1,3}\s*\d{1,4})|(?:\d{1,4}\s*[A-Za-zء-ي]{1,3}))(?=\s|$)(.*)$")


def _audit(action, actor, ticket, channel=None, **summary):
    audit(action, actor_id=actor.id if actor else None, actor_label=actor_label(actor),
          channel=channel or staff_channel(),
          entity_type="ticket", entity_id=ticket.id, event_id=ticket.event_id, summary=summary)


def intake_task(ticket) -> Task | None:
    return Task.objects.filter(ticket=ticket, type=Task.Type.INTAKE, status__in=LIVE_TASK_STATUSES).first()


def _lock_ticket(ticket) -> Ticket:
    return Ticket.objects.select_for_update(no_key=True).get(pk=ticket.pk)


def owned_intake_task(ticket) -> Task | None:
    """The registration someone holds: an accepted job. A waiting car offered to a valet (ADR-0031) is not theirs
    until they accept it, so no photo, start parking, correction or start over before that."""
    return Task.objects.filter(ticket=ticket, type=Task.Type.INTAKE, status=Task.Status.ACCEPTED).first()


def _require_owner(valet, ticket) -> Task:
    task = owned_intake_task(ticket)
    if task is None or task.assignee_id != valet.id:
        raise DomainError("not_intake_owner")
    return task


def _bump(ticket, *fields):
    ticket.version += 1
    ticket.save(update_fields=[*fields, "version"])


CARD_NUMBERS = range(1, 1000)  # the paired key-tag and customer cards are numbered 001–999 (ADR-0022)
FREE_STATES = (Ticket.State.DELIVERED, Ticket.State.CANCELLED)  # a card's number is free again after these


def number_in_use(event, number: int) -> bool:
    return Ticket.objects.filter(event=event, display_number=number).exclude(state__in=FREE_STATES).exists()


def hook_holder(event, number: int) -> KeyOccupancy | None:
    """The key still hanging on hook `number` at this place (ADR-0026: the tag's number is its hook). Hooks belong to
    the place and keep a key across projects until it is released (ADR-0005 C1), so an earlier project's car can hold
    the hook of a card number this project has not used yet."""
    return (KeyOccupancy.objects.filter(key_station__venue_id=event.venue_id, hook_number=number,
                                        released_at__isnull=True)
            .select_related("ticket__event").order_by("id").first())


def _held_elsewhere(holder: KeyOccupancy) -> DomainError:
    ticket = holder.ticket
    return DomainError("card_hook_held", ticket=f"#{ticket.display_number:03d}", project=ticket.event.name)


def _allocate_number(event, card_number: int | None) -> int:
    """The ticket's number: the paired card's (refused while another car holds it, or while another car's key still
    hangs on its hook at this place), or the next free one. The caller holds the event row lock."""
    if card_number is not None:
        if number_in_use(event, card_number):
            raise DomainError("card_in_use", ticket=f"#{card_number:03d}")
        holder = hook_holder(event, card_number)
        if holder is not None:  # 2026-12-17: refused at the entrance, not discovered at parking
            raise _held_elsewhere(holder)
        return card_number
    event.display_seq += 1
    while number_in_use(event, event.display_seq):  # skip a number a card already holds
        event.display_seq += 1
    event.save(update_fields=["display_seq"])
    return event.display_seq


def register_vehicle(valet, now=None, *, card_number: int | None = None) -> Ticket:
    """`card_number`: the paired card handed to the customer, whose key tag goes on the key (ADR-0022); the ticket
    takes its number. Without one (the retired WhatsApp flow, setup commands) the next free number is used."""
    now = now or timezone.now()
    if card_number is not None and (not isinstance(card_number, int) or card_number not in CARD_NUMBERS):
        raise DomainError("card_invalid")
    shift = shifts.open_shift_for(valet)
    if shift is None or not valet.enabled:
        raise DomainError("not_on_shift")
    try:
        with transaction.atomic():
            # The dispatcher's per-event lock: in the retired WhatsApp flow a registration and an automatic offer to the
            # same valet never interleave, so its one-task check holds. In the app the database allows one live
            # registration and one live job per valet (ADR-0014).
            lock_event(shift.event_id)
            if shifts.holds_registration(valet):
                raise DomainError("busy")
            if not shifts.on_duty(valet, shift.event):
                raise DomainError("not_available")
            event = Event.objects.select_for_update(no_key=True).get(pk=shift.event_id)
            if event.status != Event.Status.OPEN:
                raise DomainError("event_closed")
            number = _allocate_number(event, card_number)
            ticket = Ticket.objects.create(event=event, display_number=number, registered_by=valet, created_at=now)
            Task.objects.create(event=event, ticket=ticket, type=Task.Type.INTAKE, status=Task.Status.ACCEPTED,
                                assignee=valet, reserved_at=now, accepted_at=now)
            _audit("ticket.register", valet, ticket)
    except IntegrityError as exc:
        if card_number is not None and number_in_use(Event.objects.get(pk=shift.event_id), card_number):
            raise DomainError("card_in_use", ticket=f"#{card_number:03d}") from exc  # a race for the same card
        raise DomainError("busy") from exc
    return ticket


def set_guest_phone(valet, ticket, raw: str) -> ParsedPhone:
    _require_owner(valet, ticket)
    if ticket.bindings.filter(revoked_at__isnull=True).exists():
        raise DomainError("already_confirmed")
    try:
        return parse_phone(raw)
    except PhoneInvalid as exc:
        raise DomainError("phone_invalid") from exc


def _create_binding(ticket, e164: str, language: str, actor, revision: int, now) -> GuestBinding:
    """Every customer number bound to a ticket passes here: a valet of this project is not its customer (ADR-0028)."""
    from ops.services.staff_whatsapp import refuse_staff_number

    parsed = parse_phone(e164)
    refuse_staff_number(ticket.event, parsed.e164)
    return GuestBinding.objects.create(
        ticket=ticket, revision=revision, phone_enc=encrypt_text(parsed.e164),
        phone_hash=keyed_hash(parsed.e164, "phone"), phone_masked=parsed.masked, language=language,
        consent_at=now, confirmed_by=actor,
    )


def send_ticket(ticket, binding, now=None) -> None:
    token = tokens.issue("guest_request", ticket=ticket, binding=binding)
    venue = ticket.event.venue
    outbox.enqueue("guest.ticket", binding=binding, ticket=ticket, template="guest.ticket",
                   params={"ticket": f"#{ticket.display_number:03d}", "venue": venue.name},
                   buttons=[(token, "request_car")], dedupe_key=f"guest.ticket:{ticket.id}:{binding.revision}",
                   now=now)


def send_parked(ticket, binding, now=None) -> None:
    """"Your car is parked" with the Request my car button and the customer's digital card (ADR-0023): the ticket
    number, plate, car and venue, drawn when the message is sent. No car photo (the owner's choice, 2026-12-12). Each
    number the ticket is bound to gets its own card (a corrected number after parking)."""
    token = tokens.issue("guest_request", ticket=ticket, binding=binding)
    outbox.enqueue("guest.parked", binding=binding, ticket=ticket, template="guest.parked_photo",
                   params={"ticket": f"#{ticket.display_number:03d}", "__card": True},
                   buttons=[(token, "request_car")], dedupe_key=f"guest.parked:{ticket.id}:{binding.revision}",
                   now=now)


def confirm_guest_phone(valet, ticket, e164: str, language: str = "ar", now=None) -> GuestBinding:
    now = now or timezone.now()
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        _require_owner(valet, ticket)
        if ticket.state != Ticket.State.RECEIVED:
            raise DomainError("invalid_state")
        if ticket.bindings.filter(revoked_at__isnull=True).exists():
            raise DomainError("already_confirmed")
        binding = _create_binding(ticket, e164, language, valet, 1, now)
        ticket.phone_confirmed_at = now
        ticket.guest_language = language
        _bump(ticket, "phone_confirmed_at", "guest_language")
        send_ticket(ticket, binding, now)
        _audit("guest.phone_confirmed", valet, ticket, masked=binding.phone_masked)
    return binding


@dataclass(frozen=True)
class VehicleEntry:
    """How the valet identified the car: a Saudi plate as entered or another plate as typed (ADR-0013, ADR-0015), and
    the make, model and colour picked from the catalogue. `key` is the internal search key; never shown as the
    plate."""
    kind: str
    plate: str
    key: str
    description: str
    missing_reason: str = ""
    make: str = ""
    model: str = ""
    colour: str = ""


ACTIVE_STATES = (Ticket.State.RECEIVED, Ticket.State.PARKED, Ticket.State.RETRIEVING, Ticket.State.READY,
                 Ticket.State.UNCLAIMED)


def vehicle_entry(kind: str, *, letters: str = "", digits: str = "", text: str = "", description: str = "",
                  missing_reason: str = "", car=None) -> VehicleEntry:
    """`car` is a vehicles.CarSpec from the lists (the valet app); without it the description is kept as written
    (the supervisor's relayed registration)."""
    description = (car.description if car is not None else (description or "").strip())[:200]
    try:
        if kind == Ticket.PlateKind.SAUDI:
            plate = saudi_plate(letters, digits)
        elif kind == Ticket.PlateKind.OTHER:
            plate = other_plate(text)
        elif kind == Ticket.PlateKind.NONE:
            raise DomainError("plate_required")  # ADR-0015: no longer offered; a plate is always entered
        else:
            raise DomainError("invalid_input")
    except PlateInvalid as exc:
        raise DomainError(exc.code) from exc
    return VehicleEntry(kind=kind, plate=plate.display, key=plate.key, description=description,
                        make=car.make if car else "", model=car.model if car else "",
                        colour=car.colour if car else "")


def guest_number(raw: str, region: str = "SA") -> ParsedPhone:
    try:
        return parse_phone(raw, region)
    except PhoneInvalid as exc:
        raise DomainError(exc.code) from exc


def possible_duplicate(ticket, key: str):
    """Another car with the same plate still active in this operation (delivered and cancelled cars never count)."""
    if not key:
        return None
    return (Ticket.objects.filter(event_id=ticket.event_id, plate_key=key, state__in=ACTIVE_STATES)
            .exclude(pk=ticket.pk).order_by("id").first())


def apply_vehicle(ticket, entry: VehicleEntry) -> None:
    ticket.vehicle_plate = entry.plate[:40]
    ticket.plate_kind = entry.kind
    ticket.plate_key = entry.key[:40]
    ticket.vehicle_description = entry.description
    ticket.vehicle_make, ticket.vehicle_model, ticket.vehicle_colour = entry.make, entry.model, entry.colour
    ticket.vehicle_raw = " ".join(p for p in (entry.plate, entry.description) if p)[:500]
    if entry.missing_reason:
        ticket.vehicle_exception_reason = entry.missing_reason


def _duplicate(twin, valet) -> DomainError:
    mine = twin.tasks.filter(assignee=valet, status__in=LIVE_TASK_STATUSES).exists()
    return DomainError("possible_duplicate", ticket=f"#{twin.display_number:03d}", ticket_id=twin.id,
                       ticket_state=twin.state, mine=mine)


def correct_vehicle(valet, ticket, entry: VehicleEntry, *, confirm_duplicate: bool = False, now=None) -> Ticket:
    """Staff app (ADR-0014): the registering valet corrects the plate or description until parking is recorded. The
    same duplicate check as registration applies; the search key is recomputed; the change is audited."""
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        _require_owner(valet, ticket)
        if ticket.state != Ticket.State.RECEIVED:
            raise DomainError("invalid_state")
        twin = possible_duplicate(ticket, entry.key)
        if twin is not None and not confirm_duplicate:
            raise _duplicate(twin, valet)
        before = " ".join(p for p in (ticket.vehicle_plate, ticket.vehicle_description) if p)
        apply_vehicle(ticket, entry)
        ticket.vehicle_exception_reason = entry.missing_reason  # clears a reason left by a pre-ADR-0015 "no plate"
        _bump(ticket, "vehicle_plate", "plate_kind", "plate_key", "vehicle_description", "vehicle_raw",
              "vehicle_exception_reason", "vehicle_make", "vehicle_model", "vehicle_colour")
        _audit("ticket.vehicle_corrected", valet, ticket, plate_kind=entry.kind, before=before[:120],
               duplicate_confirmed=bool(twin))
    return ticket


def register_with_guest(valet, guest_phone: str, entry: VehicleEntry, language: str = "ar", *, region: str = "SA",
                        confirm_duplicate: bool = False, card_number: int | None = None, now=None) -> Ticket:
    """Staff app, stage 1 (ADR-0011, ADR-0013): the customer's number and the car, then the ticket is queued. One
    transaction registers the car in the valet's custody, records the vehicle, binds the customer and queues their
    WhatsApp ticket; a refused number, plate or unconfirmed possible duplicate leaves nothing behind."""
    now = now or timezone.now()
    if language not in ("ar", "en"):
        raise DomainError("invalid_input")
    parsed = guest_number(guest_phone, region)
    waiting = _waiting_with_card(valet, card_number)
    if waiting is not None:  # ADR-0031: the supervisor took this car in; the valet continues it, it is not a new car
        return _continue_waiting(valet, waiting, entry, now)
    with transaction.atomic():
        ticket = register_vehicle(valet, now=now, card_number=card_number)
        twin = possible_duplicate(ticket, entry.key)
        if twin is not None and not confirm_duplicate:
            raise _duplicate(twin, valet)
        ticket = _lock_ticket(ticket)
        apply_vehicle(ticket, entry)
        _bump(ticket, "vehicle_plate", "plate_kind", "plate_key", "vehicle_description", "vehicle_raw",
              "vehicle_exception_reason", "vehicle_make", "vehicle_model", "vehicle_colour")
        _audit("ticket.vehicle", valet, ticket, plate_kind=entry.kind, duplicate_confirmed=bool(twin))
        confirm_guest_phone(valet, ticket, parsed.e164, language=language, now=now)
    return Ticket.objects.get(pk=ticket.pk)


def _waiting_with_card(valet, card_number) -> Ticket | None:
    """The car with this card that a supervisor took in and that this valet may park: waiting for anyone, or offered to
    them. None for any other number (a new car)."""
    shift = shifts.open_shift_for(valet)
    if shift is None or card_number is None:
        return None
    ticket = (Ticket.objects.filter(event_id=shift.event_id, display_number=card_number, state=Ticket.State.RECEIVED,
                                    parking_started_at__isnull=True).first())
    if ticket is None:
        return None
    live = Task.objects.filter(ticket=ticket, status__in=LIVE_TASK_STATUSES).first()
    if live is None or (live.status == Task.Status.OFFERED and live.assignee_id == valet.id):
        return ticket
    return None


def _continue_waiting(valet, ticket, entry: VehicleEntry, now) -> Ticket:
    """A valet who entered a waiting car in the registration form (same card): they take it, or accept it if it was
    offered to them, and continue at the photos. Its customer already has the ticket, so nothing is sent again. A
    different plate means the wrong card or car: refused, nothing changes."""
    if entry.key and ticket.plate_key and entry.key != ticket.plate_key:
        raise DomainError("card_waiting_other_car", ticket=f"#{ticket.display_number:03d}", plate=ticket.vehicle_plate)
    offer = Task.objects.filter(ticket=ticket, assignee=valet, status=Task.Status.OFFERED).first()
    outcome = accept_parking_offer(valet, offer.id, now) if offer else take_waiting(valet, ticket.id, now)
    if outcome not in ("taken", "accepted", "duplicate"):
        raise DomainError("busy" if outcome == "busy" else "car_taken")
    return Ticket.objects.get(pk=ticket.pk)


def register_by_supervisor(actor, event, guest_phone: str, entry: VehicleEntry, language: str = "ar", *,
                           region: str = "SA", confirm_duplicate: bool = False, card_number: int,
                           now=None) -> Ticket:
    """ADR-0031: the supervisor takes a car in at the entrance (number, plate, card) without waiting for a valet. One
    transaction creates the ticket, binds the customer and queues their WhatsApp ticket, as a valet's registration,
    but creates no job: the supervisor holds the car until a valet takes it from the waiting list or accepts the
    supervisor's offer. Valets on shift are alerted (when alerts are on)."""
    from ops.permissions import require
    from ops.services.staff_whatsapp import alert_park

    now = now or timezone.now()
    require(actor, Role.SUPERVISOR, event)
    if language not in ("ar", "en"):
        raise DomainError("invalid_input")
    if not isinstance(card_number, int) or card_number not in CARD_NUMBERS:
        raise DomainError("card_invalid")
    parsed = guest_number(guest_phone, region)
    try:
        with transaction.atomic():
            lock_event(event.id)
            event = Event.objects.select_for_update(no_key=True).get(pk=event.pk)
            if event.status != Event.Status.OPEN or event.archived_at is not None:
                raise DomainError("event_closed")
            number = _allocate_number(event, card_number)
            ticket = Ticket.objects.create(event=event, display_number=number, registered_by=actor, created_at=now)
            twin = possible_duplicate(ticket, entry.key)
            if twin is not None and not confirm_duplicate:
                raise _duplicate(twin, actor)
            apply_vehicle(ticket, entry)
            binding = _create_binding(ticket, parsed.e164, language, actor, 1, now)
            ticket.phone_confirmed_at = now
            ticket.guest_language = language
            _bump(ticket, "vehicle_plate", "plate_kind", "plate_key", "vehicle_description", "vehicle_raw",
                  "vehicle_exception_reason", "vehicle_make", "vehicle_model", "vehicle_colour", "phone_confirmed_at",
                  "guest_language")
            send_ticket(ticket, binding, now)
            _audit("ticket.register", actor, ticket, channel="console", waiting=True,
                   duplicate_confirmed=bool(twin))
            _audit("guest.phone_confirmed", actor, ticket, channel="console", masked=binding.phone_masked)
            alert_park(ticket, now)
    except IntegrityError as exc:
        raise DomainError("card_in_use", ticket=f"#{card_number:03d}") from exc  # a race for the same card
    return ticket


def waiting_cars(event):
    """Cars taken in by a supervisor that no valet holds yet (ADR-0031), oldest first. An offered car is not listed:
    it waits for that valet's answer."""
    held = Task.objects.filter(ticket=OuterRef("pk"), status__in=LIVE_TASK_STATUSES)
    return (Ticket.objects.filter(event=event, state=Ticket.State.RECEIVED, parking_started_at__isnull=True)
            .exclude(Exists(held)).order_by("created_at", "id"))


def take_waiting(staff, ticket_id: int, now=None) -> str:
    """ADR-0031: a free valet takes a car from the waiting list; the first to take it gets it, as with the requests list
    (ADR-0014). It becomes their registration job, continued as usual (photos, start parking, spot and hook). Returns
    taken | duplicate | gone | busy | not_available; shift, scope and availability are rechecked under the locks."""
    now = now or timezone.now()
    shift = shifts.open_shift_for(staff)
    if shift is None or not staff.enabled or staff.role != Role.VALET:
        return "not_available"
    try:
        with transaction.atomic():
            lock_event(shift.event_id)
            ticket = (Ticket.objects.select_for_update(no_key=True)
                      .filter(pk=ticket_id, event_id=shift.event_id).first())
            if ticket is None:
                return "gone"
            held = intake_task(ticket)
            if held is not None and held.assignee_id == staff.id and held.status == Task.Status.ACCEPTED:
                return "duplicate"
            if not shifts.on_duty(staff, shift.event):
                return "not_available"
            if shifts.holds_registration(staff):
                return "busy"
            if (held is not None or ticket.state != Ticket.State.RECEIVED or ticket.parking_started_at is not None
                    or shift.event.status != Event.Status.OPEN
                    or Task.objects.filter(ticket=ticket, status__in=LIVE_TASK_STATUSES).exists()):
                return "gone"
            Task.objects.create(event_id=shift.event_id, ticket=ticket, type=Task.Type.INTAKE,
                                status=Task.Status.ACCEPTED, assignee=staff, reserved_at=now, accepted_at=now)
            _audit("ticket.take_waiting", staff, ticket)
    except IntegrityError as exc:
        from ops.services.dispatch import _violated

        return "busy" if _violated(exc) == "one_live_intake_per_staff" else "gone"
    return "taken"


def _waiting(ticket) -> bool:
    return (ticket.state == Ticket.State.RECEIVED and ticket.parking_started_at is None
            and not Task.objects.filter(ticket=ticket, status__in=LIVE_TASK_STATUSES).exists())


def offer_parking_to(actor, ticket, valet, now=None) -> Task:
    """ADR-0031: the supervisor offers a waiting car to a named valet. Custody does not move until the valet accepts in
    the app; declined or lapsed (the project's hard limit) it returns to the waiting list."""
    from ops.permissions import require
    from ops.services.dispatch import timings

    now = now or timezone.now()
    require(actor, Role.SUPERVISOR, ticket.event)
    if valet.org_id != ticket.event.org_id or valet.role != Role.VALET or not valet.enabled:
        raise DomainError("receiver_unavailable")
    try:
        with transaction.atomic():
            lock_event(ticket.event_id)
            if not shifts.on_duty(valet, ticket.event) or shifts.holds_registration(valet):
                raise DomainError("receiver_unavailable")
            ticket = _lock_ticket(ticket)
            if not _waiting(ticket):
                raise DomainError("invalid_state")
            task = Task.objects.create(event=ticket.event, ticket=ticket, type=Task.Type.INTAKE,
                                       status=Task.Status.OFFERED, assignee=valet, reserved_at=now,
                                       hard_deadline=now + timedelta(seconds=timings(ticket.event)["hard_limit_s"]))
            _audit("ticket.offer_parking", actor, ticket, channel="console", valet=valet.id, task_id=task.id)
    except IntegrityError as exc:
        from ops.services.dispatch import _violated

        raise DomainError("receiver_unavailable" if _violated(exc) == "one_live_intake_per_staff"
                          else "invalid_state") from exc
    return task


def _locked_parking_offer(staff, task_id: int) -> Task | None:
    ticket_id = Task.objects.filter(pk=task_id, type=Task.Type.INTAKE).values_list("ticket_id", flat=True).first()
    if ticket_id is None:
        return None
    Ticket.objects.select_for_update(no_key=True).get(pk=ticket_id)  # canonical order: ticket → task
    task = Task.objects.select_for_update(no_key=True).get(pk=task_id)
    return task if task.assignee_id == staff.id else None


def accept_parking_offer(staff, task_id: int, now=None) -> str:
    """The valet accepts the supervisor's offer: the car becomes their registration job.
    Returns accepted | duplicate | stale."""
    now = now or timezone.now()
    with transaction.atomic():
        task = _locked_parking_offer(staff, task_id)
        if task is None:
            return "stale"
        if task.status == Task.Status.ACCEPTED:
            return "duplicate"
        if (task.status != Task.Status.OFFERED or (task.hard_deadline and now > task.hard_deadline)
                or shifts.open_shift_for(staff, task.event) is None or not staff.enabled):
            return "stale"
        task.status = Task.Status.ACCEPTED
        task.accepted_at = now
        task.save(update_fields=["status", "accepted_at"])
        _audit("ticket.offer_parking_accepted", staff, task.ticket, task_id=task.id)
    return "accepted"


def _release_parking_offer(task, now, reason: str) -> None:
    task.status = Task.Status.RELEASED
    task.released_at = now
    task.release_reason = reason
    task.save(update_fields=["status", "released_at", "release_reason"])
    shifts.on_task_released(task.assignee, now)
    _audit(f"ticket.offer_parking_{reason}", task.assignee, task.ticket, task_id=task.id)


def decline_parking_offer(staff, task_id: int, now=None) -> str:
    """declined | stale. The car returns to the waiting list."""
    now = now or timezone.now()
    with transaction.atomic():
        task = _locked_parking_offer(staff, task_id)
        if task is None or task.status != Task.Status.OFFERED:
            return "stale"
        _release_parking_offer(task, now, "declined")
    return "declined"


def expire_parking_offers(now=None) -> int:
    """Worker: an offer nobody answered within the hard limit returns the car to the waiting list."""
    now = now or timezone.now()
    expired = 0
    for task_id in Task.objects.filter(type=Task.Type.INTAKE, status=Task.Status.OFFERED,
                                       hard_deadline__lte=now).values_list("id", flat=True):
        with transaction.atomic():
            ticket_id = Task.objects.get(pk=task_id).ticket_id
            Ticket.objects.select_for_update(no_key=True).get(pk=ticket_id)
            task = Task.objects.select_for_update(no_key=True).get(pk=task_id)
            if task.status == Task.Status.OFFERED and task.hard_deadline <= now:
                _release_parking_offer(task, now, "expired")
                expired += 1
    return expired


def park(valet, ticket, zone_code: str, detail: str, hook_number: int, now=None, *, floor: str = "", note: str = "",
         pin=None) -> Ticket:
    """Staff app, stage 3: the place (zone, spot, floor, description, optional confirmed pin) and the key hook,
    recorded together on arrival. A refused hook changes nothing."""
    now = now or timezone.now()
    with transaction.atomic():
        record_location(valet, ticket, zone_code, detail, now=now, floor=floor, note=note, pin=pin)
        return complete_parking(valet, ticket, hook_number, now=now)


def confirm_guest_receipt(actor, ticket, received: bool, now=None) -> Ticket:
    """Only an explicit staff answer sets CONFIRMED_IN_PERSON (ADR-0005 C3)."""
    now = now or timezone.now()
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        if not has_role(actor, Role.SUPERVISOR):
            _require_owner(actor, ticket)
        elif not can_access_event(actor, ticket.event):
            raise DomainError("forbidden")
        binding = ticket.bindings.filter(revoked_at__isnull=True).first()
        if binding is None:
            raise DomainError("no_contact")
        binding.receipt_confirmed = received
        binding.receipt_answered_by = actor
        binding.receipt_answered_at = now
        binding.save(update_fields=["receipt_confirmed", "receipt_answered_by", "receipt_answered_at"])
        ticket.contact_state = Ticket.Contact.CONFIRMED_IN_PERSON if received else Ticket.Contact.UNCONFIRMED
        _bump(ticket, "contact_state")
        if not received:
            raise_alert(ticket.event, "guest_contact_unconfirmed", ticket=ticket,
                        dedupe_key=f"contact:{ticket.id}:{binding.revision}:{int(now.timestamp())}")
        _audit("guest.receipt", actor, ticket, received=received)
    return ticket


def record_vehicle(valet, ticket, text: str, now=None) -> Ticket:
    text = (text or "").strip()
    if len(text) < 2:
        raise DomainError("vehicle_unidentified")
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        _require_owner(valet, ticket)
        match = _PLATE.match(text)
        ticket.vehicle_raw = text[:500]
        ticket.vehicle_plate = re.sub(r"\s+", " ", match.group(1)).upper()[:40] if match else ""
        ticket.plate_key = search_key(ticket.vehicle_plate)[:40]  # free text (retired channel): kind stays unknown
        ticket.vehicle_description = (match.group(2) if match else text).strip()[:200]
        _bump(ticket, "vehicle_raw", "vehicle_plate", "plate_key", "vehicle_description")
        _audit("ticket.vehicle", valet, ticket)
    return ticket


def attach_intake_media(valet, ticket, data: bytes, content_type: str, provider_media_id: str = "",
                        now=None) -> Media:
    now = now or timezone.now()
    ticket = Ticket.objects.get(pk=ticket.pk)
    _require_owner(valet, ticket)
    if ticket.parking_started_at is not None:
        raise DomainError("photos_after_parking")
    key, digest = store_private(data, content_type, f"intake/{ticket.event_id}/{ticket.id}")
    media = Media.objects.create(ticket=ticket, kind=Media.Kind.INTAKE, storage_key=key, sha256=digest,
                                 content_type=content_type, size=len(data), uploaded_by=valet, received_at=now,
                                 provider_media_id=provider_media_id[:128])
    _audit("ticket.photo", valet, ticket, media_id=media.id)
    return media


def intake_photo_count(ticket) -> int:
    return Media.objects.filter(ticket=ticket, kind=Media.Kind.INTAKE, deleted_at__isnull=True).count()


def except_intake_requirement(actor, ticket, kind: str, reason: str) -> Ticket:
    if not has_role(actor, Role.SUPERVISOR) or not can_access_event(actor, ticket.event):
        raise DomainError("forbidden")
    if kind not in {"photos", "vehicle"} or not reason.strip():
        raise DomainError("reason_required")
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        field = "photos_exception_reason" if kind == "photos" else "vehicle_exception_reason"
        setattr(ticket, field, reason.strip()[:200])
        _bump(ticket, field)
        _audit(f"ticket.exception.{kind}", actor, ticket, channel="console", reason=reason.strip()[:200])
    return ticket


def start_parking(valet, ticket, now=None) -> Ticket:
    """Recorded before the car moves; from here the ticket cannot be cancelled (ADR-0005 C4)."""
    now = now or timezone.now()
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        _require_owner(valet, ticket)
        if ticket.parking_started_at is not None:
            return ticket
        if not ticket.bindings.filter(revoked_at__isnull=True).exists() and \
                ticket.contact_state != Ticket.Contact.ASSISTED_FALLBACK:
            raise DomainError("no_contact")
        if not (ticket.vehicle_plate or ticket.vehicle_description or ticket.vehicle_exception_reason):
            raise DomainError("vehicle_unidentified")
        if intake_photo_count(ticket) < REQUIRED_PHOTOS and not ticket.photos_exception_reason:
            raise DomainError("photos_incomplete")
        ticket.parking_started_at = now
        _bump(ticket, "parking_started_at")
        _audit("ticket.parking_started", valet, ticket)
    return ticket


def record_location(valet, ticket, zone_code: str, detail: str, now=None, *, floor: str = "", note: str = "",
                    pin=None) -> Ticket:
    from ops.services.location import PLACE_FIELDS, apply_place

    now = now or timezone.now()
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        _require_owner(valet, ticket)
        if ticket.parking_started_at is None:
            raise DomainError("parking_not_started")
        zone = places.zone_for(ticket.event, zone_code)
        if zone is None:
            raise DomainError("zone_invalid")
        apply_place(ticket, zone=zone, spot=detail, floor=floor, note=note, pin=pin, now=now)
        _bump(ticket, *PLACE_FIELDS)
        _audit("ticket.location", valet, ticket, zone=zone.code, pin=pin.source if pin else None)
    return ticket


def default_key_station(ticket) -> KeyStation:
    station = KeyStation.objects.filter(venue_id=ticket.event.venue_id).order_by("id").first()
    if station is None:
        raise DomainError("no_key_station")
    return station


def key_tag(ticket, number) -> int:
    """The key hangs on the hook of its tag's number (ADR-0026): the valet types the number on the key tag, and it
    must be this ticket's number. A wrong tag is refused before anything is saved."""
    try:
        typed = int(number)
    except (TypeError, ValueError):
        raise DomainError("tag_mismatch") from None
    if typed != ticket.display_number:
        raise DomainError("tag_mismatch")
    return typed


def complete_parking(valet, ticket, hook_number: int, key_station=None, now=None) -> Ticket:
    now = now or timezone.now()
    try:
        with transaction.atomic():
            ticket = _lock_ticket(ticket)
            task = _require_owner(valet, ticket)
            if ticket.parking_started_at is None or ticket.location_zone_id is None:
                raise DomainError("location_required")
            station = key_station or default_key_station(ticket)
            hook_number = key_tag(ticket, hook_number)
            KeyOccupancy.objects.create(key_station=station, hook_number=hook_number, ticket=ticket,
                                        occupied_at=now, occupied_by=valet)
            ticket.state = Ticket.State.PARKED
            ticket.parked_at = now
            ticket.parked_by = valet
            _bump(ticket, "state", "parked_at", "parked_by")
            task.status = Task.Status.COMPLETED
            task.completed_at = now
            task.save(update_fields=["status", "completed_at"])
            shifts.on_task_released(valet, now)
            waiting = list(RetrievalRequest.objects.filter(ticket=ticket,
                                                           state=RetrievalRequest.State.WAITING_FOR_PARKING))
            RetrievalRequest.objects.filter(pk__in=[r.pk for r in waiting]).update(
                state=RetrievalRequest.State.QUEUED, eligible_at=now)
            from ops.services.staff_whatsapp import alert_valets

            for req in waiting:  # the early request joins the open list now: the valets on shift are told (ADR-0028)
                alert_valets(req, now)
            binding = ticket.bindings.filter(revoked_at__isnull=True).first()
            if binding is not None:
                send_parked(ticket, binding, now)
            _audit("ticket.parked", valet, ticket, hook=int(hook_number), zone=ticket.location_zone.code)
    except IntegrityError as exc:
        holder = hook_holder(ticket.event, int(hook_number)) if str(hook_number).isdigit() else None
        if holder is not None and holder.ticket_id != ticket.id:
            raise DomainError("hook_occupied", ticket=f"#{holder.ticket.display_number:03d}",
                              project=holder.ticket.event.name) from exc
        raise DomainError("hook_occupied") from exc
    return ticket


def transfer_intake(actor, ticket, to_staff, reason: str, now=None) -> CustodyTransfer:
    """Explicit intake handoff so `parked_by` and retrieval priority follow the person who parks."""
    now = now or timezone.now()
    if not has_role(actor, Role.SUPERVISOR) or not can_access_event(actor, ticket.event):
        raise DomainError("forbidden")
    if not reason.strip():
        raise DomainError("reason_required")
    # A registration needs a receiver on duty who is not already registering; a car to bring back does not count
    # (ADR-0014). In the retired WhatsApp flow any live task counts.
    if not shifts.on_duty(to_staff, ticket.event) or shifts.holds_registration(to_staff):
        raise DomainError("receiver_unavailable")
    try:
        with transaction.atomic():
            # The dispatcher's per-event lock, then the receiver checks again: in the retired flow an automatic offer
            # to the same valet cannot slip in between (code review, 19 Nov).
            lock_event(ticket.event_id)
            if not shifts.on_duty(to_staff, ticket.event) or shifts.holds_registration(to_staff):
                raise DomainError("receiver_unavailable")
            ticket = _lock_ticket(ticket)
            task = owned_intake_task(ticket)  # an offered or waiting car is offered again, not handed over
            if task is None or ticket.state != Ticket.State.RECEIVED:
                raise DomainError("invalid_state")
            previous = task.assignee
            task.status = Task.Status.RELEASED
            task.released_at = now
            task.release_reason = "intake_transferred"
            task.save(update_fields=["status", "released_at", "release_reason"])
            Task.objects.create(event=ticket.event, ticket=ticket, type=Task.Type.INTAKE, status=Task.Status.ACCEPTED,
                                assignee=to_staff, reserved_at=now, accepted_at=now)
            shifts.on_task_released(previous, now)
            transfer = CustodyTransfer.objects.create(
                ticket=ticket, task=task, kind=CustodyTransfer.Kind.INTAKE_HANDOFF, from_staff=previous,
                to_staff=to_staff, vehicle_location="intake area", key_location=f"with {previous.full_name}",
                reason=reason.strip()[:200], initiated_by=actor)
            _audit("ticket.intake_transfer", actor, ticket, channel="console", to=to_staff.id, frm=previous.id)
            from messaging import notify

            notify.intake_transferred(transfer)
    except IntegrityError as exc:
        raise DomainError("receiver_unavailable") from exc
    return transfer


def acknowledge_intake_transfer(staff, transfer, now=None) -> CustodyTransfer:
    now = now or timezone.now()
    with transaction.atomic():
        transfer = CustodyTransfer.objects.select_for_update(no_key=True).get(pk=transfer.pk)
        if transfer.to_staff_id != staff.id:
            raise DomainError("forbidden")
        if transfer.acknowledged_at is None:
            transfer.acknowledged_at = now
            transfer.acknowledged_by = staff
            transfer.save(update_fields=["acknowledged_at", "acknowledged_by"])
            _audit("custody.acknowledged", staff, transfer.ticket, transfer=transfer.id)
    return transfer


def cancel_ticket(actor, ticket, reason: str, *, guest_has_vehicle_and_keys: bool, now=None) -> Ticket:
    """Abandoned intake only, before parking starts, with the guest-has-car-and-keys confirmation."""
    now = now or timezone.now()
    if not guest_has_vehicle_and_keys:
        raise DomainError("confirmation_required")
    if not reason.strip():
        raise DomainError("reason_required")
    with transaction.atomic():
        ticket = _lock_ticket(ticket)
        is_supervisor = has_role(actor, Role.SUPERVISOR) and can_access_event(actor, ticket.event)
        if not is_supervisor:
            # The registering valet may start over until Start parking, even after the ticket was sent (ADR-0014):
            # the customer still has the car and keys, which the valet confirms.
            task = owned_intake_task(ticket)
            if task is None or task.assignee_id != actor.id:
                raise DomainError("forbidden")
        if ticket.parking_started_at is not None:
            raise DomainError("parking_started")
        if ticket.state != Ticket.State.RECEIVED:
            raise DomainError("not_cancellable")
        RetrievalRequest.objects.filter(
            ticket=ticket, state__in=["WAITING_FOR_PARKING", "QUEUED", "OFFERED", "ACCEPTED"]
        ).update(state=RetrievalRequest.State.WITHDRAWN, withdrawn_at=now, withdrawn_by=actor,
                 withdraw_reason="ticket_cancelled")
        task = intake_task(ticket)
        if task is not None:
            task.status = Task.Status.CANCELLED
            task.released_at = now
            task.release_reason = "ticket_cancelled"
            task.save(update_fields=["status", "released_at", "release_reason"])
            shifts.on_task_released(task.assignee, now)
        tokens.revoke(ticket=ticket, now=now)
        ticket.codes.filter(consumed_at__isnull=True, revoked_at__isnull=True).update(revoked_at=now)
        ticket.state = Ticket.State.CANCELLED
        ticket.cancelled_at = now
        ticket.cancelled_by = actor
        ticket.cancel_reason = reason.strip()[:200]
        _bump(ticket, "state", "cancelled_at", "cancelled_by", "cancel_reason")
        binding = ticket.bindings.filter(revoked_at__isnull=True).first()
        if binding is not None:
            outbox.enqueue("guest.cancelled", binding=binding, ticket=ticket, template="guest.cancelled",
                           params={"ticket": f"#{ticket.display_number:03d}"},
                           dedupe_key=f"guest.cancelled:{ticket.id}", now=now)
        if task is not None and task.assignee_id != actor.id:
            outbox.enqueue("valet.cancelled", staff=task.assignee, ticket=ticket, template="valet.cancelled",
                           params={"ticket": f"#{ticket.display_number:03d}"},
                           dedupe_key=f"valet.cancelled:{ticket.id}", now=now)
        _audit("ticket.cancel", actor, ticket, channel="console" if is_supervisor else staff_channel(),
               reason=ticket.cancel_reason, guest_has_vehicle_and_keys=True)
    return ticket


def media_limits() -> tuple[int, set]:
    return settings.MEDIA_MAX_BYTES, settings.MEDIA_ALLOWED_TYPES
