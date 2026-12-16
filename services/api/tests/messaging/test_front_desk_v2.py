"""Front desk v2 (ADR-0020 amendment, 2026-12-11): the booking form (WhatsApp Flow), shared locations, the menu as a
list with second lines, Back and Cancel on every question, progress, End chat and request references. Synthetic
numbers; WhatsApp results are SIMULATED."""

from datetime import date, time, timedelta

import pytest

from core.crypto import keyed_hash
from messaging.models import Conversation, MessageOutbox
from messaging.parse import parse_inbound
from messaging.simulator import build_message_payload
from messaging.transport import OutboundPayload, build_cloud_request
from ops.models import BookingRequest, CarHelpRequest, SupportThread
from tests.wa import PIN, say, share_location, submit_form, tap

STRANGER = "+966551113344"


def _out(phone=STRANGER):
    return MessageOutbox.objects.filter(to_phone_hash=keyed_hash(phone, "phone")).order_by("-id")


def _last(phone=STRANGER):
    return _out(phone).first()


def _payloads(row):
    return [b[0] for b in row.buttons]


def _conv(phone=STRANGER):
    return Conversation.objects.get(party_key=f"guest:{keyed_hash(phone, 'phone')}")


def _arabic(phone=STRANGER):
    say(phone, "مرحبًا سلّمهم")
    tap(phone, "desk:lang:ar")


def _today():
    from messaging.flows.front_desk import _today

    return _today()


def _answers(**changes):
    day = (_today() + timedelta(days=9)).isoformat()
    return {"name": "Synthetic Organiser", "type": "wedding", "place": "Synthetic Hall", "cars": "150_300",
            "date": day, "start": "20:00", "end": "01:00", "notes": "Two entrances"} | changes


@pytest.fixture
def ops(world):
    from tests.factories import open_shift

    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


@pytest.fixture
def form(settings):
    settings.WHATSAPP_BOOKING_FLOW_ID = "1234567890"
    return settings


# --- menu ------------------------------------------------------------------------------------------------------------

def test_the_menu_is_a_list_whose_options_have_a_second_line(db, world):
    _arabic()
    menu = _last()
    assert menu.params["__ui"] == {"kind": "list"}
    assert [b[1] for b in menu.buttons] == ["menu_book", "menu_help", "menu_support"]
    from messaging.outbox import render

    payload = render(menu, menu.next_attempt_at)
    assert payload.buttons[1] == ("desk:menu:help", "اطلب سيارتي")
    assert payload.descriptions[1] == "جوالي خارج الخدمة"
    body = build_cloud_request(payload)["interactive"]
    assert body["type"] == "list"
    assert body["action"]["sections"][0]["rows"][1] == {"id": "desk:menu:help", "title": "اطلب سيارتي",
                                                         "description": "جوالي خارج الخدمة"}


# --- the booking form ------------------------------------------------------------------------------------------------

def test_booking_opens_the_form_with_todays_range_and_the_customers_language(db, world, form):
    _arabic()
    tap(STRANGER, "desk:menu:book")
    flow = _last()
    assert flow.template == "frontdesk.book_form" and flow.params["progress"] == ""
    assert flow.buttons == []  # the form alone: no Back, no Cancel
    ui = flow.params["__ui"]
    assert (ui["kind"], ui["flow_id"], ui["screen"]) == ("flow", "1234567890", "DETAILS")
    assert ui["data"]["min_date"] == _today().isoformat()
    assert ui["data"]["max_date"] == (_today() + timedelta(days=365)).isoformat()
    assert {"id": "20:30", "title": "8:30 م"} in ui["data"]["times"] and len(ui["data"]["times"]) == 48
    assert ui["data"]["types"][0] == {"id": "wedding", "title": "زواج"}
    assert _conv().step == "book_form"


def test_a_completed_form_is_recorded_at_once_then_the_pin_is_asked_for(db, world, form):
    _arabic()
    tap(STRANGER, "desk:menu:book")
    submit_form(STRANGER, _answers())
    booking = BookingRequest.objects.get()  # no summary, no Send: the form is the booking
    assert booking.event_date == _today() + timedelta(days=9)
    assert (booking.start_time, booking.end_time, booking.ends_next_day) == (time(20), time(1), True)
    assert (booking.cars_range, booking.event_type, booking.notes) == ("150_300", "wedding", "Two entrances")
    assert (booking.contact_name, booking.place_text) == ("Synthetic Organiser", "Synthetic Hall")
    received, pin = _out()[1], _out()[0]
    assert received.template == "frontdesk.book_received" and received.params["ref"] == f"B-{booking.id}"
    from messaging.flows.front_desk import show_date

    next_day = show_date((booking.event_date + timedelta(days=1)).isoformat(), "ar", year=False)
    assert f"8:00 م – 1:00 ص (صباح {next_day})" in received.params["details"]  # the day it ends, named
    assert "Synthetic Hall" in received.params["details"]
    assert pin.template == "frontdesk.book_pin" and pin.params["__ui"]["kind"] == "location"
    assert _conv().step == "book_pin"
    share_location(STRANGER)
    booking.refresh_from_db()
    assert (booking.latitude, booking.longitude, booking.location_address) == (
        PIN["latitude"], PIN["longitude"], PIN["address"])
    assert _last().template == "frontdesk.book_pin_thanks" and _payloads(_last()) == ["desk:restart"]
    assert _conv().step == "idle"


def test_the_pin_is_optional(db, world, form):
    _arabic()
    tap(STRANGER, "desk:menu:book")
    submit_form(STRANGER, _answers())
    say(STRANGER, "مرحبا")
    assert _last().template == "frontdesk.welcome"
    assert BookingRequest.objects.get().latitude is None


@pytest.mark.parametrize("change", [{"date": "2020-01-01"}, {"start": "20:15"}, {"type": "concert"}, {"name": ""},
                                    {"cars": "1000"}, {"type": ["wedding"]}, {"cars": {"x": 1}}, {"date": 5}])
def test_an_incomplete_or_out_of_range_form_is_sent_back_filled_in(db, world, form, change):
    _arabic()
    tap(STRANGER, "desk:menu:book")
    submit_form(STRANGER, _answers(**change))
    flow = _last()
    assert flow.template == "frontdesk.book_form_invalid"
    assert flow.params["__ui"]["data"]["init_place"] == "Synthetic Hall"  # what was valid is kept
    assert _conv().step == "book_form" and not BookingRequest.objects.exists()
    submit_form(STRANGER, _answers())
    assert BookingRequest.objects.count() == 1


def test_a_form_reply_that_is_not_json_is_an_empty_form(db, world, form):
    raw = build_message_payload(from_phone=STRANGER, flow_response={})
    raw["entry"][0]["changes"][0]["value"]["messages"][0]["interactive"]["nfm_reply"]["response_json"] = "not json"
    assert parse_inbound(raw)[0].flow_data == {}


def test_a_completed_form_after_starting_again_is_still_a_booking(db, world, form):
    _arabic()
    tap(STRANGER, "desk:menu:book")
    say(STRANGER, "القائمة")
    submit_form(STRANGER, _answers())  # the form was already open on the customer's phone
    assert BookingRequest.objects.count() == 1 and _out()[1].template == "frontdesk.book_received"


def test_a_form_during_a_car_help_question_asks_that_question_again(db, world, form):
    _arabic()
    tap(STRANGER, "desk:menu:help")
    submit_form(STRANGER, _answers())
    assert not BookingRequest.objects.exists() and _conv().step == "help_place"


def test_the_daily_limit_applies_to_forms(db, world, form):
    from ops.services.frontdesk import BOOKINGS_PER_DAY

    _arabic()
    for _ in range(BOOKINGS_PER_DAY + 1):
        tap(STRANGER, "desk:menu:book")
        submit_form(STRANGER, _answers())
    assert BookingRequest.objects.count() == BOOKINGS_PER_DAY
    assert _last().template == "frontdesk.book_limit" and _payloads(_last()) == ["desk:restart"]


# --- back and progress (no Cancel in the middle of a request) ---------------------------------------------------------

def test_back_returns_to_the_previous_question_and_from_the_first_to_the_menu(db, world):
    _arabic()
    tap(STRANGER, "desk:menu:help")
    first = _last()
    assert first.template == "frontdesk.help_place" and _payloads(first)[-1] == "desk:back"
    assert first.params["progress"] == "الخطوة 1 من 4\n"
    tap(STRANGER, "desk:place:other")
    pin_alt = _last()
    assert _payloads(pin_alt) == ["desk:back"]
    tap(STRANGER, "desk:back")
    assert _last().template == "frontdesk.help_place"
    tap(STRANGER, "desk:back")
    assert _last().template == "frontdesk.menu" and _conv().step == "menu"


def test_no_question_offers_cancel_and_the_menu_word_starts_again(db, world):
    _arabic()
    tap(STRANGER, "desk:menu:help")
    tap(STRANGER, "desk:place:other")
    assert not [p for r in _out() for p in _payloads(r) if p == "desk:cancel"]
    say(STRANGER, "القائمة")
    assert _last().template == "frontdesk.welcome" and "venue_id" not in _conv().data


def test_back_after_choosing_the_wrong_place_offers_the_places_again(ops):
    _arabic()
    tap(STRANGER, "desk:menu:help")
    tap(STRANGER, f"desk:place:{ops.event.venue_id}")
    assert _last().template == "frontdesk.help_phone"
    tap(STRANGER, "desk:back")
    assert _last().template == "frontdesk.help_place" and _conv().step == "help_place"


def test_an_old_button_from_an_earlier_question_asks_the_current_one_again(db, world):
    _arabic()
    tap(STRANGER, "desk:menu:help")
    tap(STRANGER, "desk:cars:lt50")  # not the question being asked
    assert _last().template == "frontdesk.help_place" and _conv().step == "help_place"


# --- phone off: location ---------------------------------------------------------------------------------------------

def test_another_place_asks_for_the_location_and_keeps_the_pin(ops):
    _arabic()
    tap(STRANGER, "desk:menu:help")
    assert _payloads(_last())[-2:] == ["desk:place:other", "desk:back"]
    tap(STRANGER, "desk:place:other")
    assert _out()[1].params["__ui"] == {"kind": "location", "cta_key": "location_cta"}
    share_location(STRANGER)
    assert _last().template == "frontdesk.help_phone" and _last().params["progress"] == "الخطوة 3 من 4\n"
    say(STRANGER, "0509998877")
    say(STRANGER, "XYZ 9999")
    req = CarHelpRequest.objects.get()
    assert (req.latitude, req.location_name, req.venue) == (PIN["latitude"], PIN["name"], None)
    assert _last().params["ref"] == f"H-{req.id}"


def test_the_place_list_never_exceeds_whatsapps_ten_rows(ops):
    from tests.factories import make_event

    for n in range(9):
        make_event(org=ops.org, name=f"Night {n}")
    _arabic()
    tap(STRANGER, "desk:menu:help")
    rows = _payloads(_last())
    assert len(rows) <= 10 and rows[-2:] == ["desk:place:other", "desk:back"]


# --- customer service ------------------------------------------------------------------------------------------------

def test_the_customer_can_end_the_conversation_and_start_over(db, world):
    _arabic()
    tap(STRANGER, "desk:menu:support")
    assert _payloads(_last()) == ["desk:end"]
    tap(STRANGER, "desk:end")
    thread = SupportThread.objects.get()
    assert thread.status == "CLOSED" and thread.closed_by is None
    assert _last().template == "frontdesk.support_ended"
    assert _payloads(_last()) == [f"desk:rate:{thread.id}", "desk:restart"]  # thanks, then Rate or Start over
    tap(STRANGER, "desk:restart")
    assert _last().template == "frontdesk.welcome"


def _closed_by_the_team(world):
    from ops.services import frontdesk

    _arabic()
    tap(STRANGER, "desk:menu:support")
    say(STRANGER, "Where do I park?")
    thread = SupportThread.objects.get()
    frontdesk.close_thread(world.admin, thread)
    return thread


def test_when_the_team_closes_the_conversation_the_customer_is_thanked_with_rate_and_start_over(db, world):
    thread = _closed_by_the_team(world)
    ended = _last()
    assert ended.template == "frontdesk.support_ended" and ended.language == "ar"
    assert _payloads(ended) == [f"desk:rate:{thread.id}", "desk:restart"]
    from ops.services import frontdesk

    frontdesk.close_thread(world.admin, thread)  # closing again sends nothing more
    assert _out().filter(template="frontdesk.support_ended").count() == 1


def test_no_closing_message_outside_the_24_hour_window(db, world):
    from datetime import timedelta as td

    from django.utils import timezone

    from ops.services import frontdesk

    _arabic()
    tap(STRANGER, "desk:menu:support")
    thread = SupportThread.objects.get()
    SupportThread.objects.filter(pk=thread.pk).update(last_inbound_at=timezone.now() - td(hours=25))
    thread.refresh_from_db()
    frontdesk.close_thread(world.admin, thread)
    assert not _out().filter(template="frontdesk.support_ended").exists()


def test_rating_without_the_form_is_three_buttons_and_lands_once(db, world, settings):
    settings.WHATSAPP_RATING_FLOW_ID = ""
    thread = _closed_by_the_team(world)
    tap(STRANGER, f"desk:rate:{thread.id}")
    choose = _last()
    assert choose.template == "frontdesk.rate_choose"
    assert _payloads(choose) == [f"desk:stars:{thread.id}:{r}" for r in ("EXCELLENT", "OKAY", "POOR")]
    tap(STRANGER, f"desk:stars:{thread.id}:POOR")
    thread.refresh_from_db()
    assert (thread.rating, thread.rating_note) == ("POOR", "")
    assert _last().template == "frontdesk.rate_thanks" and _payloads(_last()) == ["desk:restart"]
    tap(STRANGER, f"desk:stars:{thread.id}:EXCELLENT")  # an old button again: the first rating stays
    thread.refresh_from_db()
    assert thread.rating == "POOR"


def test_rating_with_the_form_records_the_rating_and_the_note(db, world, settings):
    settings.WHATSAPP_RATING_FLOW_ID = "9876543210"
    thread = _closed_by_the_team(world)
    tap(STRANGER, f"desk:rate:{thread.id}")
    form = _last()
    assert form.template == "frontdesk.rate_form" and form.buttons == []
    ui = form.params["__ui"]
    assert (ui["kind"], ui["flow_id"], ui["screen"], ui["token"]) == (
        "flow", "9876543210", "RATING", f"sallimhum-rating-{thread.id}")
    say(STRANGER, "مرحبًا")  # the customer starts something else first: the form still lands on its conversation
    submit_form(STRANGER, {"form": "rating", "rating": "EXCELLENT", "notes": "  Quick reply  ",
                           "flow_token": f"sallimhum-rating-{thread.id}"})
    thread.refresh_from_db()
    assert (thread.rating, thread.rating_note) == ("EXCELLENT", "Quick reply")
    assert _last().template == "frontdesk.rate_thanks"
    assert not BookingRequest.objects.exists()  # never mistaken for the booking form


def test_another_number_cannot_rate_someone_elses_conversation(db, world):
    thread = _closed_by_the_team(world)
    other = "+966551119999"
    say(other, "مرحبًا")
    tap(other, f"desk:stars:{thread.id}:POOR")
    submit_form(other, {"form": "rating", "rating": "POOR", "notes": "x",
                        "flow_token": f"sallimhum-rating-{thread.id}"})
    thread.refresh_from_db()
    assert thread.rating == ""


def test_the_rating_form_json_sends_what_the_front_desk_reads():
    import json
    from pathlib import Path

    from django.conf import settings as dj

    flow = json.loads((Path(dj.BASE_DIR).parents[1] / "infra/whatsapp/rating-flow.json").read_text())
    (screen,) = flow["screens"]
    assert screen["id"] == "RATING" and screen["terminal"] is True
    children = screen["layout"]["children"]
    rating = next(c for c in children if c.get("name") == "rating")
    assert [o["id"] for o in rating["data-source"]] == ["EXCELLENT", "OKAY", "POOR"] and rating["required"] is True
    assert next(c for c in children if c.get("name") == "notes")["required"] is False
    footer = children[-1]["on-click-action"]
    assert footer["name"] == "complete" and footer["payload"]["form"] == "rating"


def test_a_location_shared_in_a_conversation_reaches_the_team_as_a_maps_link(db, world):
    _arabic()
    tap(STRANGER, "desk:menu:support")
    share_location(STRANGER)
    text = SupportThread.objects.get().messages.get().text
    assert "https://www.google.com/maps?q=24.7136,46.6753" in text and "Synthetic Hall" in text


# --- WhatsApp shapes -------------------------------------------------------------------------------------------------

def _payload(**kw):
    return OutboundPayload(outbox_id=1, to_phone="+966551113344", mode="session", template="t", language="ar",
                           text="body", **kw)


def test_the_location_request_and_flow_messages_follow_metas_shapes():
    loc = build_cloud_request(_payload(ui={"kind": "location"}))["interactive"]
    assert loc == {"type": "location_request_message", "body": {"text": "body"}, "action": {"name": "send_location"}}
    flow = build_cloud_request(_payload(ui={"kind": "flow", "flow_id": "99", "token": "tok", "cta": "تعبئة الحجز",
                                            "screen": "DETAILS", "data": {"min_date": "2026-12-11"}}))["interactive"]
    params = flow["action"]["parameters"]
    assert flow["type"] == "flow" and flow["action"]["name"] == "flow"
    assert (params["flow_message_version"], params["flow_id"], params["flow_action"]) == ("3", "99", "navigate")
    assert params["flow_action_payload"] == {"screen": "DETAILS", "data": '{"min_date": "2026-12-11"}'}


def test_a_location_message_is_parsed_and_a_bad_pin_ignored():
    good = parse_inbound(build_message_payload(from_phone=STRANGER, location={"latitude": 24.7, "longitude": 46.6}))
    assert good[0].location == {"latitude": 24.7, "longitude": 46.6, "name": "", "address": ""}
    bad = parse_inbound(build_message_payload(from_phone=STRANGER, location={"latitude": 124.7, "longitude": 46.6}))
    assert bad[0].location is None


def test_dates_and_times_read_naturally_in_both_languages():
    from messaging.flows.front_desk import show_date, show_time

    assert show_date(date(2026, 12, 20).isoformat(), "en") == "Sunday 20 December 2026"
    assert show_time("00:00", "en") == "12:00 am" and show_time("12:30", "ar") == "12:30 م"
    assert show_time("8 pm", "en") == "8 pm"  # typed in the chat: shown as typed


def test_the_published_flow_json_matches_what_the_front_desk_sends_and_reads(settings):
    """infra/whatsapp/booking-flow.json is what the owner publishes in WhatsApp Manager: its declared data must be
    exactly what the form message sends, and its completion payload exactly what clean_form reads."""
    import json
    from pathlib import Path

    from django.conf import settings as dj

    from messaging.flows.front_desk import clean_form, form_data

    flow = json.loads((Path(dj.BASE_DIR).parents[1] / "infra/whatsapp/booking-flow.json").read_text())
    details, when = flow["screens"]
    # This JSON is the version with the "next morning" end list: published together with the switch on (2026-12-16).
    settings.WHATSAPP_BOOKING_FLOW_NEXT_DAY = True
    sent = set(form_data("ar", date(2026, 12, 11))) | {"init_name", "init_place", "init_notes"}
    assert set(details["data"]) == sent
    completed = when["layout"]["children"][-1]["on-click-action"]
    assert completed["name"] == "complete" and when["terminal"] is True
    answers, _ = clean_form({k: "x" for k in completed["payload"]}, today=date(2026, 12, 11))
    assert set(completed["payload"]) == set(answers) | {"type", "cars", "date", "start", "end"}


def test_a_ticket_holder_sharing_a_pin_outside_the_front_desk_does_not_get_the_menu(ops):
    from tests.ops.intake_helpers import park

    guest = "+966501239876"
    ticket = park(ops.valets[0], ops.event, guest)
    share_location(guest)
    binding = ticket.bindings.get(revoked_at__isnull=True)
    sent = MessageOutbox.objects.filter(binding=binding).order_by("-id")
    assert not sent.filter(template__startswith="frontdesk.").exists()
    assert not _out(guest).filter(template__startswith="frontdesk.").exists()
    assert sent.first().template == "guest.help"  # today's reply to a non-text message from a ticket holder


def test_retention_clears_a_finished_bookings_shared_location(db, world, form):
    from django.utils import timezone

    from ops.services import config, frontdesk, retention
    from tests.factories import make_staff

    _arabic()
    tap(STRANGER, "desk:menu:book")
    submit_form(STRANGER, _answers())
    share_location(STRANGER)
    admin = make_staff(world.org, "ADMIN")
    booking = BookingRequest.objects.get()
    frontdesk.set_booking_status(admin, booking, "DECLINED")
    config.update_retention(admin, world.org, {"guest_contact": 30})
    retention.apply(admin, world.org, now=timezone.now() + timedelta(days=31))
    booking.refresh_from_db()
    assert (booking.latitude, booking.longitude) == (None, None)
    assert (booking.location_name, booking.location_address) == ("", "")


def test_a_form_submitted_while_a_conversation_is_open_is_still_recorded(db, world, form):
    """The phone test's lost answers (2026-12-12): an open «تواصل معنا» thread must not swallow a completed form."""
    _arabic()
    tap(STRANGER, "desk:menu:book")
    tap(STRANGER, "desk:menu:support")
    assert SupportThread.objects.filter(status="OPEN").exists()
    submit_form(STRANGER, _answers())
    booking = BookingRequest.objects.get()
    assert _out()[1].template == "frontdesk.book_received" and _out()[1].params["ref"] == f"B-{booking.id}"
    share_location(STRANGER)  # the pin right after the form belongs to the booking, not the thread
    booking.refresh_from_db()
    assert booking.latitude == PIN["latitude"]


def test_a_booking_without_a_pin_needs_a_location_for_a_new_place(ops, form):
    from django.utils import timezone

    from core.errors import DomainError
    from ops.services import frontdesk

    _arabic()
    tap(STRANGER, "desk:menu:book")
    submit_form(STRANGER, _answers())  # no pin
    booking = BookingRequest.objects.get()
    with pytest.raises(DomainError, match="place_location_required"):
        frontdesk.convert_booking(ops.admin, booking, name="Wedding", starts_at=timezone.now(),
                                  new_place={"name": "Hall 9", "hooks": 50})
    event = frontdesk.convert_booking(ops.admin, booking, name="Wedding", starts_at=timezone.now(),
                                      new_place={"name": "Hall 9", "hooks": 50, "location": (21.5, 39.2)})
    assert (float(event.venue.latitude), float(event.venue.longitude)) == (21.5, 39.2)


def test_a_new_place_from_a_booking_takes_the_pin_the_customer_shared(ops, form):
    from django.utils import timezone

    from ops.services import frontdesk

    _arabic()
    tap(STRANGER, "desk:menu:book")
    submit_form(STRANGER, _answers())
    share_location(STRANGER)
    event = frontdesk.convert_booking(ops.admin, BookingRequest.objects.get(), name="Wedding",
                                      starts_at=timezone.now(), new_place={"name": "Hall 9", "hooks": 50})
    assert (float(event.venue.latitude), float(event.venue.longitude)) == (PIN["latitude"], PIN["longitude"])


def test_the_customer_page_reads_the_public_whatsapp_link_without_signing_in(db, settings):
    from django.test import Client

    settings.WHATSAPP_DISPLAY_NUMBER = "+966551989418"
    body = Client().get("/api/public/contact").json()
    assert body["link"].startswith("https://wa.me/966551989418?text=") and body["number"] == "+966551989418"
    assert body["qr_svg_data_uri"].startswith("data:image/svg+xml")
    assert set(body) == {"number", "text", "link", "qr_svg_data_uri"}  # nothing beyond the public contact


def test_the_form_offers_next_morning_end_times_only_with_its_version_and_records_them(db, world, form, settings):
    """2026-12-16: the published form's end list ends with the next morning, each time saying so. Sent only to the form
    version that declares it; an older form gets exactly what it declares."""
    from messaging.flows.front_desk import form_data

    settings.WHATSAPP_BOOKING_FLOW_NEXT_DAY = False
    assert "end_times" not in form_data("ar", _today())
    settings.WHATSAPP_BOOKING_FLOW_NEXT_DAY = True
    ends = form_data("ar", _today())["end_times"]
    assert {"id": "02:00+1", "title": "2:00 ص (صباح اليوم التالي)"} in ends
    assert {"id": "02:00", "title": "2:00 ص"} in ends  # the same day stays as it was
    assert ends[-1]["id"] == "12:00+1" and len(ends) == 48 + 25
    assert {"id": "01:00+1", "title": "1:00 am (next morning)"} in form_data("en", _today())["end_times"]
    _arabic()
    tap(STRANGER, "desk:menu:book")
    submit_form(STRANGER, _answers(start="20:00", end="02:00+1"))
    booking = BookingRequest.objects.get()
    assert (booking.start_time, booking.end_time, booking.ends_next_day) == (time(20), time(2), True)
    assert "2:00 ص (صباح " in _out()[1].params["details"]  # the summary names the morning it ends
