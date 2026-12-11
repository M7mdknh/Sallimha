"""Fixes from the pre-push review of the front desk (ADR-0020) and related changes. Each test reproduces a reviewed
defect. Synthetic numbers; WhatsApp results are SIMULATED."""

import time
import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from core.crypto import keyed_hash
from core.errors import DomainError
from messaging import inbound
from messaging.models import Conversation, MessageOutbox
from messaging.simulator import build_message_payload, post_inbound
from ops.models import Alert, BookingRequest, CarHelpRequest, GuestMessage, Role, SupportThread
from ops.services import frontdesk
from tests.factories import make_event, make_staff, open_shift
from tests.ops.intake_helpers import park
from tests.wa import say, tap

STRANGER = "+966551113344"
GUEST = "+966501234567"


def _out(phone):
    return MessageOutbox.objects.filter(to_phone_hash=keyed_hash(phone, "phone")).order_by("-id")


def _last(phone):
    return _out(phone).first()


def _say_at(phone, text, when):
    post_inbound(build_message_payload(from_phone=phone, text=text, timestamp=int(when.timestamp())))
    inbound.process_inbox(timezone.now())


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def _arabic(phone=STRANGER):
    say(phone, "مرحبًا سلّمهم")
    tap(phone, "desk:lang:ar")


# --- conversation rules ----------------------------------------------------------------------------------------------

def test_an_unfinished_booking_really_expires_after_a_day_of_silence(db, world):
    start = timezone.now() - timedelta(days=3)
    _say_at(STRANGER, "مرحبًا سلّمهم", start)
    tap(STRANGER, "desk:lang:ar")
    tap(STRANGER, "desk:menu:book")
    Conversation.objects.filter(party_key=f"guest:{keyed_hash(STRANGER, 'phone')}").update(
        updated_at=start, last_inbound_at=start, data={"lang": "ar", "_at": start.isoformat()})
    _say_at(STRANGER, "hi", timezone.now())  # days later: not taken as the contact name
    assert _last(STRANGER).template == "frontdesk.menu"


def test_the_ready_message_restarts_the_menu_from_any_step(db, world):
    _arabic()
    tap(STRANGER, "desk:menu:book")
    say(STRANGER, "مرحبًا سلّمهم")
    assert _last(STRANGER).template == "frontdesk.menu"


def test_a_ticket_holder_can_complete_a_booking_through_the_menu(ops):
    park(ops.valets[0], ops.event, GUEST)
    say(GUEST, "menu")
    tap(GUEST, "desk:menu:book")
    say(GUEST, "Synthetic Organiser")
    assert _last(GUEST).template == "frontdesk.book_type"
    assert not GuestMessage.objects.filter(text="Synthetic Organiser").exists()


def test_a_ticket_holder_in_customer_service_writes_into_the_conversation(ops):
    park(ops.valets[0], ops.event, GUEST)
    say(GUEST, "menu")
    tap(GUEST, "desk:menu:support")
    say(GUEST, "Can I extend my stay?")
    thread = SupportThread.objects.get()
    assert thread.messages.filter(text="Can I extend my stay?").exists()
    assert not Alert.objects.filter(kind="guest_help").exists()


def test_a_ticket_holders_greeting_reaches_the_project_team_not_the_menu(ops):
    park(ops.valets[0], ops.event, GUEST)
    say(GUEST, "مرحبا")
    assert GuestMessage.objects.filter(text="مرحبا").exists()
    assert not MessageOutbox.objects.filter(template="frontdesk.menu").exists()


def test_a_sender_without_a_phone_number_is_ignored_safely(db, world):
    payload = build_message_payload(from_phone=None, from_user_id="SA.USERNAME.1", text="hello")
    post_inbound(payload)
    post_inbound(build_message_payload(from_phone=None, from_user_id="SA.USERNAME.2", text="hello"))
    inbound.process_inbox(timezone.now())
    assert not Conversation.objects.filter(party_key=f"guest:{keyed_hash(None, 'phone')}").exists()
    assert not MessageOutbox.objects.exists()


# --- customer service ------------------------------------------------------------------------------------------------

def _echo(phone, text, wamid):
    return {"object": "whatsapp_business_account", "entry": [{"id": "WABA", "changes": [{
        "field": "smb_message_echoes", "value": {"messaging_product": "whatsapp", "message_echoes": [{
            "from": "966551989418", "to": phone.lstrip("+"), "id": wamid, "type": "text",
            "timestamp": str(int(time.time())), "text": {"body": text}}]}}]}]}


def test_a_conversation_opened_from_the_business_app_does_not_claim_the_customer_window(ops):
    post_inbound(_echo("+966551113355", "Hello from Sallimhum", "wamid.ECHO-OPEN"))
    inbound.process_inbox(timezone.now())
    thread = SupportThread.objects.get()
    assert thread.last_inbound_at is None and not frontdesk.window_open(thread)
    with pytest.raises(DomainError, match="window_closed"):
        frontdesk.reply(ops.supervisor, thread, "follow-up")


def test_an_unanswered_customer_is_told_the_team_is_busy_once_and_idle_conversations_close(db, world):
    _arabic()
    tap(STRANGER, "desk:menu:support")
    say(STRANGER, "anyone there?")
    thread = SupportThread.objects.get()
    now = timezone.now()
    frontdesk.housekeeping(now + timedelta(minutes=31))
    frontdesk.housekeeping(now + timedelta(minutes=45))
    assert list(_out(STRANGER).values_list("template", flat=True)).count("frontdesk.support_waiting") == 1
    frontdesk.housekeeping(now + timedelta(hours=25))
    thread.refresh_from_db()
    assert thread.status == "CLOSED"


def test_a_staff_reply_is_not_sent_twice_on_a_repeated_tap(ops):
    from tests.console.conftest import login_as

    _arabic()
    tap(STRANGER, "desk:menu:support")
    say(STRANGER, "question")
    sup = login_as(ops.supervisor)
    thread_id = SupportThread.objects.get().id
    key = uuid.uuid4().hex
    for _ in range(2):
        sup.post(f"/api/requests/conversations/{thread_id}/reply", {"text": "answer"}, format="json",
                 HTTP_IDEMPOTENCY_KEY=key)
    assert MessageOutbox.objects.filter(template="frontdesk.reply").count() == 1


def test_open_conversations_are_listed_before_closed_ones(ops):
    from tests.console.conftest import login_as

    for n, phone in enumerate(("+966551113361", "+966551113362")):
        _arabic(phone)
        tap(phone, "desk:menu:support")
        say(phone, f"q{n}")
    first = SupportThread.objects.order_by("id").first()
    frontdesk.close_thread(ops.admin, first)
    rows = login_as(ops.supervisor).get("/api/requests/conversations").json()
    assert [r["status"] for r in rows] == ["OPEN", "CLOSED"]


def test_company_wording_applies_to_front_desk_messages(db, world):
    from ops.services import config

    config.update_templates(world.admin, world.org, {"frontdesk.menu": {"ar": "قائمة الشركة", "en": "Company menu"}})
    _arabic()
    row = _last(STRANGER)
    assert outbox_text(row).startswith("قائمة الشركة")


def outbox_text(row):
    from messaging import outbox

    return outbox.render(row, timezone.now()).text


def test_failed_front_desk_replies_reach_the_failed_messages_list(db, world):
    from ops.services import opening

    _arabic()
    MessageOutbox.objects.filter(to_phone_hash=keyed_hash(STRANGER, "phone")).update(status=MessageOutbox.Status.DEAD)
    assert opening.dead_letters(world.org).filter(to_phone_hash=keyed_hash(STRANGER, "phone")).exists()


# --- phone died ------------------------------------------------------------------------------------------------------

def _car_help(phone, original, plate, place="desk:place:other", typed="Somewhere"):
    _arabic(phone)
    tap(phone, "desk:menu:help")
    tap(phone, place)
    if place == "desk:place:other":
        say(phone, typed)
    say(phone, original)
    say(phone, plate)


def test_an_unmatched_request_alerts_the_open_projects_and_every_supervisor_can_see_it(ops):
    from tests.console.conftest import login_as

    _car_help(STRANGER, "0509998877", "XYZ 9999")
    req = CarHelpRequest.objects.get()
    assert req.ticket is None and req.venue is None
    assert Alert.objects.filter(kind="car_help", event=ops.event).exists()
    other = make_staff(ops.org, Role.SUPERVISOR, name="Other supervisor")
    assert [r["id"] for r in login_as(other).get("/api/requests/car-help").json()] == [req.id]


def test_a_repeated_phone_died_request_updates_the_open_one(ops):
    _car_help(STRANGER, "0509998877", "XYZ 9999")
    _car_help(STRANGER, "0509998877", "XYZ 9998")
    assert CarHelpRequest.objects.count() == 1 and CarHelpRequest.objects.get().plate_text == "XYZ 9998"
    assert Alert.objects.filter(kind="car_help").count() == 1


def test_moving_a_ticket_needs_the_identity_check_and_a_fresh_request(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    _car_help(STRANGER, "0501234567", ticket.vehicle_plate, place=f"desk:place:{ops.event.venue_id}")
    req = CarHelpRequest.objects.get()
    with pytest.raises(DomainError, match="identity_check_required"):
        frontdesk.move_ticket(ops.supervisor, req, "checked", identity_checked=False)
    CarHelpRequest.objects.filter(pk=req.pk).update(created_at=timezone.now() - timedelta(hours=13))
    req.refresh_from_db()
    with pytest.raises(DomainError, match="request_expired"):
        frontdesk.move_ticket(ops.supervisor, req, "checked", identity_checked=True)


def test_a_second_move_or_reject_of_the_same_request_is_refused(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    _car_help(STRANGER, "0501234567", ticket.vehicle_plate, place=f"desk:place:{ops.event.venue_id}")
    req = CarHelpRequest.objects.get()
    frontdesk.move_ticket(ops.supervisor, req, "ID and key checked", identity_checked=True)
    stale = CarHelpRequest.objects.get(pk=req.pk)
    CarHelpRequest.objects.filter(pk=req.pk).update(status="NEW")  # a stale copy still says NEW
    CarHelpRequest.objects.filter(pk=req.pk).update(status="MOVED")
    with pytest.raises(DomainError, match="invalid_state"):
        frontdesk.move_ticket(ops.supervisor, stale, "again", identity_checked=True)
    with pytest.raises(DomainError, match="invalid_state"):
        frontdesk.reject_car_help(ops.supervisor, stale, "not them")


# --- bookings --------------------------------------------------------------------------------------------------------

def _book(phone, name="Synthetic Organiser"):
    _arabic(phone)
    tap(phone, "desk:menu:book")
    say(phone, name)
    tap(phone, "desk:type:wedding")
    say(phone, "Hall 7")
    tap(phone, "desk:skip")  # no location pin
    for answer in ("20 December", "8 pm", "1 am"):
        say(phone, answer)
    tap(phone, "desk:cars:50_150")
    tap(phone, "desk:skip")
    tap(phone, "desk:send")


def test_at_most_three_new_bookings_per_number_per_day(db, world):
    for n in range(4):
        _book(STRANGER, name=f"Organiser {n}")
    assert BookingRequest.objects.count() == 3
    assert _last(STRANGER).template == "frontdesk.book_limit"


def test_a_converted_booking_cannot_be_reset_or_converted_again(ops):
    _book(STRANGER)
    booking = BookingRequest.objects.get()
    frontdesk.convert_booking(ops.admin, booking, venue=ops.event.venue, name="Wedding", starts_at=timezone.now())
    with pytest.raises(DomainError, match="invalid_state"):
        frontdesk.set_booking_status(ops.admin, booking, "NEW")
    with pytest.raises(DomainError, match="invalid_state"):
        frontdesk.convert_booking(ops.admin, booking, venue=ops.event.venue, name="Again", starts_at=timezone.now())


def test_retention_counts_from_the_last_change_and_clears_the_booking_text(ops):
    from ops.services import config, retention

    _book(STRANGER)
    booking = BookingRequest.objects.get()
    BookingRequest.objects.filter(pk=booking.pk).update(created_at=timezone.now() - timedelta(days=60),
                                                        updated_at=timezone.now() - timedelta(days=60))
    frontdesk.set_booking_status(ops.admin, booking, "CONTACTED")  # today
    from messaging import outbox as outbox_module

    outbox_module.send_due(timezone.now())  # the summary was sent (retention never touches pending messages)
    config.update_retention(ops.admin, ops.org, {"guest_contact": 30})
    retention.apply(ops.admin, ops.org, now=timezone.now())
    booking.refresh_from_db()
    assert booking.contact_name != "redacted"  # changed today: kept for the period
    retention.apply(ops.admin, ops.org, now=timezone.now() + timedelta(days=31))
    summary = MessageOutbox.objects.filter(template="frontdesk.book_summary").first()
    assert summary.params == {}


# --- settings, roles and names ---------------------------------------------------------------------------------------

def test_a_company_timing_change_cannot_break_a_places_limits(world):
    from ops.services import config, places

    places.set_place_timings(world.admin, world.event.venue, {"hard_limit_s": 60})
    with pytest.raises(DomainError, match="invalid_setting"):
        config.update_timings(world.admin, world.org, {"offer_window_s": 300, "hard_limit_s": 600})


def test_promoting_a_valet_needs_a_new_password_that_fits_the_role(world):
    from ops.services import staffdir

    valet = staffdir.create_staff(world.admin, "Promoted", "+966551114401", Role.VALET, password="stone-91x")
    with pytest.raises(DomainError, match="password_required"):
        staffdir.change_role(world.admin, valet, Role.SUPERVISOR)
    with pytest.raises(DomainError, match="weak_password"):
        staffdir.change_role(world.admin, valet, Role.SUPERVISOR, password="stone-91x")
    staffdir.change_role(world.admin, valet, Role.SUPERVISOR, password="quiet-harbour-lantern-58")
    valet.refresh_from_db()
    assert valet.role == Role.SUPERVISOR and valet.user.check_password("quiet-harbour-lantern-58")


def test_a_sign_in_name_shaped_like_a_number_is_refused(world):
    from ops.services import staffdir

    with pytest.raises(DomainError, match="invalid_input"):
        staffdir.create_staff(world.admin, "Named", "+966551114402", Role.VALET, password="stone-91x",
                              username="0551234567")


def test_two_open_projects_at_one_place_cannot_share_an_extra_zone_code(world):
    from ops.services import places

    other = make_event(venue=world.event.venue, name="Same night, other hall")
    places.add_zone(world.admin, world.event.venue, "X1", "س", "X1", project=world.event)
    with pytest.raises(DomainError, match="zone_exists"):
        places.add_zone(world.admin, world.event.venue, "X1", "س", "X1", project=other)


def test_a_repeated_add_person_with_another_password_is_refused(world):
    from tests.console.conftest import login_as

    admin = login_as(world.admin)
    key = uuid.uuid4().hex
    body = {"full_name": "Retry", "phone": "0551114403", "role": "VALET", "password": "stone-91x"}
    assert admin.post("/api/staff", body, format="json", HTTP_IDEMPOTENCY_KEY=key).status_code == 200
    again = admin.post("/api/staff", {**body, "password": "other-pass-77"}, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert again.status_code == 409 and again.json()["code"] == "idempotency_mismatch"
