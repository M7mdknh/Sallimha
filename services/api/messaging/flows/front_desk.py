"""The WhatsApp front desk conversation (ADR-0020 and its amendments): language, menu, booking, phone-off car help,
customer service.

State per number lives in messaging.Conversation (step + data). Every reply answers the customer who just wrote, so it
is a session message. Payloads are plain `desk:<action>[:<value>]` choices: they carry no credential, and anything
that touches a car goes through a ticket binding (Request my car) or a supervisor (phone off).

Booking uses the WhatsApp Flow form (WHATSAPP_BOOKING_FLOW_ID): a completed form is recorded at once and answered
with the request's reference and what was understood, then the location pin is asked for (optional). Without the Flow
ID (a deployment before it is set) the customer gets one message listing the details to send and answers it once
(2026-12-12 amendments). Every start asks the language first, then shows the menu; a finished request ends with
Start over. Car help is one question at a time, each with Back and its progress (no Cancel). A customer answering a
question is answered by the bot even while a customer-service conversation is open; between questions, what they
write goes to the team."""

import re
from datetime import date, timedelta

from django.conf import settings
from django.utils import timezone

from core.crypto import keyed_hash
from core.phone import PhoneInvalid, parse_phone
from messaging import outbox
from messaging.flows.booking_text import MONTHS, TIME_VALUE, WEEKDAYS, read_details
from messaging.models import Conversation
from messaging.parse import Inbound

# For anyone: "menu" in both languages. Without a ticket, greetings and the ready message also open the menu; a
# ticket holder's greeting still reaches their project team (ADR-0020).
TICKET_MENU_WORDS = {"menu", "القائمة", "قائمة"}
MENU_WORDS = TICKET_MENU_WORDS | {"start", "ابدأ", "مرحبا", "مرحبًا", "مرحبا سلمهم", "مرحبًا سلّمهم", "مرحبا سلّمهم",
                                  "hi", "hello"}
# Between questions. "book_pin" follows a booking with no location: a pin is welcome, anything else is a new start.
IDLE_STEPS = ("idle", "lang", "menu", "book_pin")
EXPIRY = timedelta(hours=24)
# Journeys. Booking is one step either way, the form or one message answered once; the pin follows, outside it.
FORM_BOOKING = ("book_form",)
CHAT_BOOKING = ("book_details",)
MAX_PLACES = 7  # list rows: places + "Another place" + Back + Cancel ≤ 10 (WhatsApp)
TIME_SLOT = re.compile(r"^([01]\d|2[0-3]):(00|30)$")  # the form's 30-minute slots
END_SLOT = re.compile(r"^([01]\d|2[0-3]):(00|30)(\+1)?$")  # "+1": the next morning, chosen as such (2026-12-16)
NEXT_DAY = "+1"
TYPE_LABELS = {"wedding": "type_wedding", "conference": "type_conference", "party": "type_party",
               "hospitality": "type_hospitality", "other": "type_other"}
CAR_LABELS = {"lt50": "cars_lt50", "50_150": "cars_50_150", "150_300": "cars_150_300", "300": "cars_300"}
RATING_FORM_PREFIX = "sallimhum-rating-"  # + the conversation's id: the rating form's flow_token (not a secret)
RATING_BUTTONS = (("EXCELLENT", "rate_excellent"), ("OKAY", "rate_okay"), ("POOR", "rate_poor"))
MIN_DETAILS = 15  # characters: shorter, with no label answered, is not a booking (a greeting, "ok")


def _key(phone: str) -> str:
    return f"guest:{keyed_hash(phone, 'phone')}"


def _conversation(inb: Inbound) -> Conversation:
    conv, _ = Conversation.objects.get_or_create(party_key=_key(inb.from_phone))
    return conv


def _save(conv: Conversation, step: str, **data) -> None:
    conv.step = step
    conv.data = {**conv.data, **data}
    conv.save(update_fields=["step", "data", "updated_at"])


def _lang(conv: Conversation) -> str:
    return conv.data.get("lang", "ar")


def _send(inb: Inbound, conv: Conversation, template: str, buttons=(), ui: dict | None = None, **params) -> None:
    n = conv.data.get("_n", 0) + 1  # several replies to one inbound message stay distinct
    conv.data = {**conv.data, "_n": n}
    conv.save(update_fields=["data", "updated_at"])
    params = {"progress": "", **params}
    if ui:
        params["__ui"] = ui
    outbox.enqueue(template, to_phone=inb.from_phone, template=template, params=params, buttons=buttons,
                   language=_lang(conv), dedupe_key=f"desk:{inb.provider_message_id}:{n}")


def _ticket_bindings(inb: Inbound) -> list:
    from ops.services import guest_identity

    return [b for b in guest_identity.bindings_for_sender(inb) if guest_identity.authorize(b, inb)]


def _has_ticket(inb: Inbound) -> bool:
    return bool(_ticket_bindings(inb))


# --- entry points ----------------------------------------------------------------------------------------------------

def is_menu_word(text: str | None, *, ticket_holder: bool = False) -> bool:
    words = TICKET_MENU_WORDS if ticket_holder else MENU_WORDS
    return " ".join((text or "").strip().lower().split()) in words


def in_conversation(inb: Inbound) -> bool:
    """A ticket holder mid-way through a front-desk step, or with an open customer-service conversation: their text
    belongs to the front desk, not to the project team's help alert."""
    from ops.services import frontdesk

    if not inb.from_phone:
        return False
    if frontdesk.open_thread_for(inb.from_phone) is not None:
        return True
    conv = Conversation.objects.filter(party_key=_key(inb.from_phone)).first()
    return bool(conv and conv.step not in IDLE_STEPS and not _expired(conv, inb))


def _expired(conv: Conversation, inb: Inbound) -> bool:
    """An unfinished step expires after 24 hours without a message from the customer (ADR-0020)."""
    from datetime import datetime

    last = conv.data.get("_at")
    return bool(last and inb.timestamp - datetime.fromisoformat(last) > EXPIRY)


def _arrive(inb: Inbound) -> Conversation | None:
    """Opens the conversation for this message: none for a sender without a phone number (WhatsApp may identify
    someone by user id only; the front desk answers numbers). A stale step returns to idle, keeping the language."""
    if not inb.from_phone:
        return None
    outbox.note_inbound(key=_key(inb.from_phone), at=inb.timestamp)  # the customer window for our replies
    conv = _conversation(inb)
    if conv.step not in IDLE_STEPS and _expired(conv, inb):
        conv.step = "idle"
        conv.data = {k: v for k, v in conv.data.items() if k in ("lang", "_n")}
    conv.data = {**conv.data, "_at": inb.timestamp.isoformat()}
    conv.save(update_fields=["step", "data", "updated_at"])
    return conv


def handle_text(inb: Inbound) -> None:
    from ops.services import frontdesk

    conv = _arrive(inb)
    if conv is None:
        return None
    text = (inb.text or "").strip()
    if is_menu_word(text):
        return _start(inb, conv)
    step = conv.step
    thread = frontdesk.open_thread_for(inb.from_phone)
    if thread is not None and step in IDLE_STEPS:  # people are answering this number: keep what they said, stay quiet
        return _to_thread(inb, conv, thread, text)
    if not text:
        return _prompt(inb, conv) if step not in IDLE_STEPS else _start(inb, conv)
    if step == "book_details":
        return _record_details(inb, conv, text)
    if step == "help_location":  # a typed place instead of a pin
        _save(conv, step, place_text=text[:160])
        return _forward(inb, conv)
    if step == "help_phone":
        try:
            phone = parse_phone(text).e164
        except PhoneInvalid:
            return _send(inb, conv, "frontdesk.help_phone_invalid", buttons=_nav(conv))
        _save(conv, step, original=phone)
        return _forward(inb, conv)
    if step == "help_plate":
        return _finish_car_help(inb, conv, text[:40])
    if step in IDLE_STEPS:
        return _start(inb, conv)  # welcome again, or the menu
    return _prompt(inb, conv)  # a choice is expected: ask again, with its buttons


def handle_location(inb: Inbound) -> None:
    """A shared WhatsApp pin: the answer to a location question, a note in an open conversation, or else ignored with
    the current question asked again."""
    from ops.services import frontdesk

    conv = _arrive(inb)
    if conv is None:
        return None
    if inb.location and conv.step == "book_pin":
        return _pin_booking(inb, conv)
    thread = frontdesk.open_thread_for(inb.from_phone)
    if thread is not None and conv.step in IDLE_STEPS:
        return _to_thread(inb, conv, thread, maps_link(inb.location))
    if inb.location and conv.step == "help_location":
        _save(conv, conv.step, loc=inb.location)
        return _forward(inb, conv)
    return _prompt(inb, conv) if conv.step not in IDLE_STEPS else _start(inb, conv)


def handle_flow(inb: Inbound) -> None:
    """The completed booking form, recorded at once. Filling in the form is a booking whatever else the customer was
    doing between questions, even with a customer-service conversation open (the form's answers must never be lost,
    as typed answers once were); only an unfinished car-help question is asked again instead. A form that is incomplete
    or out of range is sent back, filled in with what was valid."""
    conv = _arrive(inb)
    if conv is None:
        return None
    if (inb.flow_data or {}).get("form") == "rating":  # the rating form, whatever the customer is doing now
        return _rated(inb, conv)
    if conv.step not in (*FORM_BOOKING, *IDLE_STEPS):
        return _prompt(inb, conv)
    answers, complete = clean_form(inb.flow_data or {}, today=_today())
    if not complete:
        _save(conv, "book_form", **answers)
        return _send_form(inb, conv, invalid=True)
    return _booked(inb, conv, {**answers, "loc_text": ""})


def handle_button(inb: Inbound) -> None:
    from ops.services import frontdesk

    conv = _arrive(inb)
    if conv is None:
        return None
    _, action, *rest = (inb.button_payload or "").split(":", 2) + [""]
    value = rest[0]
    step = conv.step
    if action == "end":  # the customer ends their customer-service conversation: thanks, Rate and Start over
        thread = frontdesk.end_thread_by_customer(inb.from_phone)
        _reset(conv)
        if thread is None:
            return _done(inb, conv, "frontdesk.support_ended")
        return _send(inb, conv, "frontdesk.support_ended", buttons=frontdesk.closing_buttons(thread))
    if action == "rate":  # Rate our service, after a conversation ended
        return _offer_rating(inb, conv, value)
    if action == "stars":  # a rating button (no form): desk:stars:<conversation>:<rating>
        thread_id, _, rating = value.partition(":")
        frontdesk.record_rating(inb.from_phone, thread_id, rating)
        _reset(conv)
        return _done(inb, conv, "frontdesk.rate_thanks")
    if action == "restart":  # Start over, after a finished request: the language question again
        return _start(inb, conv)
    if action == "lang" and value in ("ar", "en"):
        _save(conv, "menu", lang=value)
        return _menu(inb, conv)
    if action == "menu":
        return _menu_choice(inb, conv, value)
    if action == "cancel":  # a Cancel button from before it was removed (2026-12-12): start again
        return _start(inb, conv)
    if action == "back" and step not in IDLE_STEPS:
        return _back(inb, conv)
    if action == "place" and step == "help_place":
        if value == "other":
            _save(conv, step, venue_id=None, place_text="")
            return _forward(inb, conv)
        if value.isdigit():
            _save(conv, step, venue_id=int(value), place_text="", loc=None)
            return _forward(inb, conv)
    if step not in IDLE_STEPS:
        return _prompt(inb, conv)  # an old button from an earlier question: ask the current one again
    return _send(inb, conv, "frontdesk.choose")


# --- journeys --------------------------------------------------------------------------------------------------------

def _form_booking() -> bool:
    return bool(settings.WHATSAPP_BOOKING_FLOW_ID)


def _journey(conv: Conversation) -> tuple[str, ...]:
    if conv.step.startswith("book_"):
        return FORM_BOOKING if _form_booking() else CHAT_BOOKING
    other = conv.data.get("venue_id") is None
    return ("help_place", "help_location", "help_phone", "help_plate") if other else \
        ("help_place", "help_phone", "help_plate")


def _forward(inb: Inbound, conv: Conversation) -> None:
    """The step's answer is saved: go to the next question."""
    steps = _journey(conv)
    position = steps.index(conv.step) if conv.step in steps else -1
    if position + 1 < len(steps):
        _save(conv, steps[position + 1])
    return _prompt(inb, conv)


def _back(inb: Inbound, conv: Conversation) -> None:
    steps = _journey(conv)
    position = steps.index(conv.step) if conv.step in steps else 0
    if position == 0:
        _reset(conv)
        _save(conv, "menu")
        return _menu(inb, conv)
    _save(conv, steps[position - 1])
    return _prompt(inb, conv)


def _nav(conv: Conversation, *extra) -> list:
    """Back on every question (from the first, to the menu). No Cancel in the middle of a request (owner,
    2026-12-12): «القائمة» or a greeting still starts again."""
    return [*extra, ("desk:back", "back")]


def _progress(conv: Conversation) -> str:
    from messaging.catalogue import PROGRESS

    steps = _journey(conv)
    if conv.step not in steps or len(steps) == 1:
        return ""
    return PROGRESS[_lang(conv)].format(i=steps.index(conv.step) + 1, n=len(steps))


# --- steps -----------------------------------------------------------------------------------------------------------

def _start(inb: Inbound, conv: Conversation) -> None:
    """Every start is the language question first, then the menu (owner, 2026-12-12): a greeting, «القائمة» or Start
    over. The welcome is written in both languages, so it reads the same whichever was chosen before."""
    _reset(conv)
    _save(conv, "lang")
    return _send(inb, conv, "frontdesk.welcome", buttons=[("desk:lang:ar", "lang_ar"), ("desk:lang:en", "lang_en")])


def _menu(inb: Inbound, conv: Conversation, template: str = "frontdesk.menu") -> None:
    """Always a list, so each option has a second line (ADR-0020 amendment). The language is not one of the options:
    it was chosen just before."""
    options = [("desk:menu:book", "menu_book"), ("desk:menu:help", "menu_help"), ("desk:menu:support", "menu_support")]
    if _has_ticket(inb):
        options.insert(0, ("desk:menu:request", "menu_request"))
    return _send(inb, conv, template, buttons=options, ui={"kind": "list"})


def _done(inb: Inbound, conv: Conversation, template: str, **params) -> None:
    """The last message of a finished request, with Start over (back to the language question)."""
    return _send(inb, conv, template, buttons=[("desk:restart", "start_over")], **params)


def _menu_choice(inb: Inbound, conv: Conversation, value: str) -> None:
    from messaging.flows import guest
    from ops.services import frontdesk

    _reset(conv)
    if value == "request":
        _save(conv, "idle")
        return guest.request_for_sender(inb)
    if value == "book":
        _save(conv, "book_form" if _form_booking() else "book_details")
        return _prompt(inb, conv)
    if value == "help":
        _save(conv, "help_place")
        return _prompt(inb, conv)
    if value == "support":
        _save(conv, "idle")
        frontdesk.open_thread(inb.from_phone, _lang(conv), customer_wrote=True)
        return _send(inb, conv, "frontdesk.support_open", buttons=[("desk:end", "end_chat")])
    return _send(inb, conv, "frontdesk.choose")


def _prompt(inb: Inbound, conv: Conversation, template: str | None = None) -> None:
    """Asks the current question; `template` replaces its wording (an answer that could not be used)."""
    step, progress = conv.step, _progress(conv)
    if step == "book_form":
        return _send_form(inb, conv)
    if step == "book_details":  # the instructions with Cancel, then the plain form, easy to copy
        _send(inb, conv, template or "frontdesk.book_details")
        return _send(inb, conv, "frontdesk.book_details_form")
    if step == "help_place":
        return _place_choices(inb, conv, progress)
    if step == "help_location":
        _send(inb, conv, "frontdesk.help_location", progress=progress,
              ui={"kind": "location", "cta_key": "location_cta"})
        return _send(inb, conv, "frontdesk.help_location_alt", buttons=_nav(conv))
    simple = {"help_phone": "frontdesk.help_phone", "help_plate": "frontdesk.help_plate"}
    if step in simple:
        return _send(inb, conv, simple[step], progress=progress, buttons=_nav(conv))
    return _menu(inb, conv)


def _send_form(inb: Inbound, conv: Conversation, invalid: bool = False) -> None:
    """The booking form (WhatsApp Flow, infra/whatsapp/booking-flow.json), opened on its first screen with the
    customer's language and today's date range; an incomplete form reopens it with the typed answers kept. No
    buttons: the form is the whole booking, and there is no Cancel in the middle of a request."""
    d, lang, today = conv.data, _lang(conv), _today()
    # Only the typed fields are filled in again: an empty or stale value in a list or the calendar could stop the form
    # from opening (the Flow JSON declares exactly these keys; a test keeps the two identical).
    data = form_data(lang, today) | {"init_name": d.get("name", ""), "init_place": d.get("place", ""),
                                     "init_notes": d.get("notes", "")}
    ui = {"kind": "flow", "flow_id": settings.WHATSAPP_BOOKING_FLOW_ID, "token": "sallimhum-booking",
          "cta_key": "flow_cta", "screen": "DETAILS", "data": data}
    template = "frontdesk.book_form_invalid" if invalid else "frontdesk.book_form"
    return _send(inb, conv, template, ui=ui)


def _place_choices(inb: Inbound, conv: Conversation, progress: str) -> None:
    """Places running a project now (at most MAX_PLACES), "Another place" to send its location or type it, and Back."""
    from ops.models import Event, Venue
    from ops.services.frontdesk import owner_org

    venues = (Venue.objects.filter(org=owner_org(), events__status=Event.Status.OPEN).distinct()
              .order_by("name")[:MAX_PLACES])
    buttons = [(f"desk:place:{v.id}", "place_choice", {"place": v.name}) for v in venues]
    buttons.append(("desk:place:other", "place_other"))
    return _send(inb, conv, "frontdesk.help_place", progress=progress, ui={"kind": "list"},
                 buttons=_nav(conv, *buttons))


def _to_thread(inb: Inbound, conv: Conversation, thread, text: str) -> None:
    from ops.services import frontdesk

    first = not thread.messages.exists()
    if text and frontdesk.add_customer_message(thread, text, inb.provider_message_id, inb.timestamp) and first:
        _send(inb, conv, "frontdesk.support_received", buttons=[("desk:end", "end_chat")])


def _record_details(inb: Inbound, conv: Conversation, text: str) -> None:
    """The one-message booking (no Flow ID): recorded as written, read where possible."""
    details = read_details(text, _today())
    if not details.pop("labelled") and len(text) < MIN_DETAILS:
        return _prompt(inb, conv, "frontdesk.book_details_again")
    return _booked(inb, conv, details)


def _booked(inb: Inbound, conv: Conversation, details: dict) -> None:
    """Records the booking, answers with its reference and what was understood, then asks for the pin when no
    location was written."""
    from ops.services import frontdesk

    booking = frontdesk.record_booking(inb.from_phone, _lang(conv), details)
    _reset(conv)
    if booking is None:
        return _done(inb, conv, "frontdesk.book_limit")
    _done(inb, conv, "frontdesk.book_received", ref=booking.reference, details=_understood(details, _lang(conv)))
    if details["loc_text"]:
        _save(conv, "menu")
        return None
    _save(conv, "book_pin", booking_id=booking.id)
    return _send(inb, conv, "frontdesk.book_pin", ui={"kind": "location", "cta_key": "location_cta"})


def _understood(d: dict, lang: str) -> str:
    """What the team will read, so the customer can spot a misread date or time and tell us."""
    from messaging.catalogue import button_title, chat_word

    lines = [(chat_word("label_name", lang), d["name"]), (chat_word("label_type", lang),
             button_title(TYPE_LABELS[d["type"]], lang)), (chat_word("label_place", lang), d["place"] or "—"),
             (chat_word("label_date", lang), show_date(d["date"], lang)),
             (chat_word("label_time", lang), f"{show_time(d['start'], lang)} – {show_end(d, lang)}"
              if d["end"] else show_time(d["start"], lang)),
             (chat_word("label_cars", lang), button_title(CAR_LABELS[d["cars"]], lang) if d["cars"] in CAR_LABELS
              else "—")]
    return "\n".join(f"{label}: {value}" for label, value in lines)


def _offer_rating(inb: Inbound, conv: Conversation, thread_id: str) -> None:
    """The rating form (infra/whatsapp/rating-flow.json) when WHATSAPP_RATING_FLOW_ID is set, else three buttons. The
    conversation's id travels in the form's token or the buttons, so the rating lands on the right conversation even
    if the customer does something else first. Rated already, or not theirs: just thanks."""
    from ops.services import frontdesk

    if frontdesk.rateable_thread(inb.from_phone, thread_id) is None:
        return _done(inb, conv, "frontdesk.rate_thanks")
    _save(conv, conv.step, rate_thread=thread_id)  # in case the form's answer comes back without its token
    if settings.WHATSAPP_RATING_FLOW_ID:
        return _send(inb, conv, "frontdesk.rate_form", ui={
            "kind": "flow", "flow_id": settings.WHATSAPP_RATING_FLOW_ID, "token": f"{RATING_FORM_PREFIX}{thread_id}",
            "cta_key": "rate_cta", "screen": "RATING"})
    return _send(inb, conv, "frontdesk.rate_choose", buttons=[
        (f"desk:stars:{thread_id}:{value}", key) for value, key in RATING_BUTTONS])


def _rated(inb: Inbound, conv: Conversation) -> None:
    from ops.services import frontdesk

    answers = inb.flow_data or {}
    token = str(answers.get("flow_token") or "")
    thread_id = token.removeprefix(RATING_FORM_PREFIX) if token.startswith(RATING_FORM_PREFIX) \
        else conv.data.get("rate_thread", "")
    frontdesk.record_rating(inb.from_phone, thread_id, str(answers.get("rating") or ""),
                            str(answers.get("notes") or ""))
    _reset(conv)
    conv.data.pop("rate_thread", None)
    return _done(inb, conv, "frontdesk.rate_thanks")


def _pin_booking(inb: Inbound, conv: Conversation) -> None:
    from ops.services import frontdesk

    frontdesk.add_booking_location(inb.from_phone, conv.data.get("booking_id"), inb.location)
    _reset(conv)
    return _done(inb, conv, "frontdesk.book_pin_thanks")


def _finish_car_help(inb: Inbound, conv: Conversation, plate: str) -> None:
    from ops.models import Venue
    from ops.services import frontdesk

    d = conv.data
    venue = Venue.objects.filter(pk=d.get("venue_id"), org=frontdesk.owner_org()).first() if d.get("venue_id") else None
    req = frontdesk.record_car_help(inb.from_phone, _lang(conv), venue=venue, place_text=d.get("place_text", ""),
                                    original_phone=d["original"], plate=plate, location=d.get("loc"))
    _reset(conv)
    return _done(inb, conv, "frontdesk.help_sent", ref=req.reference)


def _reset(conv: Conversation) -> None:
    """Back to idle; only the language, the reply counter and the last-message time are kept (and a rating not sent
    yet, so the rating form still lands if the customer started something else first)."""
    conv.step = "idle"
    conv.data = {k: v for k, v in conv.data.items() if k in ("lang", "_n", "_at", "rate_thread")}
    conv.save(update_fields=["step", "data", "updated_at"])


# --- the booking form's data -----------------------------------------------------------------------------------------

def _today() -> date:
    from zoneinfo import ZoneInfo

    return timezone.now().astimezone(ZoneInfo(settings.DISPLAY_TIME_ZONE)).date()


def time_slots() -> list[str]:
    return [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 30)]


def end_slots(lang: str) -> list[dict]:
    """The WhatsApp form's end choices (2026-12-16): the same day's times, then the next morning up to noon, each saying
    so, since most events end after midnight. Sent only to the form version that declares them
    (WHATSAPP_BOOKING_FLOW_NEXT_DAY)."""
    morning = "صباح اليوم التالي" if lang == "ar" else "next morning"
    return ([{"id": t, "title": show_time(t, lang)} for t in time_slots()]
            + [{"id": t + NEXT_DAY, "title": f"{show_time(t, lang)} ({morning})"}
               for t in time_slots() if t <= "12:00"])


def show_time(value: str, lang: str, start: str | None = None) -> str:
    """"20:30" → "8:30 م" / "8:30 pm"; an end earlier than the start is the next day. Typed text is shown as typed."""
    if not TIME_VALUE.match(value or ""):
        return value or "—"
    hour, minute = (int(x) for x in value.split(":"))
    period = ("ص" if hour < 12 else "م") if lang == "ar" else ("am" if hour < 12 else "pm")
    shown = f"{(hour % 12) or 12}:{minute:02d} {period}"
    if start and TIME_VALUE.match(start) and value <= start:
        shown += " (اليوم التالي)" if lang == "ar" else " (next day)"
    return shown


def show_end(d: dict, lang: str) -> str:
    """The end with the day it falls on (2026-12-16): most events end after midnight, so "2:00 ص" alone is unclear. An
    end at or before the start is the next day: "2:00 ص (صباح الثلاثاء 16 ديسمبر)". A same-day end (a morning event)
    is shown as is."""
    end, start = d.get("end", ""), d.get("start", "")
    chosen_next = (end or "").endswith(NEXT_DAY)
    end = (end or "").removesuffix(NEXT_DAY)
    if not (TIME_VALUE.match(end) and TIME_VALUE.match(start or "")) or (end > start and not chosen_next):
        return show_time(end, lang)
    try:
        next_day = (date.fromisoformat(d.get("date", "")) + timedelta(days=1)).isoformat()
    except (TypeError, ValueError):
        return show_time(end, lang, start)  # no real date: "(اليوم التالي)"
    morning = end < "12:00"
    if lang == "en":
        return f"{show_time(end, lang)} ({'the morning of ' if morning else ''}{show_date(next_day, lang, year=False)})"
    return f"{show_time(end, lang)} ({'صباح ' if morning else ''}{show_date(next_day, lang, year=False)})"


def show_date(value: str, lang: str, *, year: bool = True) -> str:
    """"2026-12-20" → "الأحد 20 ديسمبر 2026" (Gregorian, as the form's calendar). Typed text is shown as typed."""
    try:
        day = date.fromisoformat(value)
    except (TypeError, ValueError):
        return value or "—"
    lang = lang if lang in MONTHS else "ar"
    shown = f"{WEEKDAYS[lang][day.weekday()]} {day.day} {MONTHS[lang][day.month - 1]}"
    return f"{shown} {day.year}" if year else shown


def form_data(lang: str, today: date) -> dict:
    """The form's options in the customer's language and its date range (a Flow without an endpoint cannot know
    today's date, so it is sent with the form)."""
    from messaging.catalogue import button_title

    return {"types": [{"id": k, "title": button_title(v, lang)} for k, v in TYPE_LABELS.items()],
            "cars": [{"id": k, "title": button_title(v, lang)} for k, v in CAR_LABELS.items()],
            "times": [{"id": t, "title": show_time(t, lang)} for t in time_slots()],
            **({"end_times": end_slots(lang)} if settings.WHATSAPP_BOOKING_FLOW_NEXT_DAY else {}),
            "min_date": today.isoformat(), "max_date": (today + timedelta(days=365)).isoformat()}


def clean_form(raw: dict, *, today: date) -> tuple[dict, bool]:
    """Keeps the valid answers of a completed form, and whether every required one is valid. Free text is
    length-limited and only ever shown."""
    def text(key, limit):
        value = raw.get(key)
        return " ".join(str(value).split())[:limit] if isinstance(value, str | int) else ""

    answers = {"name": text("name", 120), "place": text("place", 160), "notes": text("notes", 500)}
    for key, allowed in (("type", TYPE_LABELS), ("cars", CAR_LABELS)):
        if isinstance(raw.get(key), str) and raw[key] in allowed:
            answers[key] = raw[key]
    try:
        day = date.fromisoformat(str(raw.get("date", "")))
        if today <= day <= today + timedelta(days=366):
            answers["date"] = day.isoformat()
    except ValueError:
        pass
    for key, slot in (("start", TIME_SLOT), ("end", END_SLOT)):
        if slot.match(str(raw.get(key, ""))):
            answers[key] = raw[key]
    complete = all(answers.get(k) for k in ("name", "place", "type", "cars", "date", "start", "end"))
    return answers, complete


def maps_link(location: dict | None) -> str:
    if not location:
        return ""
    label = " ".join(x for x in (location.get("name"), location.get("address")) if x)
    link = f"https://www.google.com/maps?q={location['latitude']},{location['longitude']}"
    return f"📍 {label}\n{link}" if label else f"📍 {link}"
