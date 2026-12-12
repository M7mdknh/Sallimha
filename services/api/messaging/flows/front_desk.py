"""The WhatsApp front desk conversation (ADR-0020 and its amendment): language, menu, booking, phone-off car help,
customer service.

State per number lives in messaging.Conversation (step + data). Every reply answers the customer who just wrote, so it
is a session message. Payloads are plain `desk:<action>[:<value>]` choices: they carry no credential, and anything
that touches a car goes through a ticket binding (Request my car) or a supervisor (phone off).

Each journey is an ordered list of steps. Every question shows its progress and has Back (the previous question, or
the menu from the first) and Cancel (the menu). Booking uses the WhatsApp Flow form when WHATSAPP_BOOKING_FLOW_ID is
set, otherwise one chat question at a time. A place the customer types is followed by a request for its location.

In the chat (ADR-0020 amendment, 2026-12-12) the date and times are lists to tap, with typed answers understood in
Arabic or English; the summary's Edit changes one answer and returns to the summary."""

import re
from datetime import date, timedelta

from django.conf import settings
from django.utils import timezone

from core.crypto import keyed_hash
from core.phone import PhoneInvalid, parse_phone
from messaging import outbox
from messaging.models import Conversation
from messaging.parse import Inbound

# For anyone: "menu" in both languages. Without a ticket, greetings and the ready message also open the menu; a
# ticket holder's greeting still reaches their project team (ADR-0020).
TICKET_MENU_WORDS = {"menu", "القائمة", "قائمة"}
MENU_WORDS = TICKET_MENU_WORDS | {"start", "ابدأ", "مرحبا", "مرحبًا", "مرحبا سلمهم", "مرحبًا سلّمهم", "مرحبا سلّمهم",
                                  "hi", "hello"}
IDLE_STEPS = ("idle", "lang", "menu")
EXPIRY = timedelta(hours=24)
# Journeys. Booking through the form: the form, then the location. Through the chat: one question per step.
FORM_BOOKING = ("book_form", "book_location")
CHAT_BOOKING = ("book_name", "book_type", "book_place", "book_location", "book_date", "book_start", "book_end",
                "book_cars", "book_notes")
TEXT_FIELDS = {"book_name": "name", "book_place": "place"}
MAX_PLACES = 7  # list rows: places + "Another place" + Back + Cancel ≤ 10 (WhatsApp)
TIME_SLOT = re.compile(r"^([01]\d|2[0-3]):(00|30)$")  # the form's 30-minute slots
TIME_VALUE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")  # any time chosen or typed in the chat
DATE_DAYS = 8  # today and the next seven: 8 rows + Back + Cancel = WhatsApp's 10
# Start times offered by type of event (8 rows); any other time can be typed.
START_TIMES = {"conference": (7, 8, 9, 10, 14, 16, 18, 20), "wedding": tuple(range(16, 24)),
               "party": tuple(range(16, 24))}
OTHER_START_TIMES = (10, 12, 14, 16, 18, 20, 21, 22)
END_HOURS = (2, 3, 4, 5, 6, 8, 12)  # the end is offered as a duration from the start
# Edit from the summary: the question it opens and the one after which it returns to the summary.
FIX_STEPS = {"name": ("book_name", "book_name"), "type": ("book_type", "book_type"),
             "place": ("book_place", "book_location"), "date": ("book_date", "book_date"),
             "time": ("book_start", "book_end"), "cars": ("book_cars", "book_cars"),
             "notes": ("book_notes", "book_notes")}
TYPE_LABELS = {"wedding": "type_wedding", "conference": "type_conference", "party": "type_party",
               "hospitality": "type_hospitality", "other": "type_other"}
CAR_LABELS = {"lt50": "cars_lt50", "50_150": "cars_50_150", "150_300": "cars_150_300", "300": "cars_300"}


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
    thread = frontdesk.open_thread_for(inb.from_phone)
    if thread is not None:  # people are answering this number: keep what they said, stay quiet
        return _to_thread(inb, conv, thread, text)
    step = conv.step
    if not text:
        return _prompt(inb, conv) if step not in IDLE_STEPS else _start(inb, conv)
    if step in TEXT_FIELDS:
        _save(conv, step, **{TEXT_FIELDS[step]: text[:160]})
        return _forward(inb, conv)
    if step == "book_notes":
        _save(conv, step, notes=text[:500])
        return _forward(inb, conv)
    if step == "book_date":
        day = parse_date(text, _today())
        if day is None:
            return _prompt(inb, conv, "frontdesk.book_date_invalid")
        _save(conv, step, date=day.isoformat())
        return _forward(inb, conv)
    if step == "book_start":
        value, unclear = parse_time(text)
        if value is None:
            return _prompt(inb, conv, "frontdesk.book_time_invalid")
        if unclear:  # 8:30: morning or evening?
            return _start_period(inb, conv, value)
        _save(conv, step, start=value)
        return _forward(inb, conv)
    if step == "book_end":
        value, unclear = parse_time(text)
        if value is not None and unclear:
            value = _after(conv.data.get("start", ""), value)
        if value is None or value == conv.data.get("start"):
            return _prompt(inb, conv, "frontdesk.book_time_invalid")
        _save(conv, step, end=value)
        return _forward(inb, conv)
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
    thread = frontdesk.open_thread_for(inb.from_phone)
    if thread is not None:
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
    if action == "back" and step == "book_edit":
        _save(conv, "book_confirm")
        return _prompt(inb, conv)
    if action == "back" and step not in IDLE_STEPS:
        return _back(inb, conv)
    if action == "type" and step == "book_type" and value in TYPE_LABELS:
        _save(conv, step, type=value)
        return _forward(inb, conv)
    if action == "cars" and step == "book_cars" and value in CAR_LABELS:
        _save(conv, step, cars=value)
        return _forward(inb, conv)
    if action == "skip" and step == "book_notes":
        _save(conv, step, notes="")
        return _forward(inb, conv)
    if action == "skip" and step == "book_location":
        _save(conv, step, loc=None, loc_skipped=True)
        return _forward(inb, conv)
    if action == "date" and step == "book_date":
        try:
            day = date.fromisoformat(value)
        except ValueError:
            day = None
        today = _today()
        if day is not None and today <= day < today + timedelta(days=DATE_DAYS):
            _save(conv, step, date=day.isoformat())
            return _forward(inb, conv)
    if action == "start" and step == "book_start" and TIME_VALUE.match(value):
        _save(conv, step, start=value)
        return _forward(inb, conv)
    if action == "until" and step == "book_end" and TIME_VALUE.match(value) and value != conv.data.get("start"):
        _save(conv, step, end=value)
        return _forward(inb, conv)
    if action == "fix" and step == "book_edit" and value in FIX_STEPS:
        first, last = FIX_STEPS[value]
        _save(conv, first, _fix=[first, last])
        return _prompt(inb, conv)
    if action == "send" and step == "book_confirm":
        return _finish_booking(inb, conv)
    if action == "edit" and step == "book_confirm":
        _save(conv, _journey(conv)[0] if _form_booking() else "book_edit")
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
    fix = conv.data.get("_fix")
    if fix and conv.step == fix[1]:  # the changed answer is in: back to the summary
        return _to_summary(inb, conv)
    steps = _journey(conv)
    position = steps.index(conv.step) if conv.step in steps else -1
    if position + 1 < len(steps):
        _save(conv, steps[position + 1])
        return _prompt(inb, conv)
    if conv.step.startswith("book_"):
        _save(conv, "book_confirm")
        return _prompt(inb, conv)
    return _prompt(inb, conv)


def _to_summary(inb: Inbound, conv: Conversation) -> None:
    conv.data = {k: v for k, v in conv.data.items() if k != "_fix"}
    _save(conv, "book_confirm")
    return _prompt(inb, conv)


def _back(inb: Inbound, conv: Conversation) -> None:
    fix = conv.data.get("_fix")
    if fix and conv.step == fix[0]:  # changing one answer: Back keeps the old one
        return _to_summary(inb, conv)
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
    first = conv.step in _journey(conv)[:1] and not conv.data.get("_fix")
    return [*extra, ("desk:back", "back")] + ([] if first else [("desk:cancel", "cancel")])


def _progress(conv: Conversation) -> str:
    from messaging.catalogue import PROGRESS

    steps = _journey(conv)
    if conv.step not in steps or conv.data.get("_fix"):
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
    return _send(inb, conv, template, buttons=options, ui={"kind": "list"})


def _menu_choice(inb: Inbound, conv: Conversation, value: str) -> None:
    from messaging.flows import guest
    from ops.services import frontdesk

    _reset(conv)
    if value == "request":
        _save(conv, "idle")
        return guest.request_for_sender(inb)
    if value == "book":
        _save(conv, "book_form" if _form_booking() else "book_name")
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
    """Asks the current question; `template` replaces its wording (a typed answer that could not be read)."""
    step, progress = conv.step, _progress(conv)
    if step == "book_form":
        return _send_form(inb, conv)
    if step == "book_date":
        return _send(inb, conv, template or "frontdesk.book_date", progress=progress, ui={"kind": "list"},
                     buttons=_nav(conv, *_date_rows(_lang(conv))))
    if step == "book_start":
        return _send(inb, conv, template or "frontdesk.book_start", progress=progress, ui={"kind": "list"},
                     buttons=_nav(conv, *_start_rows(conv)))
    if step == "book_end":
        return _send(inb, conv, template or "frontdesk.book_end", progress=progress, ui={"kind": "list"},
                     start=show_time(conv.data.get("start", ""), _lang(conv)), buttons=_nav(conv, *_end_rows(conv)))
    if step == "book_edit":
        return _send(inb, conv, "frontdesk.book_edit", ui={"kind": "list"},
                     buttons=[*_fix_rows(conv), ("desk:back", "back")])
    if step == "book_type":
        return _send(inb, conv, "frontdesk.book_type", progress=progress, ui={"kind": "list"},
                     buttons=_nav(conv, *[(f"desk:type:{k}", label) for k, label in TYPE_LABELS.items()]))
    if step == "book_cars":
        return _send(inb, conv, "frontdesk.book_cars", progress=progress, ui={"kind": "list"},
                     buttons=_nav(conv, *[(f"desk:cars:{k}", label) for k, label in CAR_LABELS.items()]))
    if step == "book_notes":
        return _send(inb, conv, "frontdesk.book_notes", progress=progress, buttons=_nav(conv, ("desk:skip", "skip")))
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
    simple = {"book_name": "frontdesk.book_name", "book_place": "frontdesk.book_place",
              "help_phone": "frontdesk.help_phone", "help_plate": "frontdesk.help_plate"}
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


def _choice(payload: str, title: str, desc: str = "") -> tuple:
    return (payload, "choice", {"title": title[:24], "desc": desc[:72]})


def _date_rows(lang: str) -> list:
    from messaging.catalogue import chat_word

    today, rows = _today(), []
    for i in range(DATE_DAYS):
        day = today + timedelta(days=i)
        desc = chat_word("today", lang) if i == 0 else chat_word("tomorrow", lang) if i == 1 else ""
        rows.append(_choice(f"desk:date:{day.isoformat()}", show_date(day.isoformat(), lang, year=False), desc))
    return rows


def _start_rows(conv: Conversation) -> list:
    hours = START_TIMES.get(conv.data.get("type"), OTHER_START_TIMES)
    return [_choice(f"desk:start:{h:02d}:00", show_time(f"{h:02d}:00", _lang(conv))) for h in hours]


def _hours(n: int, lang: str) -> str:
    if lang == "en":
        return f"{n} hours"
    return "ساعتان" if n == 2 else f"{n} ساعات" if n <= 10 else f"{n} ساعة"


def _end_rows(conv: Conversation) -> list:
    from messaging.catalogue import chat_word

    start, lang = conv.data.get("start", ""), _lang(conv)
    if not TIME_VALUE.match(start):
        return []
    hour, minute = (int(x) for x in start.split(":"))
    rows = []
    for n in END_HOURS:
        end = f"{(hour + n) % 24:02d}:{minute:02d}"
        desc = _hours(n, lang) + (f" · {chat_word('next_day', lang)}" if end <= start else "")
        rows.append(_choice(f"desk:until:{end}", show_time(end, lang), desc))
    return rows


def _fix_rows(conv: Conversation) -> list:
    from messaging.catalogue import button_title, chat_word

    d, lang = conv.data, _lang(conv)
    current = {"name": d.get("name", ""), "type": button_title(TYPE_LABELS[d["type"]], lang) if d.get("type") else "",
               "place": d.get("place", ""), "date": show_date(d.get("date", ""), lang),
               "time": f"{show_time(d.get('start', ''), lang)} – {show_time(d.get('end', ''), lang)}",
               "cars": button_title(CAR_LABELS[d["cars"]], lang) if d.get("cars") else "",
               "notes": d.get("notes") or "—"}
    return [_choice(f"desk:fix:{k}", chat_word(f"fix_{k}", lang), current[k]) for k in FIX_STEPS]


def _start_period(inb: Inbound, conv: Conversation, value: str) -> None:
    """A typed start such as "8:30": two buttons, 8:30 am and 8:30 pm (12 means 12 am or 12 pm)."""
    hour, minute = (int(x) for x in value.split(":"))
    am, pm = f"{hour % 12:02d}:{minute:02d}", f"{hour % 12 + 12:02d}:{minute:02d}"
    lang = _lang(conv)
    return _send(inb, conv, "frontdesk.book_start_period", progress=_progress(conv),
                 buttons=[_choice(f"desk:start:{am}", show_time(am, lang)),
                          _choice(f"desk:start:{pm}", show_time(pm, lang)), ("desk:back", "back")])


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


MONTHS = {"ar": ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
                 "ديسمبر"),
          "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                 "November", "December")}
WEEKDAYS = {"ar": ("الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"),
            "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")}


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


# --- typed dates and times in the chat --------------------------------------------------------------------------------

_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789:")
_MARKS = re.compile("[ً-ْـ]")  # Arabic short vowels and the tatweel
_ALEF = str.maketrans("أإآ", "ااا")


def _plain(text: str) -> str:
    """Western digits, no short vowels, one kind of alef, lower case, single spaces."""
    text = _MARKS.sub("", (text or "").translate(_DIGITS)).translate(_ALEF).lower()
    return " ".join(text.split())


_RELATIVE_DAYS = {"اليوم": 0, "today": 0, "بكرة": 1, "بكره": 1, "غدا": 1, "الغد": 1, "tomorrow": 1,
                  "بعد بكرة": 2, "بعد بكره": 2, "بعد غد": 2, "day after tomorrow": 2}
_MONTH_NAMES = {_plain(name): i + 1 for names in MONTHS.values() for i, name in enumerate(names)}
_MONTH_NAMES |= {name[:3].lower(): i + 1 for i, name in enumerate(MONTHS["en"])}


def parse_date(text: str, today: date) -> date | None:
    """A date the customer typed: "اليوم", "بكرة", "25/12" (day first), "25-12-2026", "2026-12-25", "20 ديسمبر",
    "Dec 20". Without a year, the next such day. Only today up to a year ahead counts (Gregorian, as the form)."""
    t = _plain(text)
    if t in _RELATIVE_DAYS:
        return today + timedelta(days=_RELATIVE_DAYS[t])
    year = None
    if m := re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", t):
        year, month, day = (int(x) for x in m.groups())
    elif m := re.fullmatch(r"(\d{1,2})[-/.](\d{1,2})(?:[-/.](\d{4}|\d{2}))?", t):
        day, month = int(m[1]), int(m[2])
        year = int(m[3]) + (2000 if len(m[3]) == 2 else 0) if m[3] else None
    elif (m := re.fullmatch(r"(\d{1,2}) ([^\d\s,]+)(?:,? (\d{4}))?", t)) and m[2] in _MONTH_NAMES:
        day, month, year = int(m[1]), _MONTH_NAMES[m[2]], int(m[3]) if m[3] else None
    elif (m := re.fullmatch(r"([^\d\s,]+) (\d{1,2})(?:,? (\d{4}))?", t)) and m[1] in _MONTH_NAMES:
        month, day, year = _MONTH_NAMES[m[1]], int(m[2]), int(m[3]) if m[3] else None
    else:
        return None
    try:
        found = date(year or today.year, month, day)
        if year is None and found < today:
            found = date(today.year + 1, month, day)
    except ValueError:
        return None
    return found if today <= found <= today + timedelta(days=366) else None


_AM = {"ص", "صباحا", "صباح", "الصبح", "الصباح", "صبحا", "فجرا", "الفجر", "am", "a.m.", "a.m"}
_PM = {"م", "مساء", "مساءا", "المساء", "ليلا", "بالليل", "الليل", "عصرا", "العصر", "ظهرا", "الظهر", "مغربا", "المغرب",
       "عشاء", "العشاء", "بعد الظهر", "pm", "p.m.", "p.m"}
_HALF = {"ونص": 30, "ونصف": 30, "و نص": 30, "و نصف": 30, "وربع": 15, "و ربع": 15}
_TIME = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*(ونص|ونصف|و نص|و نصف|وربع|و ربع)?\s*([^\d:]*)")


def parse_time(text: str) -> tuple[str | None, bool]:
    """A time the customer typed: ("HH:MM", unclear). "8:30 م", "٨ مساءً", "8 ونص م", "8pm", "20:30" and "08:00" are
    clear; "8:30" alone is unclear (morning or evening). (None, False) when it cannot be read."""
    t = _plain(text)
    if t in ("منتصف الليل", "midnight"):
        return "00:00", False
    if t in ("الظهر", "noon"):
        return "12:00", False
    m = _TIME.fullmatch(t)
    if not m:
        return None, False
    hour, minute, marker = int(m[1]), int(m[2] or 0), m[4].strip()
    if m[3]:
        if m[2]:
            return None, False
        minute = _HALF[m[3]]
    if minute > 59 or (marker and marker not in _AM | _PM):
        return None, False
    if marker:
        if not 1 <= hour <= 12:
            return None, False
        hour = hour % 12 + (12 if marker in _PM else 0)
        return f"{hour:02d}:{minute:02d}", False
    if hour > 23:
        return None, False
    clear = hour == 0 or hour >= 13 or m[1].startswith("0")
    return f"{hour:02d}:{minute:02d}", not clear


def _after(start: str, value: str) -> str:
    """An end typed without am or pm: whichever of the two is next after the start."""
    if not TIME_VALUE.match(start or ""):
        return value
    hour, minute = (int(x) for x in value.split(":"))
    begin = int(start[:2]) * 60 + int(start[3:])
    options = [(h % 24) * 60 + minute for h in (hour % 12, hour % 12 + 12)]
    best = min(options, key=lambda v: (v - begin) % 1440 or 1440)
    return f"{best // 60:02d}:{best % 60:02d}"
