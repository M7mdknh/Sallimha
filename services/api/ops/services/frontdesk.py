"""WhatsApp front desk records and the team's actions on them (ADR-0020). The bot conversation itself lives in
messaging.flows.front_desk; this module stores what it collected and lets admins and supervisors act on it."""

from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from core.audit import audit
from core.crypto import decrypt_text, encrypt_text, keyed_hash
from core.errors import DomainError
from core.plate import search_key
from ops.models import (
    BookingRequest,
    CarHelpRequest,
    Event,
    Organization,
    Role,
    SupportMessage,
    SupportThread,
    Ticket,
)
from ops.permissions import actor_label, has_role, require

CUSTOMER_WINDOW = timedelta(hours=24)  # WhatsApp: free-form replies only within 24 h of the customer's last message
BOOKINGS_PER_DAY = 3  # new booking requests per number per 24 h; more are not stored (spam)
MOVE_VALID_FOR = timedelta(hours=12)  # a phone-died request older than this is not acted on: the customer asks again
WAITING_AFTER = timedelta(minutes=30)  # an unanswered customer is told the team is busy, once per message
IDLE_CLOSE_AFTER = timedelta(hours=24)  # an idle conversation closes and the number returns to the bot
EVENT_TYPES = ("wedding", "conference", "party", "hospitality", "other")
CAR_RANGES = {"lt50": "< 50", "50_150": "50 – 150", "150_300": "150 – 300", "300": "300+"}


def owner_org():
    """One organisation per installation owns the WhatsApp number (ADR-0020)."""
    return Organization.objects.order_by("id").first()


def _phone_fields(phone: str, prefix: str = "phone") -> dict:
    return {f"{prefix}_enc": encrypt_text(phone), f"{prefix}_hash": keyed_hash(phone, "phone")}


def _audit(action, actor, entity_type, entity_id, event_id=None, **summary):
    audit(action, actor_id=actor.id if actor else None, actor_label=actor_label(actor) if actor else "whatsapp",
          channel="console" if actor else "whatsapp", entity_type=entity_type, entity_id=entity_id,
          event_id=event_id, summary=summary)


def _same_org(actor, org_id, role=Role.SUPERVISOR) -> None:
    if not (has_role(actor, role) and actor.org_id == org_id):
        raise DomainError("forbidden")


# --- recorded by the bot ---------------------------------------------------------------------------------------------

def _location_fields(location: dict | None, typed: str = "") -> dict:
    if location:
        return {"latitude": location["latitude"], "longitude": location["longitude"],
                "location_name": (location.get("name") or "")[:160],
                "location_address": (location.get("address") or "")[:300]}
    return {"location_name": typed[:160]} if typed else {}


def _form_when(data: dict) -> dict:
    """A booking's real date and times (ISO date, "HH:MM"), from the form or read from the one-message booking. An end
    at or before the start is the next day."""
    from datetime import date, time

    from messaging.flows.booking_text import TIME_VALUE

    try:
        day = date.fromisoformat(data.get("date", ""))
    except (TypeError, ValueError):
        return {}
    start, end = data.get("start", ""), data.get("end", "")
    chosen_next = end.endswith("+1")  # the form's "next morning" choice (2026-12-16)
    end = end.removesuffix("+1")
    if not (TIME_VALUE.match(start) and TIME_VALUE.match(end)):
        return {"event_date": day}
    return {"event_date": day, "start_time": time.fromisoformat(start), "end_time": time.fromisoformat(end),
            "ends_next_day": chosen_next or end <= start}


def record_booking(phone: str, language: str, data: dict, *,
                   source: str = BookingRequest.Source.WHATSAPP) -> BookingRequest | None:
    """None when this number already sent BOOKINGS_PER_DAY new requests in the last day from the same source. The
    customer page's number is typed by whoever fills in the form (ADR-0029), so its requests never use up the
    number's own WhatsApp allowance."""
    org = owner_org()
    recent = BookingRequest.objects.filter(phone_hash=keyed_hash(phone, "phone"), status=BookingRequest.Status.NEW,
                                           source=source,
                                           created_at__gte=timezone.now() - timedelta(hours=24)).count()
    if recent >= BOOKINGS_PER_DAY:
        return None
    booking = BookingRequest.objects.create(
        org=org, source=source, language=language, contact_name=data["name"][:120], event_type=data["type"],
        place_text=data["place"][:160], date_text=data["date"][:60], start_text=data["start"][:60],
        end_text=data["end"][:60], cars_range=data["cars"], notes=(data.get("notes") or "")[:500],
        **_form_when(data), **_location_fields(data.get("loc"), data.get("loc_text") or ""), **_phone_fields(phone))
    _audit("frontdesk.booking", None, "booking", booking.id, type=booking.event_type, cars=booking.cars_range,
           source=source)
    return booking


def add_booking_location(phone: str, booking_id, location: dict | None) -> bool:
    """A pin sent right after a one-message booking: added to that booking if it is this number's, still new and has no
    location yet."""
    booking = BookingRequest.objects.filter(pk=booking_id, phone_hash=keyed_hash(phone, "phone"),
                                            source=BookingRequest.Source.WHATSAPP,
                                            status=BookingRequest.Status.NEW, latitude__isnull=True).first()
    if booking is None or not location:
        return False
    for field, value in _location_fields(location, "").items():
        setattr(booking, field, value)
    booking.save()
    _audit("frontdesk.booking_location", None, "booking", booking.id)
    return True


def find_ticket(venue, original_phone: str, plate: str):
    """An active ticket in an open project with this plate whose current number is the original one."""
    from ops.services.intake import ACTIVE_STATES

    tickets = Ticket.objects.filter(state__in=ACTIVE_STATES, event__status=Event.Status.OPEN,
                                    plate_key=search_key(plate)[:40], bindings__revoked_at__isnull=True,
                                    bindings__phone_hash=keyed_hash(original_phone, "phone"))
    if venue is not None:
        tickets = tickets.filter(event__venue=venue)
    return tickets.select_related("event").order_by("-id").first()


def record_car_help(phone: str, language: str, *, venue, place_text: str, original_phone: str,
                    plate: str, location: dict | None = None) -> CarHelpRequest:
    """Never requests the car: supervisors are alerted to check the person (ADR-0020). Matched: that ticket's project.
    Unmatched: the place's open projects, or every open project when the place was typed. A number with an open
    request updates it instead of adding another (and alerting again)."""
    from ops.services.alerts import raise_alert

    org = owner_org()
    ticket = find_ticket(venue, original_phone, plate)
    fields = {"language": language, "venue": venue, "place_text": place_text[:160], "plate_text": plate[:40],
              "ticket": ticket, "latitude": None, "longitude": None, "location_name": "", "location_address": "",
              **_location_fields(location), **_phone_fields(original_phone, "original_phone")}
    existing = CarHelpRequest.objects.filter(phone_hash=keyed_hash(phone, "phone"), status=CarHelpRequest.Status.NEW,
                                             created_at__gte=timezone.now() - MOVE_VALID_FOR).first()
    if existing is not None:
        CarHelpRequest.objects.filter(pk=existing.pk).update(**fields)
        existing.refresh_from_db()
        _audit("frontdesk.car_help_updated", None, "car_help", existing.id, matched=ticket is not None)
        return existing
    req = CarHelpRequest.objects.create(org=org, **fields, **_phone_fields(phone))
    if ticket is not None:
        events = [ticket.event]
    else:
        open_events = Event.objects.filter(org=org, status=Event.Status.OPEN)
        events = list(open_events.filter(venue=venue) if venue else open_events)
    for event in events:
        raise_alert(event, "car_help", ticket=ticket, severity="critical", dedupe_key=f"car_help:{req.id}:{event.id}",
                    detail={"car_help_id": req.id, "matched": ticket is not None})
    _audit("frontdesk.car_help", None, "car_help", req.id, event_id=events[0].id if len(events) == 1 else None,
           matched=ticket is not None)
    return req


def open_thread(phone: str, language: str, *, customer_wrote: bool) -> SupportThread:
    """One open conversation per number; while open, the bot stays quiet for that number. Opened by the team from the
    Business app (an echo), the customer has not written, so no 24-hour reply window is claimed."""
    existing = open_thread_for(phone)
    if existing is not None:
        return existing
    try:
        with transaction.atomic():
            thread = SupportThread.objects.create(org=owner_org(), language=language,
                                                  last_inbound_at=timezone.now() if customer_wrote else None,
                                                  **_phone_fields(phone))
    except IntegrityError:
        return open_thread_for(phone)
    _audit("frontdesk.support_opened", None, "support", thread.id)
    return thread


def open_thread_for(phone: str):
    return SupportThread.objects.filter(phone_hash=keyed_hash(phone, "phone"), status=SupportThread.Status.OPEN).first()


def add_customer_message(thread, text: str, provider_message_id: str, at) -> bool:
    """Returns False for a repeat delivery of the same WhatsApp message."""
    try:
        with transaction.atomic():
            SupportMessage.objects.create(thread=thread, source=SupportMessage.Source.CUSTOMER, text=text[:2000],
                                          provider_message_id=provider_message_id)
    except IntegrityError:
        return False
    SupportThread.objects.filter(pk=thread.pk).update(last_inbound_at=at)
    return True


def record_echo(to_phone: str, text: str, provider_message_id: str) -> None:
    """A reply typed in the WhatsApp Business app on our number (coexistence, ADR-0020): shown in the conversation,
    which it opens if needed, so the bot stays quiet while people talk."""
    from messaging.models import Conversation

    if not to_phone or SupportMessage.objects.filter(provider_message_id=provider_message_id).exists():
        return
    known = Conversation.objects.filter(party_key=f"guest:{keyed_hash(to_phone, 'phone')}").first()
    language = (known.data.get("lang") if known else None) or "ar"
    thread = open_thread_for(to_phone) or open_thread(to_phone, language, customer_wrote=False)
    try:
        with transaction.atomic():
            SupportMessage.objects.create(thread=thread, source=SupportMessage.Source.BUSINESS_APP, text=text[:2000],
                                          provider_message_id=provider_message_id)
    except IntegrityError:
        return


# --- the team's actions ----------------------------------------------------------------------------------------------

def window_open(thread, now=None) -> bool:
    now = now or timezone.now()
    return bool(thread.last_inbound_at and now - thread.last_inbound_at < CUSTOMER_WINDOW)


def reply(actor, thread, text: str, now=None) -> SupportMessage:
    """Admins and supervisors answer from the app, inside WhatsApp's 24-hour customer window only."""
    from messaging import outbox

    _same_org(actor, thread.org_id)
    text = (text or "").strip()
    if not text:
        raise DomainError("invalid_input")
    now = now or timezone.now()
    with transaction.atomic():
        thread = SupportThread.objects.select_for_update().get(pk=thread.pk)
        if thread.status != SupportThread.Status.OPEN:
            raise DomainError("conversation_closed")
        if not window_open(thread, now):
            raise DomainError("window_closed")
        message = SupportMessage.objects.create(thread=thread, source=SupportMessage.Source.APP, text=text[:2000],
                                                staff=actor)
        outbox.enqueue("frontdesk.reply", to_phone=decrypt_text(thread.phone_enc), template="frontdesk.reply",
                       params={"text": text[:2000]}, language=thread.language,
                       dedupe_key=f"frontdesk.reply:{message.id}", now=now)
        _audit("frontdesk.reply", actor, "support", thread.id)
    return message


def end_thread_by_customer(phone: str):
    """The customer tapped End chat: the conversation closes and the number returns to the bot. Returns the
    conversation it closed, if any (the front desk then thanks them and offers the rating)."""
    thread = open_thread_for(phone)
    if thread is not None and SupportThread.objects.filter(pk=thread.pk, status=SupportThread.Status.OPEN).update(
            status=SupportThread.Status.CLOSED, closed_at=timezone.now()):
        _audit("frontdesk.support_ended_by_customer", None, "support", thread.id)
        return thread
    return None


RATINGS = ("EXCELLENT", "OKAY", "POOR")


def closing_buttons(thread) -> list:
    """The two choices after a conversation ends: rate it (optional) or start over."""
    return [(f"desk:rate:{thread.id}", "rate_service"), ("desk:restart", "start_over")]


def send_closing(thread, now=None) -> None:
    """The team closed the conversation: thank the customer, with Rate and Start over. Inside the 24-hour window only
    (it is a plain session message, there is no template for it): a conversation closed later says nothing."""
    from messaging import outbox

    if not window_open(thread, now):
        return
    outbox.enqueue("frontdesk.support_ended", to_phone=decrypt_text(thread.phone_enc),
                   template="frontdesk.support_ended", params={"progress": ""}, buttons=closing_buttons(thread),
                   language=thread.language, dedupe_key=f"frontdesk.support_ended:{thread.id}", now=now)


def rateable_thread(phone: str, thread_id):
    """The sender's own closed conversation, not rated yet; None otherwise (another number's, open, or rated)."""
    if not str(thread_id).isdigit():
        return None
    return SupportThread.objects.filter(pk=int(thread_id), phone_hash=keyed_hash(phone, "phone"),
                                        status=SupportThread.Status.CLOSED, rating="").first()


def record_rating(phone: str, thread_id, rating: str, note: str = "") -> bool:
    """Once per conversation, by its own number. False when nothing was recorded (already rated, not theirs, or not
    one of the three ratings)."""
    thread = rateable_thread(phone, thread_id)
    if thread is None or rating not in RATINGS:
        return False
    if not SupportThread.objects.filter(pk=thread.pk, rating="").update(
            rating=rating, rating_note=(note or "").strip()[:1000], rated_at=timezone.now()):
        return False
    _audit("frontdesk.support_rated", None, "support", thread.id)
    return True


def close_thread(actor, thread) -> SupportThread:
    """Closing an already closed conversation changes nothing and records nothing."""
    _same_org(actor, thread.org_id)
    if SupportThread.objects.filter(pk=thread.pk, status=SupportThread.Status.OPEN).update(
            status=SupportThread.Status.CLOSED, closed_at=timezone.now(), closed_by=actor):
        _audit("frontdesk.support_closed", actor, "support", thread.id)
        send_closing(thread)
    thread.refresh_from_db()
    return thread


def housekeeping(now=None) -> int:
    """Worker step (ADR-0020). A customer whose last message waited WAITING_AFTER without a team reply is told, once,
    that the team is busy (inside the 24-hour window only). A conversation idle for IDLE_CLOSE_AFTER closes, so the
    number returns to the bot."""
    from messaging import outbox

    now = now or timezone.now()
    done = 0
    for thread in SupportThread.objects.filter(status=SupportThread.Status.OPEN):
        last = thread.messages.order_by("-id").first()
        activity = max(t for t in (thread.created_at, thread.last_inbound_at, last.created_at if last else None) if t)
        if now - activity > IDLE_CLOSE_AFTER:
            SupportThread.objects.filter(pk=thread.pk, status=SupportThread.Status.OPEN).update(
                status=SupportThread.Status.CLOSED, closed_at=now)
            _audit("frontdesk.support_closed_idle", None, "support", thread.id)
            done += 1
        elif (last is not None and last.source == SupportMessage.Source.CUSTOMER
              and now - last.created_at > WAITING_AFTER and window_open(thread, now)):
            row = outbox.enqueue("frontdesk.support_waiting", to_phone=decrypt_text(thread.phone_enc),
                                 template="frontdesk.support_waiting", params={}, language=thread.language,
                                 dedupe_key=f"frontdesk.waiting:{last.id}", now=now)
            done += 1 if row is not None else 0
    return done


def move_ticket(actor, req, reason: str, ticket=None, *, identity_checked: bool = False) -> CarHelpRequest:
    """After checking the person in person, a supervisor of the ticket's project moves it to the new number: the old
    number's links stop working and a new ticket message goes to the new one (the existing phone correction). The
    request is locked and re-checked, so two supervisors cannot both move it; a stale request (MOVE_VALID_FOR) is
    refused and the customer asks again."""
    from ops.services.retrieval import correct_guest_phone

    if not identity_checked:
        raise DomainError("identity_check_required")
    with transaction.atomic():
        req = CarHelpRequest.objects.select_for_update().get(pk=req.pk)
        ticket = ticket or req.ticket
        if ticket is None:
            raise DomainError("ticket_required")
        if ticket.event.org_id != req.org_id:
            raise DomainError("forbidden")
        require(actor, Role.SUPERVISOR, ticket.event)
        if req.status != CarHelpRequest.Status.NEW:
            raise DomainError("invalid_state")
        if timezone.now() - req.created_at > MOVE_VALID_FOR:
            raise DomainError("request_expired")
        correct_guest_phone(actor, ticket, decrypt_text(req.phone_enc), reason, language=req.language)
        CarHelpRequest.objects.filter(pk=req.pk).update(status=CarHelpRequest.Status.MOVED, ticket=ticket,
                                                        resolved_by=actor, resolved_at=timezone.now(),
                                                        note=reason.strip()[:200])
        _audit("frontdesk.car_help_moved", actor, "car_help", req.id, event_id=ticket.event_id, identity_checked=True)
    req.refresh_from_db()
    return req


def reject_car_help(actor, req, note: str) -> CarHelpRequest:
    _same_org(actor, req.org_id)
    if not (note or "").strip():
        raise DomainError("reason_required")
    if not CarHelpRequest.objects.filter(pk=req.pk, status=CarHelpRequest.Status.NEW).update(
            status=CarHelpRequest.Status.REJECTED, resolved_by=actor, resolved_at=timezone.now(),
            note=note.strip()[:200]):
        raise DomainError("invalid_state")  # already moved or rejected
    _audit("frontdesk.car_help_rejected", actor, "car_help", req.id)
    req.refresh_from_db()
    return req


def _tell_customer(booking, kind: str, *, once_per: str = "", **params) -> None:
    """The team's decision, to the number that asked, in its language (ADR-0020 amendment 2026-12-14): once per
    booking and decision, or per `once_per` (a confirmation per project, should a deleted project be replaced). Queued
    in the same transaction as the decision; a template when the window has closed."""
    from messaging import outbox

    outbox.enqueue(kind, to_phone=decrypt_text(booking.phone_enc), template=kind,
                   params={"ref": booking.reference, **params}, language=booking.language,
                   dedupe_key=f"{kind}:{booking.id}{':' + once_per if once_per else ''}")


def _when(event, language: str) -> str:
    """The project's start at its place, as the customer reads it: «الخميس 14 يناير 2027، 8:00 م»."""
    from messaging.flows.front_desk import show_date, show_time
    from ops.services.localtime import venue_zone

    local = event.starts_at.astimezone(venue_zone(event))
    comma = "،" if language == "ar" else ","
    return f"{show_date(local.date().isoformat(), language)}{comma} {show_time(local.strftime('%H:%M'), language)}"


def set_booking_status(actor, booking, status: str, *, notify_customer: bool = True) -> BookingRequest:
    """Every customer hears the team's decision, WhatsApp and customer-page bookings alike (owner, 2026-12-16). The one
    exception is the admin's own call: a decline marked as spam (`notify_customer=False`), for a junk request whose
    typed number may be a stranger's (ADR-0029). Audited either way."""
    _same_org(actor, booking.org_id, Role.ADMIN)
    if status not in (BookingRequest.Status.NEW, BookingRequest.Status.CONTACTED, BookingRequest.Status.DECLINED):
        raise DomainError("invalid_input")  # CONVERTED only by turning it into a project
    with transaction.atomic():
        booking = BookingRequest.objects.select_for_update().get(pk=booking.pk)
        if booking.status == BookingRequest.Status.CONVERTED:
            raise DomainError("invalid_state")  # a project exists for it
        declined = status == BookingRequest.Status.DECLINED and booking.status != BookingRequest.Status.DECLINED
        BookingRequest.objects.filter(pk=booking.pk).update(status=status, handled_by=actor,
                                                            updated_at=timezone.now())
        _audit("frontdesk.booking_status", actor, "booking", booking.id, status=status,
               **({"customer_told": notify_customer} if declined else {}))
        declined = declined and notify_customer
        if declined:
            _tell_customer(booking, "booking.declined")
    booking.refresh_from_db()
    return booking


def convert_booking(actor, booking, *, name: str, starts_at, venue=None, new_place: dict | None = None) -> Event:
    """A booking becomes a project in an existing place or in a new one (name, key hooks and location; the location
    defaults to the pin the customer shared, and a new place without one is refused) (ADR-0019, ADR-0020)."""
    from ops.services import events, places

    _same_org(actor, booking.org_id, Role.ADMIN)
    with transaction.atomic():
        booking = BookingRequest.objects.select_for_update().get(pk=booking.pk)
        if booking.status == BookingRequest.Status.CONVERTED:
            raise DomainError("invalid_state")
        if venue is None:
            if not new_place:
                raise DomainError("invalid_input")
            location = new_place.get("location") or (
                (booking.latitude, booking.longitude) if booking.latitude is not None else None)
            if location is None:
                raise DomainError("place_location_required")
            venue = places.create_place(actor, new_place.get("name", ""), new_place.get("time_zone", "Asia/Riyadh"),
                                        new_place.get("hooks"), new_place.get("pickup_point_ar", ""),
                                        new_place.get("pickup_point_en", ""), location=location)
        elif venue.org_id != actor.org_id:
            raise DomainError("forbidden")
        event = events.create_event(actor, venue, name, starts_at)
        BookingRequest.objects.filter(pk=booking.pk).update(status=BookingRequest.Status.CONVERTED, event=event,
                                                            handled_by=actor, updated_at=timezone.now())
        _audit("frontdesk.booking_converted", actor, "booking", booking.id, event_id=event.id)
        _tell_customer(booking, "booking.confirmed", once_per=str(event.id), date=_when(event, booking.language),
                       place=venue.name)
    return event


def contact_number(actor, record) -> str:
    """The full number, on request, audited (like Contact customer)."""
    _same_org(actor, record.org_id)
    _audit("frontdesk.contact_revealed", actor, type(record).__name__.lower(), record.id)
    return decrypt_text(record.phone_enc)
