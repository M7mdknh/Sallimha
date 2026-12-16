"""The customer page's booking form (ADR-0029): another way to book beside WhatsApp, recorded as
the same booking request. Synthetic numbers; nothing is sent to WhatsApp."""

from datetime import date, time, timedelta

import pytest
from django.test import Client

from core.models import AuditEvent
from messaging.flows.front_desk import _today
from messaging.models import MessageOutbox
from ops.models import BookingRequest

URL = "/api/public/booking"


def _form(**over):
    day = (_today() + timedelta(days=10)).isoformat()
    return {"name": "Synthetic Organiser", "phone": "055 111 2299", "event_type": "wedding", "place": "Synthetic Hall",
            "date": day, "start": "20:00", "end": "01:00", "cars": "50_150", "notes": "Main gate", "language": "en",
            **over}


def _post(body, ip="203.0.113.7"):
    return Client().post(URL, body, content_type="application/json", REMOTE_ADDR=ip)


def test_a_booking_from_the_page_is_recorded_like_the_whatsapp_form_and_sends_nothing(world):
    response = _post(_form())
    assert response.status_code == 200, response.content
    booking = BookingRequest.objects.get()
    assert response.json() == {"reference": booking.reference}
    assert (booking.contact_name, booking.event_type, booking.place_text, booking.cars_range) == (
        "Synthetic Organiser", "wedding", "Synthetic Hall", "50_150")
    assert booking.event_date == _today() + timedelta(days=10)
    assert (booking.start_time, booking.end_time, booking.ends_next_day) == (time(20), time(1), True)
    assert booking.language == "en" and booking.notes == "Main gate"
    assert booking.status == BookingRequest.Status.NEW and booking.org_id == world.org.id
    assert booking.source == BookingRequest.Source.WEB
    from core.crypto import decrypt_text

    assert decrypt_text(booking.phone_enc) == "+966551112299"  # read as a Saudi number without a country code
    assert AuditEvent.objects.get(action="frontdesk.booking").summary["source"] == "WEB"
    assert not MessageOutbox.objects.exists()  # the number is unconfirmed: the team contacts it, nothing is sent


def test_the_page_needs_no_sign_in_and_refuses_what_the_whatsapp_form_would(world):
    cases = [({"phone": "12"}, "phone"), ({"phone": "abc"}, "phone"), ({"event_type": "funeral"}, "event_type"),
             ({"cars": "9999"}, "cars"), ({"start": "20:15"}, "start"), ({"date": "2001-01-01"}, "date"),
             ({"name": "   "}, "name"), ({"place": ""}, "place")]
    for over, field in cases:
        response = _post(_form(**over), ip=f"198.51.100.{len(field)}")
        assert response.status_code == 400, (over, response.content)
        assert field in response.json()["fields"], over
    assert not BookingRequest.objects.exists()


def test_a_filled_hidden_field_is_refused(world):
    response = _post(_form(website="http://spam.example"))
    assert response.status_code == 400 and "website" in response.json()["fields"]
    assert not BookingRequest.objects.exists()


def test_one_number_is_limited_per_day_like_on_whatsapp(world):
    from ops.services.frontdesk import BOOKINGS_PER_DAY

    for i in range(BOOKINGS_PER_DAY):
        assert _post(_form(), ip=f"192.0.2.{i}").status_code == 200
    response = _post(_form(), ip="192.0.2.99")
    assert response.status_code == 409 and response.json()["code"] == "booking_limit"
    assert BookingRequest.objects.count() == BOOKINGS_PER_DAY


@pytest.mark.parametrize("ip", ["203.0.113.50", "2001:db8::1"])
def test_one_address_is_limited_whatever_the_numbers(world, ip):
    from console.views_requests import WEB_BOOKINGS_PER_WINDOW

    for i in range(WEB_BOOKINGS_PER_WINDOW):
        assert _post(_form(phone=f"+96655000{i:04d}"), ip=ip).status_code == 200
    response = _post(_form(phone="+966550009999"), ip=ip)
    assert response.status_code == 429 and response.json()["code"] == "too_many_requests"
    assert BookingRequest.objects.count() == WEB_BOOKINGS_PER_WINDOW
    assert _post(_form(phone="+966550008888"), ip="198.51.100.200").status_code == 200  # another address is not


def test_the_booking_shows_to_admins_with_its_reference(world):
    from tests.console.conftest import login_as

    reference = _post(_form()).json()["reference"]
    admin = login_as(world.admin)
    rows = admin.get("/api/requests/bookings").json()
    assert [r["reference"] for r in rows] == [reference]
    assert rows[0]["start_time"] == "20:00" and rows[0]["ends_next_day"] is True
    assert rows[0]["source"] == "WEB"  # shown to the team as an unconfirmed number
    assert date.fromisoformat(rows[0]["event_date"]) == _today() + timedelta(days=10)


def test_page_bookings_never_use_up_the_numbers_own_whatsapp_allowance(world, settings):
    """Anyone can type someone else's number on the page: that must not block that person's WhatsApp booking."""
    settings.WHATSAPP_BOOKING_FLOW_ID = "1234567890"  # the WhatsApp booking form
    from ops.services.frontdesk import BOOKINGS_PER_DAY
    from tests.wa import say, submit_form, tap

    victim = "+966551112299"  # the number _form() types
    for i in range(BOOKINGS_PER_DAY):
        assert _post(_form(), ip=f"192.0.2.{i}").status_code == 200
    say(victim, "مرحبًا سلّمهم")
    tap(victim, "desk:lang:ar")
    tap(victim, "desk:menu:book")
    day = (_today() + timedelta(days=5)).isoformat()
    submit_form(victim, {"name": "Synthetic", "place": "Synthetic Hall", "type": "party", "cars": "lt50",
                         "date": day, "start": "18:00", "end": "22:00"})
    own = BookingRequest.objects.filter(source=BookingRequest.Source.WHATSAPP)
    assert own.count() == 1 and own.get().contact_name == "Synthetic"


def test_a_pin_never_attaches_to_a_page_booking(world):
    from ops.services.frontdesk import add_booking_location

    _post(_form())
    booking = BookingRequest.objects.get()
    assert not add_booking_location("+966551112299", booking.id, {"latitude": 24.7, "longitude": 46.6})
    booking.refresh_from_db()
    assert booking.latitude is None


def test_the_end_is_read_against_the_start_so_overnight_and_morning_events_both_work():
    """2026-12-16: most events end after midnight, but a morning event ends the same day. An end at or before the start
    is the next day; the summary names that day."""
    from messaging.flows.front_desk import show_end

    overnight = {"date": "2026-12-15", "start": "19:00", "end": "02:00"}
    assert show_end(overnight, "ar") == "2:00 ص (صباح الأربعاء 16 ديسمبر)"
    assert show_end(overnight, "en") == (
        "2:00 am (the morning of Wednesday 16 December)")
    assert show_end({"date": "2026-12-15", "start": "09:00", "end": "11:00"}, "ar") == "11:00 ص"  # same morning
    assert show_end({"date": "2026-12-15", "start": "01:00", "end": "05:00"}, "ar") == "5:00 ص"  # same day
    assert show_end({"date": "", "start": "19:00", "end": "02:00"}, "ar") == "2:00 ص (اليوم التالي)"  # no date known


@pytest.mark.parametrize(("start", "end", "next_day"), [("19:00", "02:00", True), ("09:00", "11:00", False),
                                                        ("01:00", "05:00", False), ("20:00", "20:00", True)])
def test_a_website_booking_stores_which_day_it_ends(world, start, end, next_day):
    response = _post(_form(start=start, end=end))
    assert response.status_code == 200, response.json()
    booking = BookingRequest.objects.get()
    assert (booking.start_time.strftime("%H:%M"), booking.end_time.strftime("%H:%M"), booking.ends_next_day) == (
        start, end, next_day)
