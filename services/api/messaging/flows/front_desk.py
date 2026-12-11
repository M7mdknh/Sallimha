"""The WhatsApp front desk conversation (ADR-0020): language, menu, booking, phone-died car help, customer service.

State per number lives in messaging.Conversation (step + data). Every reply answers the customer who just wrote, so it
is a session message. Payloads are plain `desk:<action>[:<value>]` choices: they carry no credential, and anything
that touches a car goes through a ticket binding (Request my car) or a supervisor (phone died)."""

from datetime import timedelta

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
TEXT_STEPS = {"book_name": ("name", "book_type"), "book_place": ("place", "book_date"),
              "book_date": ("date", "book_start"), "book_start": ("start", "book_end"),
              "book_end": ("end", "book_cars")}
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


def _send(inb: Inbound, conv: Conversation, template: str, buttons=(), **params) -> None:
    n = conv.data.get("_n", 0) + 1  # several replies to one inbound message stay distinct
    conv.data = {**conv.data, "_n": n}
    conv.save(update_fields=["data", "updated_at"])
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
        first = not thread.messages.exists()
        if text and frontdesk.add_customer_message(thread, text, inb.provider_message_id, inb.timestamp) and first:
            _send(inb, conv, "frontdesk.support_received")
        return None
    if conv.step in TEXT_STEPS and text:
        field, following = TEXT_STEPS[conv.step]
        _save(conv, following, **{field: text[:160]})
        return _prompt(inb, conv)
    if conv.step == "book_notes" and text:
        _save(conv, "book_confirm", notes=text[:500])
        return _prompt(inb, conv)
    if conv.step == "help_place_text" and text:
        _save(conv, "help_phone", venue_id=None, place_text=text[:160])
        return _prompt(inb, conv)
    if conv.step == "help_phone":
        try:
            phone = parse_phone(text).e164
        except PhoneInvalid:
            return _send(inb, conv, "frontdesk.help_phone_invalid")
        _save(conv, "help_plate", original=phone)
        return _prompt(inb, conv)
    if conv.step == "help_plate" and text:
        return _finish_car_help(inb, conv, text[:40])
    if conv.step in IDLE_STEPS:
        return _start(inb, conv)  # welcome again, or the menu
    return _send(inb, conv, "frontdesk.choose")  # a choice is expected here


def handle_button(inb: Inbound) -> None:
    conv = _arrive(inb)
    if conv is None:
        return None
    _, action, *rest = (inb.button_payload or "").split(":", 2) + [""]
    value = rest[0]
    if action == "lang" and value in ("ar", "en"):
        _save(conv, "menu", lang=value)
        return _menu(inb, conv)
    if action == "menu":
        return _menu_choice(inb, conv, value)
    if action == "type" and conv.step == "book_type" and value in TYPE_LABELS:
        _save(conv, "book_place", type=value)
        return _prompt(inb, conv)
    if action == "cars" and conv.step == "book_cars" and value in CAR_LABELS:
        _save(conv, "book_notes", cars=value)
        return _prompt(inb, conv)
    if action == "skip" and conv.step == "book_notes":
        _save(conv, "book_confirm", notes="")
        return _prompt(inb, conv)
    if action == "send" and conv.step == "book_confirm":
        return _finish_booking(inb, conv)
    if action == "restart" and conv.step == "book_confirm":
        _save(conv, "book_name")
        return _prompt(inb, conv)
    if action == "place" and conv.step == "help_place":
        if value == "other":
            _save(conv, "help_place_text")
            return _prompt(inb, conv)
        if value.isdigit():
            _save(conv, "help_phone", venue_id=int(value), place_text="")
            return _prompt(inb, conv)
    return _send(inb, conv, "frontdesk.choose")


# --- steps -----------------------------------------------------------------------------------------------------------

def _start(inb: Inbound, conv: Conversation) -> None:
    held = _ticket_bindings(inb) if "lang" not in conv.data else []
    if held:  # a ticket holder chose a language when the ticket was issued
        _save(conv, "menu", lang=held[0].language)
    if "lang" not in conv.data:
        _save(conv, "lang")
        return _send(inb, conv, "frontdesk.welcome", buttons=[("desk:lang:ar", "lang_ar"), ("desk:lang:en", "lang_en")])
    _save(conv, "menu")
    return _menu(inb, conv)


def _menu(inb: Inbound, conv: Conversation) -> None:
    options = [("desk:menu:book", "menu_book"), ("desk:menu:help", "menu_help"), ("desk:menu:support", "menu_support")]
    if _has_ticket(inb):
        options.insert(0, ("desk:menu:request", "request_car"))  # four options: sent as a list
    return _send(inb, conv, "frontdesk.menu", buttons=options)


def _menu_choice(inb: Inbound, conv: Conversation, value: str) -> None:
    from messaging.flows import guest
    from ops.services import frontdesk

    if value == "request":
        _save(conv, "idle")
        return guest.request_for_sender(inb)
    if value == "book":
        _save(conv, "book_name")
        return _prompt(inb, conv)
    if value == "help":
        _save(conv, "help_place")
        return _prompt(inb, conv)
    if value == "support":
        _save(conv, "idle")
        frontdesk.open_thread(inb.from_phone, _lang(conv), customer_wrote=True)
        return _send(inb, conv, "frontdesk.support_open")
    return _send(inb, conv, "frontdesk.choose")


def _prompt(inb: Inbound, conv: Conversation) -> None:
    step = conv.step
    if step == "book_type":
        return _send(inb, conv, "frontdesk.book_type",
                     buttons=[(f"desk:type:{k}", label) for k, label in TYPE_LABELS.items()])
    if step == "book_cars":
        return _send(inb, conv, "frontdesk.book_cars",
                     buttons=[(f"desk:cars:{k}", label) for k, label in CAR_LABELS.items()])
    if step == "book_notes":
        return _send(inb, conv, "frontdesk.book_notes", buttons=[("desk:skip", "skip")])
    if step == "book_confirm":
        return _summary(inb, conv)
    if step == "help_place":
        return _place_choices(inb, conv)
    simple = {"book_name": "frontdesk.book_name", "book_place": "frontdesk.book_place",
              "book_date": "frontdesk.book_date", "book_start": "frontdesk.book_start",
              "book_end": "frontdesk.book_end", "help_place_text": "frontdesk.help_place_type",
              "help_phone": "frontdesk.help_phone", "help_plate": "frontdesk.help_plate"}
    return _send(inb, conv, simple[step])


def _summary(inb: Inbound, conv: Conversation) -> None:
    from messaging.catalogue import button_title

    d, lang = conv.data, _lang(conv)
    return _send(inb, conv, "frontdesk.book_summary", buttons=[("desk:send", "send"), ("desk:restart", "restart")],
                 name=d.get("name", ""), type=button_title(TYPE_LABELS[d["type"]], lang), place=d.get("place", ""),
                 date=d.get("date", ""), start=d.get("start", ""), end=d.get("end", ""),
                 cars=button_title(CAR_LABELS[d["cars"]], lang), notes=d.get("notes") or "—")


def _place_choices(inb: Inbound, conv: Conversation) -> None:
    """Places running a project now (at most nine), and "Another place" to type it."""
    from ops.models import Event, Venue
    from ops.services.frontdesk import owner_org

    venues = (Venue.objects.filter(org=owner_org(), events__status=Event.Status.OPEN).distinct().order_by("name")[:9])
    buttons = [(f"desk:place:{v.id}", "place_choice", {"place": v.name}) for v in venues]
    buttons.append(("desk:place:other", "place_other"))
    return _send(inb, conv, "frontdesk.help_place", buttons=buttons)


def _finish_booking(inb: Inbound, conv: Conversation) -> None:
    from ops.services import frontdesk

    booking = frontdesk.record_booking(inb.from_phone, _lang(conv), conv.data)
    _reset(conv)
    return _send(inb, conv, "frontdesk.book_sent" if booking is not None else "frontdesk.book_limit")


def _finish_car_help(inb: Inbound, conv: Conversation, plate: str) -> None:
    from ops.models import Venue
    from ops.services import frontdesk

    d = conv.data
    venue = Venue.objects.filter(pk=d.get("venue_id"), org=frontdesk.owner_org()).first() if d.get("venue_id") else None
    frontdesk.record_car_help(inb.from_phone, _lang(conv), venue=venue, place_text=d.get("place_text", ""),
                              original_phone=d["original"], plate=plate)
    _reset(conv)
    return _send(inb, conv, "frontdesk.help_sent")


def _reset(conv: Conversation) -> None:
    """Back to idle; only the language (and the reply counter) are kept."""
    conv.step = "idle"
    conv.data = {k: v for k, v in conv.data.items() if k in ("lang", "_n")}
    conv.save(update_fields=["step", "data", "updated_at"])
