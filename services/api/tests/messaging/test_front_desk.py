"""WhatsApp front desk (ADR-0020): language and menu, booking requests, phone-died car help, customer service with
replies from the app or the WhatsApp Business app. Synthetic numbers; WhatsApp results are SIMULATED."""

from datetime import timedelta

import pytest
from django.utils import timezone

from core.crypto import keyed_hash
from core.errors import DomainError
from messaging import inbound
from messaging.flows.front_desk import _today, parse_date
from messaging.models import MessageOutbox
from messaging.simulator import post_inbound
from ops.models import Alert, BookingRequest, CarHelpRequest, RetrievalRequest, SupportMessage, SupportThread
from ops.services import frontdesk
from tests.factories import open_shift
from tests.ops.intake_helpers import park
from tests.wa import say, share_location, tap

STRANGER = "+966551112233"
GUEST = "+966501234567"


def _out(phone):
    return MessageOutbox.objects.filter(to_phone_hash=keyed_hash(phone, "phone")).order_by("-id")


def _last(phone):
    return _out(phone).first()


def _payloads(row):
    return [b[0] for b in row.buttons]


def _choose_arabic(phone=STRANGER):
    say(phone, "مرحبًا سلّمهم")
    tap(phone, "desk:lang:ar")


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


# --- language and menu -----------------------------------------------------------------------------------------------

def test_a_new_number_is_welcomed_and_asked_for_a_language(db, world):
    say(STRANGER, "مرحبًا سلّمهم")
    row = _last(STRANGER)
    assert row.template == "frontdesk.welcome" and _payloads(row) == ["desk:lang:ar", "desk:lang:en"]


def test_after_the_language_the_menu_offers_booking_car_help_and_customer_service(db, world):
    say(STRANGER, "hello")
    tap(STRANGER, "desk:lang:en")
    row = _last(STRANGER)
    assert (row.template, row.language) == ("frontdesk.menu", "en")
    assert _payloads(row) == ["desk:menu:book", "desk:menu:help", "desk:menu:support"]


def test_the_language_is_remembered_and_menu_brings_the_menu_back(db, world):
    _choose_arabic()
    say(STRANGER, "القائمة")
    assert _last(STRANGER).template == "frontdesk.menu"
    say(STRANGER, "hi again")  # idle with a known language: straight to the menu
    assert _last(STRANGER).template == "frontdesk.menu" and _last(STRANGER).language == "ar"


def test_a_customer_with_a_ticket_also_gets_request_my_car_in_the_menu(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    say(GUEST, "menu")
    menu = _last(GUEST)
    assert menu.template == "frontdesk.menu"
    assert _payloads(menu) == ["desk:menu:request", "desk:menu:book", "desk:menu:help", "desk:menu:support"]  # a list
    tap(GUEST, "desk:menu:request")
    assert RetrievalRequest.objects.get(ticket=ticket).state == "QUEUED"


def test_a_ticket_holders_ordinary_message_still_reaches_the_project_team(ops):
    from ops.models import GuestMessage

    park(ops.valets[0], ops.event, GUEST)
    say(GUEST, "I left my bag in the car")
    assert GuestMessage.objects.filter(text="I left my bag in the car").exists()
    assert not MessageOutbox.objects.filter(template="frontdesk.welcome").exists()


# --- booking ---------------------------------------------------------------------------------------------------------

def _book(phone=STRANGER, notes="Need 6 valets"):
    _choose_arabic(phone)
    tap(phone, "desk:menu:book")
    say(phone, "Synthetic Organiser")
    tap(phone, "desk:type:wedding")
    say(phone, "Hall 7, synthetic street")
    share_location(phone)
    say(phone, "20 December")
    say(phone, "8 pm")
    say(phone, "1 am")
    tap(phone, "desk:cars:50_150")
    if notes:
        say(phone, notes)
    else:
        tap(phone, "desk:skip")


def test_a_booking_is_collected_step_by_step_confirmed_and_sent(db, world):
    _book()
    summary = _last(STRANGER)
    assert summary.template == "frontdesk.book_summary"
    assert _payloads(summary) == ["desk:send", "desk:edit", "desk:cancel"]
    assert summary.params["place"] == "Hall 7, synthetic street" and summary.params["cars"] == "50 – 150"
    assert summary.params["location"] == "Synthetic Hall"
    assert not BookingRequest.objects.exists()  # nothing is sent before the customer taps Send
    tap(STRANGER, "desk:send")
    booking = BookingRequest.objects.get()
    day = parse_date("20 December", _today())  # typed answers are read into a real date and times
    assert (booking.contact_name, booking.event_type, booking.place_text, booking.date_text, booking.start_text,
            booking.end_text, booking.cars_range, booking.notes, booking.status) == (
        "Synthetic Organiser", "wedding", "Hall 7, synthetic street", day.isoformat(), "20:00", "01:00", "50_150",
        "Need 6 valets", "NEW")
    assert (booking.latitude, booking.longitude, booking.location_name) == (24.7136, 46.6753, "Synthetic Hall")
    assert (booking.event_date, booking.ends_next_day) == (day, True)
    sent = _last(STRANGER)
    assert booking.org_id == world.org.id and sent.template == "frontdesk.book_sent"
    assert sent.params["ref"] == f"B-{booking.id}"


def test_skip_leaves_the_notes_empty_and_edit_offers_the_answers(db, world):
    _book(notes=None)
    assert _last(STRANGER).params["notes"] == "—"
    tap(STRANGER, "desk:edit")
    assert _last(STRANGER).template == "frontdesk.book_edit"
    assert not BookingRequest.objects.exists()


def test_typing_where_a_choice_is_expected_asks_to_choose_without_moving_on(db, world):
    _choose_arabic()
    tap(STRANGER, "desk:menu:book")
    say(STRANGER, "Synthetic Organiser")
    say(STRANGER, "a wedding")  # a choice from the list is expected here: the list is sent again
    assert _last(STRANGER).template == "frontdesk.book_type"
    assert not BookingRequest.objects.exists()
    tap(STRANGER, "desk:type:party")
    assert _last(STRANGER).template == "frontdesk.book_place"


# --- phone died: car help --------------------------------------------------------------------------------------------

def _car_help(phone, place_payload, original, plate):
    _choose_arabic(phone)
    tap(phone, "desk:menu:help")
    tap(phone, place_payload)
    say(phone, original)
    say(phone, plate)


def test_car_help_finds_the_ticket_alerts_the_supervisor_and_never_requests_the_car(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    _choose_arabic(STRANGER)
    tap(STRANGER, "desk:menu:help")
    places = _last(STRANGER)
    assert f"desk:place:{ops.event.venue_id}" in _payloads(places) and "desk:place:other" in _payloads(places)
    tap(STRANGER, f"desk:place:{ops.event.venue_id}")
    say(STRANGER, "12345")
    assert _last(STRANGER).template == "frontdesk.help_phone_invalid"
    say(STRANGER, "0501234567")
    say(STRANGER, ticket.vehicle_plate)
    req = CarHelpRequest.objects.get()
    assert (req.ticket_id, req.venue_id, req.status) == (ticket.id, ops.event.venue_id, "NEW")
    assert Alert.objects.filter(event=ops.event, kind="car_help", ticket=ticket).exists()
    assert not RetrievalRequest.objects.filter(ticket=ticket).exists()
    assert _last(STRANGER).template == "frontdesk.help_sent"


def test_car_help_without_a_match_is_still_recorded_for_the_team(ops):
    _choose_arabic()
    tap(STRANGER, "desk:menu:help")
    tap(STRANGER, "desk:place:other")
    assert [r.template for r in _out(STRANGER)[:2]] == ["frontdesk.help_location_alt", "frontdesk.help_location"]
    say(STRANGER, "Synthetic hall")
    say(STRANGER, "0509998877")
    say(STRANGER, "XYZ 9999")
    req = CarHelpRequest.objects.get()
    assert (req.ticket, req.venue, req.place_text, req.plate_text) == (None, None, "Synthetic hall", "XYZ 9999")


def test_a_supervisor_moves_the_ticket_to_the_new_number_after_checking_the_person(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    _car_help(STRANGER, f"desk:place:{ops.event.venue_id}", "0501234567", ticket.vehicle_plate)
    req = CarHelpRequest.objects.get()
    with pytest.raises(DomainError):
        frontdesk.move_ticket(ops.valets[1], req, "checked ID", identity_checked=True)
    frontdesk.move_ticket(ops.supervisor, req, "ID and car key checked at the pickup point", identity_checked=True)
    req.refresh_from_db()
    assert req.status == "MOVED" and req.resolved_by_id == ops.supervisor.id
    binding = ticket.bindings.get(revoked_at__isnull=True)
    assert binding.phone_hash == keyed_hash(STRANGER, "phone")  # the new number now holds the ticket
    tap(STRANGER, [b for b in MessageOutbox.objects.filter(binding=binding, template="guest.ticket").latest("id")
                   .buttons if b[1] == "request_car"][0][0])
    assert RetrievalRequest.objects.get(ticket=ticket).state in ("QUEUED", "OFFERED")


# --- customer service ------------------------------------------------------------------------------------------------

def test_customer_service_opens_a_conversation_and_the_bot_stays_quiet(db, world):
    _choose_arabic()
    tap(STRANGER, "desk:menu:support")
    thread = SupportThread.objects.get()
    assert thread.status == "OPEN" and _last(STRANGER).template == "frontdesk.support_open"
    say(STRANGER, "Do you work in Jeddah?")
    say(STRANGER, "And on Fridays?")
    assert list(thread.messages.values_list("source", "text")) == [
        ("CUSTOMER", "Do you work in Jeddah?"), ("CUSTOMER", "And on Fridays?")]
    sent = list(_out(STRANGER).values_list("template", flat=True))
    assert sent.count("frontdesk.support_received") == 1  # one acknowledgement, then people answer
    assert "frontdesk.menu" not in sent[:2]


def test_staff_reply_from_the_app_inside_the_customer_window_only(ops):
    _choose_arabic()
    tap(STRANGER, "desk:menu:support")
    say(STRANGER, "Do you work in Jeddah?")
    thread = SupportThread.objects.get()
    frontdesk.reply(ops.supervisor, thread, "Yes, every day.")
    row = _last(STRANGER)
    assert (row.template, row.params) == ("frontdesk.reply", {"text": "Yes, every day."})
    assert thread.messages.filter(source="APP", staff=ops.supervisor).exists()
    SupportThread.objects.filter(pk=thread.pk).update(last_inbound_at=timezone.now() - timedelta(hours=25))
    thread.refresh_from_db()
    with pytest.raises(DomainError, match="window_closed"):
        frontdesk.reply(ops.supervisor, thread, "Are you still there?")
    with pytest.raises(DomainError):
        frontdesk.reply(ops.valets[0], thread, "valets do not answer customer service")


def test_a_reply_sent_from_the_whatsapp_business_app_appears_in_the_conversation(db, world):
    _choose_arabic()
    tap(STRANGER, "desk:menu:support")
    echo = {"object": "whatsapp_business_account", "entry": [{"id": "WABA", "changes": [{"field": "smb_message_echoes",
            "value": {"messaging_product": "whatsapp", "metadata": {"display_phone_number": "966551989418",
                                                                     "phone_number_id": "123"},
                      "message_echoes": [{"from": "966551989418", "to": STRANGER.lstrip("+"), "id": "wamid.ECHO1",
                                          "timestamp": str(int(timezone.now().timestamp())), "type": "text",
                                          "text": {"body": "Hello, this is Sara from Sallimhum."}}]}}]}]}
    post_inbound(echo)
    post_inbound(echo)  # delivered twice: kept once
    inbound.process_inbox(timezone.now())
    thread = SupportThread.objects.get()
    assert list(thread.messages.filter(source="BUSINESS_APP").values_list("text", flat=True)) == [
        "Hello, this is Sara from Sallimhum."]


def test_closing_a_conversation_hands_the_number_back_to_the_bot(db, world):
    _choose_arabic()
    tap(STRANGER, "desk:menu:support")
    thread = SupportThread.objects.get()
    from ops.models import Role
    from tests.factories import make_staff

    admin = make_staff(world.org, Role.ADMIN)
    frontdesk.close_thread(admin, thread)
    say(STRANGER, "hello")
    assert _last(STRANGER).template == "frontdesk.menu"
    assert SupportMessage.objects.filter(thread=thread).count() == 0


# --- booking requests become projects --------------------------------------------------------------------------------

def test_an_admin_turns_a_booking_into_a_project_in_an_existing_or_new_place(ops):
    _book()
    tap(STRANGER, "desk:send")
    booking = BookingRequest.objects.get()
    with pytest.raises(DomainError):
        frontdesk.convert_booking(ops.supervisor, booking, venue=ops.event.venue, name="Wedding",
                                  starts_at=timezone.now())
    event = frontdesk.convert_booking(ops.admin, booking, venue=ops.event.venue, name="Wedding",
                                      starts_at=timezone.now())
    booking.refresh_from_db()
    assert (booking.status, booking.event_id, event.venue_id) == ("CONVERTED", event.id, ops.event.venue_id)
    _book(phone="+966551112244")
    tap("+966551112244", "desk:send")
    second = BookingRequest.objects.exclude(pk=booking.pk).get()
    event2 = frontdesk.convert_booking(ops.admin, second, new_place={"name": "Hall 7", "hooks": 120},
                                       name="Conference", starts_at=timezone.now())
    assert event2.venue.name == "Hall 7" and event2.venue.key_stations.get().hook_count == 120


# --- the API ---------------------------------------------------------------------------------------------------------

def _post(client, url, data=None):
    import uuid

    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def test_the_requests_api_scopes_by_role(ops):
    from core.models import AuditEvent
    from tests.console.conftest import login_as
    from tests.factories import make_event, make_staff

    _book()
    tap(STRANGER, "desk:send")
    ticket = park(ops.valets[0], ops.event, GUEST)
    _car_help("+966551112255", f"desk:place:{ops.event.venue_id}", "0501234567", ticket.vehicle_plate)
    _choose_arabic("+966551112266")
    tap("+966551112266", "desk:menu:support")
    admin, sup = login_as(ops.admin), login_as(ops.supervisor)
    assert admin.get("/api/requests/summary").json() == {"bookings_new": 1, "car_help_new": 1, "conversations_open": 1}
    assert sup.get("/api/requests/summary").json()["bookings_new"] == 0  # bookings are for admins
    assert sup.get("/api/requests/bookings").status_code == 403
    help_rows = sup.get("/api/requests/car-help").json()
    assert len(help_rows) == 1 and help_rows[0]["ticket"]["id"] == ticket.id and "•" in help_rows[0]["phone_masked"]
    other_sup = make_staff(ops.org, ops.supervisor.role, name="Elsewhere supervisor")
    from tests.factories import assign

    assign(make_event(org=ops.org, name="Other night"), other_sup)
    assert login_as(other_sup).get("/api/requests/car-help").json() == []  # not their project
    assert login_as(ops.valets[0]).get("/api/requests/summary").status_code == 403
    phone = _post(sup, f"/api/requests/car-help/{help_rows[0]['id']}/contact").json()["phone"]
    assert phone == "+966551112255"
    assert AuditEvent.objects.filter(action="frontdesk.contact_revealed").exists()


def test_a_conversation_is_answered_and_closed_through_the_api(ops):
    from tests.console.conftest import login_as

    _choose_arabic()
    tap(STRANGER, "desk:menu:support")
    say(STRANGER, "Do you work in Jeddah?")
    sup = login_as(ops.supervisor)
    thread_id = sup.get("/api/requests/conversations").json()[0]["id"]
    assert _post(sup, f"/api/requests/conversations/{thread_id}/reply", {"text": "Yes, every day."}).status_code == 200
    detail = sup.get(f"/api/requests/conversations/{thread_id}").json()
    assert [(m["source"], m["text"]) for m in detail["messages"]] == [
        ("CUSTOMER", "Do you work in Jeddah?"), ("APP", "Yes, every day.")]
    assert detail["window_open"] is True and detail["messages"][1]["staff_name"] == ops.supervisor.full_name
    assert _post(sup, f"/api/requests/conversations/{thread_id}/close").status_code == 200
    refused = _post(sup, f"/api/requests/conversations/{thread_id}/reply", {"text": "late"})
    assert refused.status_code == 409 and refused.json()["code"] == "conversation_closed"


def test_an_admin_converts_a_booking_through_the_api(ops):
    from tests.console.conftest import login_as

    _book()
    tap(STRANGER, "desk:send")
    admin = login_as(ops.admin)
    booking_id = admin.get("/api/requests/bookings").json()[0]["id"]
    assert _post(admin, f"/api/requests/bookings/{booking_id}/status", {"status": "CONTACTED"}).status_code == 200
    made = _post(admin, f"/api/requests/bookings/{booking_id}/convert",
                 {"name": "Wedding", "starts_at_local": "2026-12-20T20:00", "new_place_name": "Hall 7",
                  "new_place_hooks": 90})
    assert made.status_code == 200, made.json()
    row = admin.get("/api/requests/bookings").json()[0]
    assert (row["status"], row["event_id"]) == ("CONVERTED", made.json()["id"])


def test_the_front_desk_link_and_qr_use_the_public_number(ops, settings):
    from tests.console.conftest import login_as

    admin = login_as(ops.admin)
    settings.WHATSAPP_DISPLAY_NUMBER = ""
    assert admin.get("/api/front-desk").json()["link"] == ""
    settings.WHATSAPP_DISPLAY_NUMBER = "+966551989418"
    entry = admin.get("/api/front-desk").json()
    assert entry["link"].startswith("https://wa.me/966551989418?text=")
    assert entry["qr_svg_data_uri"].startswith("data:image/svg+xml")
    assert login_as(ops.supervisor).get("/api/front-desk").status_code == 403


def test_retention_empties_finished_front_desk_records(ops):
    from messaging.models import Conversation as BotState
    from ops.services import config, retention

    _book()
    tap(STRANGER, "desk:send")
    booking = BookingRequest.objects.get()
    frontdesk.set_booking_status(ops.admin, booking, "DECLINED")
    _choose_arabic("+966551112277")
    tap("+966551112277", "desk:menu:support")
    say("+966551112277", "a question")
    thread = SupportThread.objects.get()
    frontdesk.close_thread(ops.admin, thread)
    open_booking_phone = "+966551112288"
    _book(phone=open_booking_phone)
    tap(open_booking_phone, "desk:send")  # still NEW: kept whatever its age
    config.update_retention(ops.admin, ops.org, {"guest_contact": 30})
    later = timezone.now() + timedelta(days=31)
    result = retention.apply(ops.admin, ops.org, now=later)
    booking.refresh_from_db()
    assert booking.phone_hash == "" and booking.contact_name == "redacted" and booking.notes == ""
    assert BookingRequest.objects.get(phone_hash=keyed_hash(open_booking_phone, "phone")).contact_name != "redacted"
    assert not SupportMessage.objects.filter(thread=thread).exists()
    thread.refresh_from_db()
    assert thread.phone_hash == ""
    assert not BotState.objects.filter(party_key=f"guest:{keyed_hash(STRANGER, 'phone')}").exists()
    assert result["front_desk"] >= 2
