"""Requests from the WhatsApp front desk (ADR-0020): bookings (admins), phone-died car help and customer-service
conversations (supervisors and admins). Numbers are masked; the full one is opened on request and audited."""

from urllib.parse import quote

from django.conf import settings
from django.db.models import Case, F, OuterRef, Q, Subquery, When
from django.http import Http404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from console import serializers as s
from console.common import (
    InvalidInput,
    IsConsoleStaff,
    actor_of,
    domain_response,
    events_for,
    idempotent_post,
    out,
    validated,
)
from console.views import REFUSALS, command_schema
from core.crypto import decrypt_text
from core.errors import DomainError
from ops.models import BookingRequest, CarHelpRequest, Role, SupportMessage, SupportThread, Ticket, Venue
from ops.permissions import has_role, require
from ops.services import frontdesk
from ops.services.localtime import parse_local_at

READ_REFUSALS = {403: s.ErrorResponse, 404: OpenApiResponse(description="Not found or out of scope")}
READY_TEXT = "مرحبًا سلّمهم"


class Command(APIView):
    permission_classes = [IsConsoleStaff]


def _masked(phone_enc: str) -> str:
    phone = decrypt_text(phone_enc)
    return f"{phone[:4]}••••{phone[-3:]}" if len(phone) > 7 else "•••"


def _supervisor(request):
    actor = actor_of(request)
    require(actor, Role.SUPERVISOR)
    return actor


def _admin(request):
    actor = actor_of(request)
    require(actor, Role.ADMIN)
    return actor


def _car_help_scope(actor):
    """Admins: every request. Supervisors: requests for the projects they are on (or that project's place)."""
    rows = CarHelpRequest.objects.filter(org_id=actor.org_id)
    if has_role(actor, Role.ADMIN):
        return rows
    # Unmatched requests go to every supervisor: nobody knows yet whose project it is (review fix, ADR-0020).
    return rows.filter(Q(ticket__event__in=events_for(actor)) | Q(ticket__isnull=True)).distinct()


def _get(qs, pk):
    row = qs.filter(pk=pk).first()
    if row is None:
        raise Http404
    return row


# --- summary and entry -----------------------------------------------------------------------------------------------

class Summary(Command):
    @extend_schema(responses={200: s.RequestsSummary, **READ_REFUSALS})
    @domain_response
    def get(self, request):
        actor = _supervisor(request)
        bookings = (BookingRequest.objects.filter(org_id=actor.org_id, status="NEW").count()
                    if has_role(actor, Role.ADMIN) else 0)
        open_threads = _with_last(SupportThread.objects.filter(org_id=actor.org_id, status="OPEN"))
        return out(s.RequestsSummary, {
            "bookings_new": bookings,
            "car_help_new": _car_help_scope(actor).filter(status="NEW").count(),
            "conversations_open": open_threads.count(),
            "conversations_waiting": open_threads.filter(last_source=SupportMessage.Source.CUSTOMER).count()})


def front_desk_entry() -> dict:
    """The public number, its ready-message link and the link's QR code (all public by design)."""
    number = settings.WHATSAPP_DISPLAY_NUMBER
    link = f"https://wa.me/{number.lstrip('+')}?text={quote(READY_TEXT)}" if number else ""
    qr = ""
    if link:
        import segno

        qr = segno.make(link, error="m").svg_data_uri(scale=8, border=2)
    return {"number": number, "text": READY_TEXT, "link": link, "qr_svg_data_uri": qr}


class FrontDesk(Command):
    """The ready-message link and its QR code, to print or share (ADR-0020)."""

    @extend_schema(responses={200: s.FrontDeskEntry, **READ_REFUSALS})
    @domain_response
    def get(self, request):
        _admin(request)
        return out(s.FrontDeskEntry, front_desk_entry())


class PublicContact(APIView):
    """The customer page's WhatsApp button (ADR-0021): the same public number, link and QR as the front desk, readable
    without signing in. Nothing else is exposed here."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(responses={200: s.FrontDeskEntry}, auth=[])
    def get(self, request):
        return out(s.FrontDeskEntry, front_desk_entry())


WEB_BOOKINGS_PER_WINDOW = 5  # per address (IPv6 /64) in console.auth_flow.WINDOW; the number's own daily limit too


class PublicBooking(APIView):
    """The customer page's booking form (ADR-0029): another way in beside WhatsApp, recorded as
    the same booking request. Unauthenticated, so it is limited per address and per number, and it sends nothing:
    the team contacts the number, which nobody has confirmed."""

    authentication_classes: list = []
    permission_classes = [AllowAny]

    @extend_schema(request=s.PublicBookingRequest, auth=[],
                   responses={200: s.PublicBookingReceived, 400: s.ErrorResponse,
                              409: OpenApiResponse(description="booking_limit: this number already sent enough today"),
                              429: OpenApiResponse(description="too_many_requests from this address")})
    @domain_response
    def post(self, request):
        from console.auth_flow import WINDOW, _reserve, client_ip, ip_bucket
        from core.crypto import keyed_hash
        from core.phone import PhoneInvalid, parse_phone
        from messaging.flows.front_desk import _today, clean_form

        if _reserve(keyed_hash(f"booking:{ip_bucket(client_ip(request))}", "login"),
                    timezone.now()) > WEB_BOOKINGS_PER_WINDOW:
            return Response({"code": "too_many_requests", "retry_after_minutes": int(WINDOW.total_seconds() // 60)},
                            status=429)
        data = validated(s.PublicBookingRequest, request.data)
        if data["website"]:
            raise InvalidInput({"website": ["must_be_empty"]})
        try:
            phone = parse_phone(data["phone"]).e164
        except PhoneInvalid as err:
            raise InvalidInput({"phone": [err.code]}) from err
        raw = {**data, "type": data["event_type"], "date": data["date"].isoformat()}
        answers, complete = clean_form(raw, today=_today())
        if not complete:  # a past or too-distant date, or a name or place that was only spaces
            raise InvalidInput({k: ["invalid"] for k in ("name", "place", "date") if not answers.get(k)})
        booking = frontdesk.record_booking(phone, data["language"], {**answers, "loc_text": ""},
                                           source=BookingRequest.Source.WEB)
        if booking is None:
            raise DomainError("booking_limit")
        return out(s.PublicBookingReceived, {"reference": booking.reference})


# --- bookings --------------------------------------------------------------------------------------------------------

def _location(r) -> dict | None:
    if r.latitude is None or r.longitude is None:
        return None
    return {"latitude": r.latitude, "longitude": r.longitude, "name": r.location_name, "address": r.location_address,
            "maps_url": f"https://www.google.com/maps?q={r.latitude},{r.longitude}"}


def _hhmm(value) -> str | None:
    return value.strftime("%H:%M") if value else None


def _booking(b) -> dict:
    return {"id": b.id, "reference": b.reference, "contact_name": b.contact_name, "event_type": b.event_type,
            "place_text": b.place_text,
            "date_text": b.date_text, "start_text": b.start_text, "end_text": b.end_text, "cars_range": b.cars_range,
            "event_date": b.event_date, "start_time": _hhmm(b.start_time), "end_time": _hhmm(b.end_time),
            "ends_next_day": b.ends_next_day, "location": _location(b),
            "location_text": b.location_name if b.latitude is None else "",
            "notes": b.notes, "status": b.status, "source": b.source, "phone_masked": _masked(b.phone_enc),
            "language": b.language,
            "event_id": b.event_id, "created_at": b.created_at}


class Bookings(Command):
    @extend_schema(responses={200: s.BookingRow(many=True), **READ_REFUSALS})
    @domain_response
    def get(self, request):
        actor = _admin(request)
        rows = BookingRequest.objects.filter(org_id=actor.org_id).order_by("-created_at")[:200]
        return out(s.BookingRow, [_booking(b) for b in rows])


class BookingStatus(Command):
    @command_schema(s.BookingStatusRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, booking_id):
        actor = _admin(request)
        booking = _get(BookingRequest.objects.filter(org_id=actor.org_id), booking_id)
        data = validated(s.BookingStatusRequest, request.data)
        frontdesk.set_booking_status(actor, booking, data["status"], notify_customer=data["notify_customer"])
        return out(s.IdResponse, {"id": booking.id})


class ConvertBooking(Command):
    @command_schema(s.ConvertBookingRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, booking_id):
        actor = _admin(request)
        booking = _get(BookingRequest.objects.filter(org_id=actor.org_id), booking_id)
        d = validated(s.ConvertBookingRequest, request.data)
        venue = _get(Venue.objects.filter(org_id=actor.org_id), d["venue_id"]) if d.get("venue_id") else None
        pin = d.get("new_place_location")
        new_place = None if venue else {"name": d.get("new_place_name", ""), "hooks": d.get("new_place_hooks"),
                                        "location": (pin["lat"], pin["lng"]) if pin else None}
        zone_of = venue or Venue(timezone="Asia/Riyadh")
        event = frontdesk.convert_booking(actor, booking, name=d["name"], venue=venue, new_place=new_place,
                                          starts_at=parse_local_at(zone_of, d["starts_at_local"]))
        return out(s.IdResponse, {"id": event.id})


# --- car help --------------------------------------------------------------------------------------------------------

def _car_help(r) -> dict:
    t = r.ticket
    return {"id": r.id, "reference": r.reference, "location": _location(r),
            "place": r.venue.name if r.venue_id else (r.place_text or r.location_name), "plate_text": r.plate_text,
            "original_phone_masked": _masked(r.original_phone_enc), "phone_masked": _masked(r.phone_enc),
            "status": r.status, "note": r.note, "created_at": r.created_at,
            "ticket": ({"id": t.id, "number": f"#{t.display_number:03d}", "plate": t.vehicle_plate,
                        "event_id": t.event_id, "event_name": t.event.name, "state": t.state} if t else None)}


class CarHelpList(Command):
    @extend_schema(responses={200: s.CarHelpRow(many=True), **READ_REFUSALS})
    @domain_response
    def get(self, request):
        actor = _supervisor(request)
        rows = (_car_help_scope(actor).select_related("venue", "ticket__event").order_by("-created_at")[:200])
        return out(s.CarHelpRow, [_car_help(r) for r in rows])


class CarHelpMove(Command):
    @command_schema(s.MoveTicketRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, request_id):
        actor = _supervisor(request)
        req = _get(_car_help_scope(actor), request_id)
        d = validated(s.MoveTicketRequest, request.data)
        ticket = (_get(Ticket.objects.filter(event__org_id=actor.org_id), d["ticket_id"]) if d.get("ticket_id")
                  else None)
        frontdesk.move_ticket(actor, req, d["reason"], ticket=ticket, identity_checked=d["identity_checked"])
        return out(s.IdResponse, {"id": req.id})


class CarHelpReject(Command):
    @command_schema(s.ReasonRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, request_id):
        actor = _supervisor(request)
        req = _get(_car_help_scope(actor), request_id)
        frontdesk.reject_car_help(actor, req, validated(s.ReasonRequest, request.data)["reason"])
        return out(s.IdResponse, {"id": req.id})


# --- conversations ---------------------------------------------------------------------------------------------------

def _with_last(threads):
    """Each conversation with its last message's text, time and sender, in the same query."""
    last = SupportMessage.objects.filter(thread=OuterRef("pk")).order_by("-id")
    return threads.annotate(last_text=Subquery(last.values("text")[:1]),
                            last_at=Subquery(last.values("created_at")[:1]),
                            last_source=Subquery(last.values("source")[:1]))


def _conversation(t, messages=None) -> dict:
    if messages is not None:
        last_text, last_at, last_source = ((messages[-1].text, messages[-1].created_at, messages[-1].source)
                                           if messages else ("", None, None))
    else:  # list rows carry the last message as annotations (one query for the whole list)
        last_text, last_at, last_source = t.last_text or "", t.last_at, t.last_source
    row = {"id": t.id, "phone_masked": _masked(t.phone_enc), "language": t.language, "status": t.status,
           "window_open": frontdesk.window_open(t), "last_text": last_text[:140],
           "last_at": last_at or t.last_inbound_at, "created_at": t.created_at,
           "rating": t.rating or None, "rating_note": t.rating_note,
           "awaiting_reply": t.status == "OPEN" and last_source == SupportMessage.Source.CUSTOMER}
    if messages is not None:
        row["messages"] = [{"id": m.id, "source": m.source, "text": m.text, "created_at": m.created_at,
                            "staff_name": m.staff.full_name if m.staff_id else None} for m in messages]
    return row


class Conversations(Command):
    @extend_schema(responses={200: s.ConversationRow(many=True), **READ_REFUSALS})
    @domain_response
    def get(self, request):
        actor = _supervisor(request)
        # Waiting for the team's reply first, then the other open ones, then the ended ones; newest first in each.
        rows = (_with_last(SupportThread.objects.filter(org_id=actor.org_id))
                .annotate(order=Case(When(status="OPEN", last_source=SupportMessage.Source.CUSTOMER, then=0),
                                     When(status="OPEN", then=1), default=2))
                .order_by("order", F("last_at").desc(nulls_last=True), "-id")[:200])
        return out(s.ConversationRow, [_conversation(t) for t in rows])


class Conversation(Command):
    @extend_schema(responses={200: s.ConversationDetail, **READ_REFUSALS})
    @domain_response
    def get(self, request, thread_id):
        actor = _supervisor(request)
        thread = _get(SupportThread.objects.filter(org_id=actor.org_id), thread_id)
        return out(s.ConversationDetail, _conversation(thread, list(thread.messages.select_related("staff")
                                                                    .order_by("id"))))


class ConversationReply(Command):
    """Replay-stored by Idempotency-Key: a repeated tap or a retry after a lost response returns the first result and
    never sends the customer the same text twice."""

    @command_schema(s.ReplyRequest, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, thread_id):
        actor = _supervisor(request)
        thread = _get(SupportThread.objects.filter(org_id=actor.org_id), thread_id)
        message = frontdesk.reply(actor, thread, validated(s.ReplyRequest, request.data)["text"], timezone.now())
        return out(s.IdResponse, {"id": message.id})


class ConversationClose(Command):
    @command_schema(None, s.IdResponse)
    @idempotent_post
    @domain_response
    def post(self, request, thread_id):
        actor = _supervisor(request)
        thread = _get(SupportThread.objects.filter(org_id=actor.org_id), thread_id)
        return out(s.IdResponse, {"id": frontdesk.close_thread(actor, thread).id})


class RequestContact(Command):
    """The full number of a booking, car-help or conversation, on request and audited."""

    @extend_schema(request=None, responses={200: s.ContactResponse, **REFUSALS})
    @domain_response
    def post(self, request, kind, record_id):
        actor = _supervisor(request)
        models = {"bookings": BookingRequest.objects.filter(org_id=actor.org_id),
                  "car-help": _car_help_scope(actor),
                  "conversations": SupportThread.objects.filter(org_id=actor.org_id)}
        if kind not in models or (kind == "bookings" and not has_role(actor, Role.ADMIN)):
            raise Http404
        return out(s.ContactResponse, {"phone": frontdesk.contact_number(actor, _get(models[kind], record_id))})
