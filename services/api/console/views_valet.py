"""The valet app's API (ADR-0011). Every command calls the same ops.services function the WhatsApp conversation
called; these views only authenticate the valet, find their own task or ticket, and translate outcomes.

A valet reaches nothing here that is not theirs: tickets and tasks are looked up through their own live task, and
anything else is 404. Commands need an Idempotency-Key, so a double tap or a retry after a lost reply never
repeats an action."""

from django.conf import settings
from django.db import transaction
from django.http import Http404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.views import APIView

from console import serializers as s
from console import valet as read
from console.common import IsSignedInStaff, IsValet, actor_of, domain_response, idempotent_post, out, validated
from console.views import IDEMPOTENCY, REFUSALS, command_schema
from core.errors import DomainError
from ops.models import LIVE_TASK_STATUSES, CustodyTransfer, RetrievalRequest, Task, Ticket
from ops.services import custody, dispatch, handover, intake, relocation, retrieval, shifts


def _own_ticket(staff, ticket_id) -> Ticket:
    """The ticket of this valet's own live task — never another valet's, never a finished one."""
    task = Task.objects.filter(assignee=staff, ticket_id=ticket_id, status__in=LIVE_TASK_STATUSES).first()
    if task is None:
        raise Http404
    return Ticket.objects.select_related("event").get(pk=ticket_id)


def _own_intake(staff, ticket_id) -> Ticket:
    """The ticket this valet is registering right now (their accepted INTAKE task; an offer is not theirs yet,
    ADR-0031); anything else is 404."""
    if not Task.objects.filter(assignee=staff, ticket_id=ticket_id, type=Task.Type.INTAKE,
                               status=Task.Status.ACCEPTED).exists():
        raise Http404
    return Ticket.objects.select_related("event").get(pk=ticket_id)


def _own_task(staff, task_id) -> Task:
    """Finished tasks stay reachable so a repeated tap gets a calm answer instead of 'not found'."""
    task = Task.objects.filter(pk=task_id, assignee=staff).select_related("ticket", "event").first()
    if task is None:
        raise Http404
    return task


def place_from(data) -> dict:
    """Floor, description and the optional confirmed pin from a park or move request (ADR-0013)."""
    from ops.services.location import pin_from

    pin = pin_from(data.get("lat"), data.get("lng"), data.get("location_source") or "", data.get("accuracy_m"),
                   data.get("location_device_at"))
    return {"floor": data.get("floor", ""), "note": data.get("note", ""), "pin": pin}


def vehicle_from(data, *, car_required: bool = True) -> intake.VehicleEntry:
    """The plate and the car. In the valet app the make, model and colour come from the catalogue and a make is
    required (ADR-0015); the supervisor's relayed registration may still describe the car in words."""
    from ops.services import vehicles

    picked = any(data.get(k) for k in ("make_id", "make_other", "model_id", "model_other", "colour"))
    car = (vehicles.resolve(make_id=data.get("make_id"), make_other=data.get("make_other", ""),
                            model_id=data.get("model_id"), model_other=data.get("model_other", ""),
                            colour=data.get("colour", ""), lang=data.get("display_language", "ar"))
           if car_required or picked else None)
    return intake.vehicle_entry(data["plate_kind"], letters=data.get("plate_letters", ""),
                                digits=data.get("plate_digits", ""), text=data.get("plate_text", ""),
                                description=data.get("vehicle_description", ""),
                                missing_reason=data.get("plate_missing_reason", ""), car=car)


@extend_schema(responses={200: s.VehicleCatalogue})
@api_view(["GET"])
@permission_classes([IsSignedInStaff])
def vehicle_catalogue(request):
    """Makes (Arabic where verified), their models and the colours (ADR-0015). The same for every operation."""
    from ops.services import vehicles

    response = out(s.VehicleCatalogue, vehicles.catalogue())
    response["Cache-Control"] = "private, max-age=3600"
    return response


def _settle(outcome: str, ok: tuple[str, ...], refusals: dict | None = None) -> dict:
    """Outcomes that changed (or already had changed) the state succeed; anything else is a refusal the app shows."""
    if outcome in ok:
        return {"outcome": outcome}
    raise DomainError((refusals or {}).get(outcome, outcome))


@extend_schema(responses={200: s.ValetWork})
@api_view(["GET"])
@permission_classes([IsValet])
def work(request):
    """Polled by the app. A read only: it never changes anything, including an offer's deadline (ADR-0012)."""
    staff = actor_of(request)
    return out(s.ValetWork, read.work(staff, timezone.now()))


@extend_schema(responses={200: s.MapsConfig})
@api_view(["GET"])
@permission_classes([IsSignedInStaff])
def maps_config(request):
    """The browser key and Map ID for the parking map, served at run time so no key is built into the app. Empty
    when unconfigured: the app then labels the map as not configured and keeps the structured location (ADR-0013)."""
    key, map_id = settings.GOOGLE_MAPS_BROWSER_KEY, settings.GOOGLE_MAPS_MAP_ID
    return out(s.MapsConfig, {"configured": bool(key), "api_key": key, "map_id": map_id})


class ValetCommand(APIView):
    permission_classes = [IsValet]


class OfferShown(ValetCommand):
    """The app acknowledges that a retrieval offer is on screen; that starts its response window, once (ADR-0012).
    Repeating it (a refresh, another tab, a retry after a lost reply) never moves the deadline."""

    @command_schema(None, s.OfferShownResponse)
    @idempotent_post
    @domain_response
    def post(self, request, task_id):
        staff = actor_of(request)
        task = _own_task(staff, task_id)
        outcome = dispatch.offer_seen(staff, task.id, timezone.now())
        if outcome == "stale":
            raise DomainError("stale")
        task.refresh_from_db()
        return out(s.OfferShownResponse, {"outcome": outcome, "deadline": min(task.offer_deadline,
                                                                              task.hard_deadline)})


class Availability(ValetCommand):
    @command_schema(s.AvailabilityRequest, s.AvailabilityResponse)
    @idempotent_post
    @domain_response
    def post(self, request):
        staff = actor_of(request)
        result = shifts.set_availability(staff, validated(s.AvailabilityRequest, request.data)["available"])
        if result == "no_shift":
            raise DomainError("not_on_shift")
        return out(s.AvailabilityResponse, {"availability": result})


class CheckIn(ValetCommand):
    """The valet enters a project of their team (ADR-0030)."""

    @command_schema(s.CheckInRequest, s.CheckInResponse)
    @idempotent_post
    @domain_response
    def post(self, request):
        from ops.models import Event

        staff = actor_of(request)
        event_id = validated(s.CheckInRequest, request.data)["event_id"]
        event = Event.objects.filter(pk=event_id, org_id=staff.org_id).first()
        if event is None:
            raise DomainError("not_on_project_team")
        shift = shifts.check_in(staff, event)
        return out(s.CheckInResponse, {"shift_id": shift.id, "event_id": event.id})


class CheckOut(ValetCommand):
    """The valet leaves their project; refused while they hold a car (ADR-0030)."""

    @command_schema(None, s.CheckOutResponse)
    @idempotent_post
    @domain_response
    def post(self, request):
        return out(s.CheckOutResponse, {"left": shifts.check_out(actor_of(request)) is not None})


class Intake(ValetCommand):
    @command_schema(s.ValetIntakeRequest, s.ValetIntakeResponse)
    @idempotent_post
    @domain_response
    def post(self, request):
        staff = actor_of(request)
        data = validated(s.ValetIntakeRequest, request.data)
        ticket = intake.register_with_guest(staff, data["guest_phone"], vehicle_from(data), data.get("language", "ar"),
                                            region=data.get("guest_region") or "SA",
                                            confirm_duplicate=data.get("confirm_duplicate", False),
                                            card_number=data["card_number"])
        return out(s.ValetIntakeResponse, {"id": ticket.id, "ticket": f"#{ticket.display_number:03d}"})


class CorrectVehicle(ValetCommand):
    """The registering valet corrects the plate or description until parking is recorded (ADR-0014)."""

    @command_schema(s.ValetVehicleRequest, s.ValetVehicleResponse)
    @idempotent_post
    @domain_response
    def post(self, request, ticket_id):
        staff = actor_of(request)
        data = validated(s.ValetVehicleRequest, request.data)
        ticket = intake.correct_vehicle(staff, _own_intake(staff, ticket_id), vehicle_from(data),
                                        confirm_duplicate=data.get("confirm_duplicate", False))
        vehicle = " ".join(p for p in (ticket.vehicle_plate, ticket.vehicle_description) if p) or "—"
        return out(s.ValetVehicleResponse, {"id": ticket.id, "vehicle": vehicle})


class CorrectPhone(ValetCommand):
    """The registering valet corrects the customer's number or message language before Start parking. The old
    ticket link stops working and a new ticket is sent, exactly as a supervisor's correction (ADR-0014)."""

    @command_schema(s.ValetPhoneRequest, s.CorrectPhoneResponse)
    @idempotent_post
    @domain_response
    def post(self, request, ticket_id):
        staff = actor_of(request)
        data = validated(s.ValetPhoneRequest, request.data)
        binding = retrieval.correct_phone_while_registering(staff, _own_intake(staff, ticket_id), data["guest_phone"],
                                                            region=data["guest_region"],
                                                            language=data.get("language"))
        return out(s.CorrectPhoneResponse, {"masked": binding.phone_masked, "revision": binding.revision})


class StartOver(ValetCommand):
    """Cancels the registration before Start parking so the valet can begin again (ADR-0014). The customer is told
    the ticket was cancelled; the valet confirms the customer has the car and keys."""

    @command_schema(s.StartOverRequest, s.TicketStateResponse)
    @idempotent_post
    @domain_response
    def post(self, request, ticket_id):
        staff = actor_of(request)
        data = validated(s.StartOverRequest, request.data)
        ticket = intake.cancel_ticket(staff, _own_intake(staff, ticket_id), data["reason"],
                                      guest_has_vehicle_and_keys=data["guest_has_vehicle_and_keys"])
        return out(s.TicketStateResponse, {"id": ticket.id, "state": ticket.state})


class Photo(ValetCommand):
    """Multipart upload straight from the phone's camera; nothing passes through WhatsApp."""

    parser_classes = [MultiPartParser]

    @extend_schema(request={"multipart/form-data": s.ValetPhotoRequest},
                   responses={200: s.PhotoCountResponse, **REFUSALS}, parameters=[IDEMPOTENCY])
    @idempotent_post
    @domain_response
    def post(self, request, ticket_id):
        staff = actor_of(request)
        ticket = _own_ticket(staff, ticket_id)
        upload = validated(s.ValetPhotoRequest, request.data)["photo"]
        if upload.size > settings.MEDIA_MAX_BYTES:  # refuse before reading the file into memory
            raise DomainError("media_too_large")
        intake.attach_intake_media(staff, ticket, upload.read(settings.MEDIA_MAX_BYTES + 1), upload.content_type or "")
        return out(s.PhotoCountResponse, {"count": intake.intake_photo_count(ticket),
                                          "required": intake.REQUIRED_PHOTOS})


class StartParking(ValetCommand):
    @command_schema(None, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, ticket_id):
        staff = actor_of(request)
        intake.start_parking(staff, _own_ticket(staff, ticket_id))
        return out(s.OkResponse, {"ok": True})


class Park(ValetCommand):
    @command_schema(s.ParkRequest, s.TicketStateResponse)
    @idempotent_post
    @domain_response
    def post(self, request, ticket_id):
        staff = actor_of(request)
        data = validated(s.ParkRequest, request.data)
        ticket = intake.park(staff, _own_ticket(staff, ticket_id), data["zone_code"], data.get("detail", ""),
                             data["hook_number"], **place_from(data))
        return out(s.TicketStateResponse, {"id": ticket.id, "state": ticket.state})


class Accept(ValetCommand):
    @command_schema(None, s.OutcomeResponse)
    @idempotent_post
    @domain_response
    def post(self, request, task_id):
        staff = actor_of(request)
        task = _own_task(staff, task_id)
        accept = {Task.Type.RELOCATION: relocation.accept_move,
                  Task.Type.INTAKE: intake.accept_parking_offer}.get(task.type, dispatch.accept_offer)
        return out(s.OutcomeResponse, _settle(accept(staff, task.id), ("accepted", "duplicate")))


class Decline(ValetCommand):
    @command_schema(None, s.OutcomeResponse)
    @idempotent_post
    @domain_response
    def post(self, request, task_id):
        staff = actor_of(request)
        task = _own_task(staff, task_id)
        decline = {Task.Type.RELOCATION: relocation.decline_move,
                   Task.Type.INTAKE: intake.decline_parking_offer}.get(task.type, dispatch.decline_offer)
        return out(s.OutcomeResponse, _settle(decline(staff, task.id), ("declined",)))


class TakeRequest(ValetCommand):
    """Take a waiting request from the open list; the first valet to take it gets it (ADR-0014). Only requests of the
    valet's own operation exist here; anything else is 404."""

    @command_schema(None, s.OutcomeResponse)
    @idempotent_post
    @domain_response
    def post(self, request, request_id):
        staff = actor_of(request)
        shift = shifts.open_shift_for(staff)
        if shift is None or not RetrievalRequest.objects.filter(pk=request_id, event_id=shift.event_id).exists():
            raise Http404
        return out(s.OutcomeResponse, _settle(dispatch.take_request(staff, request_id), ("taken", "duplicate"),
                                              {"gone": "request_taken"}))


class TakeWaiting(ValetCommand):
    """Take a car the supervisor took in (ADR-0031); the first valet to take it gets it. Only cars of the valet's own
    project exist here; anything else is 404."""

    @command_schema(None, s.OutcomeResponse)
    @idempotent_post
    @domain_response
    def post(self, request, ticket_id):
        staff = actor_of(request)
        shift = shifts.open_shift_for(staff)
        if shift is None or not Ticket.objects.filter(pk=ticket_id, event_id=shift.event_id).exists():
            raise Http404
        return out(s.OutcomeResponse, _settle(intake.take_waiting(staff, ticket_id), ("taken", "duplicate"),
                                              {"gone": "car_taken"}))


class Ready(ValetCommand):
    @command_schema(None, s.OutcomeResponse)
    @idempotent_post
    @domain_response
    def post(self, request, task_id):
        staff = actor_of(request)
        task = _own_task(staff, task_id)
        return out(s.OutcomeResponse, _settle(handover.mark_ready_by(staff, task.id), ("ready", "duplicate")))


class Deliver(ValetCommand):
    @command_schema(None, s.OutcomeResponse)
    @idempotent_post
    @domain_response
    def post(self, request, task_id):
        staff = actor_of(request)
        task = _own_task(staff, task_id)
        return out(s.OutcomeResponse, _settle(handover.deliver(staff, task.id), ("delivered", "duplicate"),
                                              {"blocked": "handover_blocked"}))


class CustodyAck(ValetCommand):
    @command_schema(None, s.OkResponse)
    @idempotent_post
    @domain_response
    def post(self, request, task_id):
        staff = actor_of(request)
        task = _own_task(staff, task_id)
        kind = (CustodyTransfer.Kind.INTAKE_HANDOFF if task.type == Task.Type.INTAKE
                else CustodyTransfer.Kind.RETRIEVAL_TRANSFER)
        transfer = (CustodyTransfer.objects.filter(ticket_id=task.ticket_id, kind=kind, to_staff=staff)
                    .order_by("-id").first())
        if transfer is None:
            raise DomainError("stale")
        if kind == CustodyTransfer.Kind.INTAKE_HANDOFF:
            intake.acknowledge_intake_transfer(staff, transfer)
        else:
            custody.acknowledge_custody(staff, transfer)
        return out(s.OkResponse, {"ok": True})


class Moved(ValetCommand):
    @command_schema(s.ParkRequest, s.TicketStateResponse)
    @idempotent_post
    @domain_response
    def post(self, request, task_id):
        staff = actor_of(request)
        task = _own_task(staff, task_id)
        if task.type != Task.Type.RELOCATION:
            raise DomainError("invalid_state")
        data = validated(s.ParkRequest, request.data)
        with transaction.atomic():
            ticket = relocation.complete_relocation(staff, task, zone_code=data["zone_code"],
                                                    detail=data.get("detail", ""), hook_number=data["hook_number"],
                                                    **place_from(data))
        return out(s.TicketStateResponse, {"id": ticket.id, "state": ticket.state})
