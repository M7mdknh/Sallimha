"""The WhatsApp front desk conversation (ADR-0020 and its amendments): language, menu, booking, phone-off car help,
customer service.

State per number lives in messaging.Conversation (step + data). Every reply answers the customer who just wrote, so it
is a session message. Payloads are plain `desk:<action>[:<value>]` choices: they carry no credential, and anything
that touches a car goes through a ticket binding (Request my car) or a supervisor (phone off).

Booking uses the WhatsApp Flow form when WHATSAPP_BOOKING_FLOW_ID is set. Otherwise (2026-12-12 amendment) the
customer gets one message listing the details to send, answers it once, and gets the request's reference; the location
pin is asked for afterwards only when they did not write one. Car help is one question at a time, each with Back and
Cancel and its progress. A customer answering a question is answered by the bot even while a customer-service
conversation is open; between questions, what they write goes to the team."""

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
# Journeys. Booking through the form: the form, then the location. Through the chat: one message, answered once.
FORM_BOOKING = ("book_form", "book_location")
CHAT_BOOKING = ("book_details",)
MAX_PLACES = 7  # list rows: places + "Another place" + Back + Cancel ≤ 10 (WhatsApp)
TIME_SLOT = re.compile(r"^([01]\d|2[0-3]):(00|30)$")  # the form's 30-minute slots
TYPE_LABELS = {"wedding": "type_wedding", "conference": "type_conference", "party": "type_party",
               "hospitality": "type_hospitality", "other": "type_other"}
CAR_LABELS = {"lt50": "cars_lt50", "50_150": "cars_50_150", "150_300": "cars_150_300", "300": "cars_300"}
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
    if step in ("book_location", "help_location"):  # a typed place instead of a pin
        _save(conv, step, **{"loc_text" if step == "book_location" else "place_text": text[:160]})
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
    if inb.location and conv.step in ("book_location", "help_location"):
        _save(conv, conv.step, loc=inb.location)
        return _forward(inb, conv)
    return _prompt(inb, conv) if conv.step not in IDLE_STEPS else _start(inb, conv)


def handle_flow(inb: Inbound) -> None:
    """The completed booking form. Accepted while a booking is under way; a form that is incomplete or out of range is
    sent back, filled in with what was valid."""
    from ops.services import frontdesk

    conv = _arrive(inb)
    if conv is None or frontdesk.open_thread_for(inb.from_phone) is not None:
        return None  # people are answering this number: an old form changes nothing
    if conv.step not in (*FORM_BOOKING, "book_confirm"):
        return _prompt(inb, conv) if conv.step not in IDLE_STEPS else _start(inb, conv)
    answers, complete = clean_form(inb.flow_data or {}, today=_today())
    _save(conv, "book_form", **answers)
    if not complete:
        return _send_form(inb, conv, invalid=True)
    if conv.data.get("loc"):  # edited after the location was shared: straight back to the summary
        _save(conv, "book_confirm")
        return _prompt(inb, conv)
    return _forward(inb, conv)


def handle_button(inb: Inbound) -> None:
    from ops.services import frontdesk

    conv = _arrive(inb)
    if conv is None:
        return None
    _, action, *rest = (inb.button_payload or "").split(":", 2) + [""]
    value = rest[0]
    step = conv.step
    if action == "end":  # the customer ends their customer-service conversation
        frontdesk.end_thread_by_customer(inb.from_phone)
        _save(conv, "menu")
        return _menu(inb, conv, "frontdesk.support_ended")
    if action == "lang" and value in ("ar", "en"):
        _save(conv, "menu", lang=value)
        return _menu(inb, conv)
    if action == "menu":
        return _menu_choice(inb, conv, value)
    if action == "cancel":
        _reset(conv)
        return _menu(inb, conv, "frontdesk.cancelled")
    if action == "back" and step not in IDLE_STEPS:
        return _back(inb, conv)
    if action == "skip" and step == "book_location":
        _save(conv, step, loc=None, loc_skipped=True)
        return _forward(inb, conv)
    if action == "send" and step == "book_confirm":
        return _finish_booking(inb, conv)
    if action == "edit" and step == "book_confirm":
        _save(conv, _journey(conv)[0])
        return _prompt(inb, conv)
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
    """The step's answer is saved: go to the next question, or the booking summary after the last one."""
    steps = _journey(conv)
    position = steps.index(conv.step) if conv.step in steps else -1
    if position + 1 < len(steps):
        _save(conv, steps[position + 1])
        return _prompt(inb, conv)
    if conv.step.startswith("book_"):
        _save(conv, "book_confirm")
        return _prompt(inb, conv)
    return _prompt(inb, conv)


def _back(inb: Inbound, conv: Conversation) -> None:
    if conv.step == "book_confirm":
        _save(conv, _journey(conv)[-1])
        return _prompt(inb, conv)
    steps = _journey(conv)
    position = steps.index(conv.step) if conv.step in steps else 0
    if position == 0:
        _reset(conv)
        _save(conv, "menu")
        return _menu(inb, conv)
    _save(conv, steps[position - 1])
    return _prompt(inb, conv)


def _nav(conv: Conversation, *extra) -> list:
    """Back on every question, and Cancel from the second one on (on the first, Back already returns to the menu)."""
    first = conv.step in _journey(conv)[:1]
    return [*extra, ("desk:back", "back")] + ([] if first else [("desk:cancel", "cancel")])


def _progress(conv: Conversation) -> str:
    from messaging.catalogue import PROGRESS

    steps = _journey(conv)
    if conv.step not in steps or len(steps) == 1:
        return ""
    return PROGRESS[_lang(conv)].format(i=steps.index(conv.step) + 1, n=len(steps))


# --- steps -----------------------------------------------------------------------------------------------------------

def _start(inb: Inbound, conv: Conversation) -> None:
    held = _ticket_bindings(inb) if "lang" not in conv.data else []
    if held:  # a ticket holder chose a language when the ticket was issued
        _save(conv, "menu", lang=held[0].language)
    if "lang" not in conv.data:
        _save(conv, "lang")
        return _send(inb, conv, "frontdesk.welcome", buttons=[("desk:lang:ar", "lang_ar"), ("desk:lang:en", "lang_en")])
    _reset(conv)
    _save(conv, "menu")
    return _menu(inb, conv)


def _menu(inb: Inbound, conv: Conversation, template: str = "frontdesk.menu") -> None:
    """Always a list, so each option has a second line (ADR-0020 amendment)."""
    options = [("desk:menu:book", "menu_book"), ("desk:menu:help", "menu_help"), ("desk:menu:support", "menu_support")]
    if _has_ticket(inb):
        options.insert(0, ("desk:menu:request", "menu_request"))
    other = "en" if _lang(conv) == "ar" else "ar"
    options.append((f"desk:lang:{other}", f"menu_lang_{other}"))  # the other language, always one tap away
    return _send(inb, conv, template, buttons=options, ui={"kind": "list"})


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
        _send(inb, conv, template or "frontdesk.book_details", buttons=[("desk:cancel", "cancel")])
        return _send(inb, conv, "frontdesk.book_details_form")
    if step == "book_location":
        _send(inb, conv, "frontdesk.book_location", progress=progress,
              ui={"kind": "location", "cta_key": "location_cta"})
        return _send(inb, conv, "frontdesk.book_location_alt", buttons=_nav(conv, ("desk:skip", "skip")))
    if step == "book_confirm":
        return _summary(inb, conv)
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
    customer's language and today's date range; Edit and an incomplete form reopen it with the typed answers kept."""
    d, lang, today = conv.data, _lang(conv), _today()
    # Only the typed fields are filled in again: an empty or stale value in a list or the calendar could stop the form
    # from opening (the Flow JSON declares exactly these keys; a test keeps the two identical).
    data = form_data(lang, today) | {"init_name": d.get("name", ""), "init_place": d.get("place", ""),
                                     "init_notes": d.get("notes", "")}
    ui = {"kind": "flow", "flow_id": settings.WHATSAPP_BOOKING_FLOW_ID, "token": "sallimhum-booking",
          "cta_key": "flow_cta", "screen": "DETAILS", "data": data}
    template = "frontdesk.book_form_invalid" if invalid else "frontdesk.book_form"
    _send(inb, conv, template, progress="" if invalid else _progress(conv), ui=ui)
    return _send(inb, conv, "frontdesk.book_form_alt", buttons=_nav(conv))


def _summary(inb: Inbound, conv: Conversation) -> None:
    from messaging.catalogue import button_title, render_text

    d, lang = conv.data, _lang(conv)
    loc = d.get("loc")
    location = (loc.get("name") or loc.get("address") or render_text("frontdesk.location_shared", lang, {})) \
        if loc else (d.get("loc_text") or "—")
    return _send(inb, conv, "frontdesk.book_summary",
                 buttons=[("desk:send", "send"), ("desk:edit", "edit"), ("desk:cancel", "cancel")],
                 name=d.get("name", ""), type=button_title(TYPE_LABELS[d["type"]], lang), place=d.get("place", ""),
                 location=location, date=show_date(d.get("date", ""), lang),
                 start=show_time(d.get("start", ""), lang), end=show_time(d.get("end", ""), lang, d.get("start")),
                 cars=button_title(CAR_LABELS[d["cars"]], lang), notes=d.get("notes") or "—")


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


def _finish_booking(inb: Inbound, conv: Conversation) -> None:
    from ops.services import frontdesk

    booking = frontdesk.record_booking(inb.from_phone, _lang(conv), conv.data)
    _reset(conv)
    _save(conv, "menu")
    if booking is None:
        return _send(inb, conv, "frontdesk.book_limit")
    return _send(inb, conv, "frontdesk.book_sent", ref=booking.reference)


def _record_details(inb: Inbound, conv: Conversation, text: str) -> None:
    """The one-message booking: recorded as written, read where possible, then confirmed with what was understood."""
    from ops.services import frontdesk

    details = read_details(text, _today())
    if not details.pop("labelled") and len(text) < MIN_DETAILS:
        return _prompt(inb, conv, "frontdesk.book_details_again")
    booking = frontdesk.record_booking(inb.from_phone, _lang(conv), details)
    _reset(conv)
    if booking is None:
        _save(conv, "menu")
        return _send(inb, conv, "frontdesk.book_limit")
    _send(inb, conv, "frontdesk.book_received", ref=booking.reference, details=_understood(details, _lang(conv)))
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
             (chat_word("label_time", lang), f"{show_time(d['start'], lang)} – {show_time(d['end'], lang, d['start'])}"
              if d["end"] else show_time(d["start"], lang)),
             (chat_word("label_cars", lang), button_title(CAR_LABELS[d["cars"]], lang) if d["cars"] in CAR_LABELS
              else "—")]
    return "\n".join(f"{label}: {value}" for label, value in lines)


def _pin_booking(inb: Inbound, conv: Conversation) -> None:
    from ops.services import frontdesk

    frontdesk.add_booking_location(inb.from_phone, conv.data.get("booking_id"), inb.location)
    _reset(conv)
    _save(conv, "menu")
    return _send(inb, conv, "frontdesk.book_pin_thanks")


def _finish_car_help(inb: Inbound, conv: Conversation, plate: str) -> None:
    from ops.models import Venue
    from ops.services import frontdesk

    d = conv.data
    venue = Venue.objects.filter(pk=d.get("venue_id"), org=frontdesk.owner_org()).first() if d.get("venue_id") else None
    req = frontdesk.record_car_help(inb.from_phone, _lang(conv), venue=venue, place_text=d.get("place_text", ""),
                                    original_phone=d["original"], plate=plate, location=d.get("loc"))
    _reset(conv)
    _save(conv, "menu")
    return _send(inb, conv, "frontdesk.help_sent", ref=req.reference)


def _reset(conv: Conversation) -> None:
    """Back to idle; only the language, the reply counter and the last-message time are kept."""
    conv.step = "idle"
    conv.data = {k: v for k, v in conv.data.items() if k in ("lang", "_n", "_at")}
    conv.save(update_fields=["step", "data", "updated_at"])


# --- the booking form's data -----------------------------------------------------------------------------------------

def _today() -> date:
    from zoneinfo import ZoneInfo

    return timezone.now().astimezone(ZoneInfo(settings.DISPLAY_TIME_ZONE)).date()


def time_slots() -> list[str]:
    return [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 30)]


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
    for key in ("start", "end"):
        if TIME_SLOT.match(str(raw.get(key, ""))):
            answers[key] = raw[key]
    complete = all(answers.get(k) for k in ("name", "place", "type", "cars", "date", "start", "end"))
    return answers, complete


def maps_link(location: dict | None) -> str:
    if not location:
        return ""
    label = " ".join(x for x in (location.get("name"), location.get("address")) if x)
    link = f"https://www.google.com/maps?q={location['latitude']},{location['longitude']}"
    return f"📍 {label}\n{link}" if label else f"📍 {link}"
