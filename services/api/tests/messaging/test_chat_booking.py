"""Booking by chat, enhanced (ADR-0020 amendment, 2026-12-12): while the booking form waits for Meta's business
verification, the date and times are chosen from lists (or typed and understood), and the summary's Edit changes one
answer instead of starting again. Synthetic numbers; WhatsApp results are SIMULATED."""

from datetime import date, time, timedelta

import pytest
from django.utils import timezone

from core.crypto import keyed_hash
from messaging import outbox
from messaging.flows.front_desk import parse_date, parse_time
from messaging.models import Conversation, MessageOutbox
from ops.models import BookingRequest
from tests.wa import say, share_location, tap

STRANGER = "+966551117788"
DAY = date(2026, 12, 12)  # a Saturday


def _last():
    return MessageOutbox.objects.filter(to_phone_hash=keyed_hash(STRANGER, "phone")).order_by("-id").first()


def _payloads(row):
    return [b[0] for b in row.buttons]


def _step():
    return Conversation.objects.get(party_key=f"guest:{keyed_hash(STRANGER, 'phone')}").step


def _today():
    from messaging.flows.front_desk import _today

    return _today()


def _to_date(event_type="wedding"):
    say(STRANGER, "مرحبًا سلّمهم")
    tap(STRANGER, "desk:lang:ar")
    tap(STRANGER, "desk:menu:book")
    say(STRANGER, "Synthetic Organiser")
    tap(STRANGER, f"desk:type:{event_type}")
    say(STRANGER, "Synthetic Hall")
    share_location(STRANGER)


def _to_summary():
    _to_date()
    tap(STRANGER, f"desk:date:{(_today() + timedelta(days=3)).isoformat()}")
    tap(STRANGER, "desk:start:20:00")
    tap(STRANGER, "desk:until:01:00")
    tap(STRANGER, "desk:cars:50_150")
    tap(STRANGER, "desk:skip")


# --- the date --------------------------------------------------------------------------------------------------------

def test_the_date_is_chosen_from_the_next_eight_days(db, world):
    _to_date()
    ask = _last()
    assert ask.template == "frontdesk.book_date" and ask.params["__ui"] == {"kind": "list"}
    today = _today()
    days = [f"desk:date:{(today + timedelta(days=i)).isoformat()}" for i in range(8)]
    assert _payloads(ask) == [*days, "desk:back", "desk:cancel"]
    assert ask.buttons[0][2]["desc"] == "اليوم" and ask.buttons[1][2]["desc"] == "غدًا"
    tap(STRANGER, days[2])
    assert _step() == "book_start"


def test_a_typed_date_is_understood_and_a_bad_one_asked_again(db, world):
    _to_date()
    say(STRANGER, "غير معروف")
    assert _last().template == "frontdesk.book_date_invalid" and _step() == "book_date"
    assert len(_payloads(_last())) == 10  # the same list again
    target = _today() + timedelta(days=20)
    say(STRANGER, f"{target.day}/{target.month}")
    assert _step() == "book_start"


@pytest.mark.parametrize(("text", "expected"), [
    ("25/12", date(2026, 12, 25)), ("٢٥/١٢", date(2026, 12, 25)), ("25-12-2026", date(2026, 12, 25)),
    ("2027-01-05", date(2027, 1, 5)), ("5/1", date(2027, 1, 5)), ("20 ديسمبر", date(2026, 12, 20)),
    ("20 December", date(2026, 12, 20)), ("Dec 20", date(2026, 12, 20)), ("اليوم", DAY), ("بكرة", date(2026, 12, 13)),
    ("tomorrow", date(2026, 12, 13)), ("بعد بكرة", date(2026, 12, 14)),
])
def test_dates_are_read_in_arabic_and_english(text, expected):
    assert parse_date(text, DAY) == expected


@pytest.mark.parametrize("text", ["10/12/2026", "31/2", "1448-06-01", "next week", "", "45/1"])
def test_past_impossible_or_unclear_dates_are_refused(text):
    assert parse_date(text, DAY) is None


# --- the times -------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize(("event_type", "first", "last"), [
    ("wedding", "16:00", "23:00"), ("party", "16:00", "23:00"), ("conference", "07:00", "20:00"),
])
def test_start_times_suit_the_type_of_event(db, world, event_type, first, last):
    _to_date(event_type)
    tap(STRANGER, f"desk:date:{_today().isoformat()}")
    ask = _last()
    assert ask.template == "frontdesk.book_start" and ask.params["__ui"] == {"kind": "list"}
    times = _payloads(ask)[:-2]
    assert len(times) == 8 and times[0] == f"desk:start:{first}" and times[-1] == f"desk:start:{last}"
    assert ask.buttons[4][2]["title"] in ("8:00 م", "2:00 م")


def test_end_times_are_offered_as_durations_from_the_start(db, world):
    _to_date()
    tap(STRANGER, f"desk:date:{_today().isoformat()}")
    tap(STRANGER, "desk:start:20:00")
    ask = _last()
    assert ask.template == "frontdesk.book_end" and ask.params["start"] == "8:00 م"
    assert _payloads(ask) == ["desk:until:22:00", "desk:until:23:00", "desk:until:00:00", "desk:until:01:00",
                              "desk:until:02:00", "desk:until:04:00", "desk:until:08:00", "desk:back", "desk:cancel"]
    titles = [b[2] for b in ask.buttons[:7]]
    assert titles[0] == {"title": "10:00 م", "desc": "ساعتان"}
    assert titles[3] == {"title": "1:00 ص", "desc": "5 ساعات · اليوم التالي"}
    assert titles[6] == {"title": "8:00 ص", "desc": "12 ساعة · اليوم التالي"}


@pytest.mark.parametrize(("text", "expected"), [
    ("8:30 م", ("20:30", False)), ("٨ مساءً", ("20:00", False)), ("20:30", ("20:30", False)), ("8 pm", ("20:00", False)),
    ("8:15PM", ("20:15", False)), ("12 am", ("00:00", False)), ("12 ظهرًا", ("12:00", False)),
    ("9 صباحا", ("09:00", False)), ("8 ونص م", ("20:30", False)), ("08:00", ("08:00", False)),
    ("منتصف الليل", ("00:00", False)), ("8", ("08:00", True)), ("8:30", ("08:30", True)),
])
def test_times_are_read_in_arabic_and_english(text, expected):
    assert parse_time(text) == expected


@pytest.mark.parametrize("text", ["25:00", "8:75", "soon", "", "من 8 إلى 12"])
def test_unclear_times_are_refused(text):
    assert parse_time(text) == (None, False)


def test_a_start_without_am_or_pm_is_asked_with_two_buttons(db, world):
    _to_date()
    tap(STRANGER, f"desk:date:{_today().isoformat()}")
    say(STRANGER, "8:30")
    ask = _last()
    assert ask.template == "frontdesk.book_start_period" and _step() == "book_start"
    assert _payloads(ask) == ["desk:start:08:30", "desk:start:20:30", "desk:back"]
    tap(STRANGER, "desk:start:20:30")
    assert _step() == "book_end"


def test_a_typed_end_without_am_or_pm_is_the_next_one_after_the_start(db, world):
    _to_date()
    tap(STRANGER, f"desk:date:{_today().isoformat()}")
    say(STRANGER, "9 م")
    say(STRANGER, "1")
    assert _step() == "book_cars"
    say(STRANGER, "x")  # cars is a choice: asked again
    tap(STRANGER, "desk:cars:lt50")
    tap(STRANGER, "desk:skip")
    assert _last().params["start"] == "9:00 م" and _last().params["end"] == "1:00 ص (اليوم التالي)"


def test_an_end_equal_to_the_start_or_unclear_is_asked_again(db, world):
    _to_date()
    tap(STRANGER, f"desk:date:{_today().isoformat()}")
    tap(STRANGER, "desk:start:20:00")
    say(STRANGER, "8 م")
    assert _last().template == "frontdesk.book_time_invalid" and _step() == "book_end"
    tap(STRANGER, "desk:until:99:00")  # a forged choice changes nothing
    assert _step() == "book_end"


def test_a_chat_booking_reaches_the_team_with_its_real_date_and_times(db, world):
    _to_summary()
    tap(STRANGER, "desk:send")
    booking = BookingRequest.objects.get()
    assert booking.event_date == _today() + timedelta(days=3)
    assert (booking.start_time, booking.end_time, booking.ends_next_day) == (time(20), time(1), True)


def test_the_lists_fit_whatsapps_limits(db, world):
    _to_summary()
    tap(STRANGER, "desk:edit")
    for row in MessageOutbox.objects.filter(to_phone_hash=keyed_hash(STRANGER, "phone")):
        if (row.params.get("__ui") or {}).get("kind") != "list":
            continue
        sent = outbox.render(row, timezone.now())
        assert len(sent.buttons) <= 10
        assert all(len(title) <= 24 for _, title in sent.buttons), sent.buttons
        assert all(len(d) <= 72 for d in sent.descriptions)


# --- edit one answer -------------------------------------------------------------------------------------------------

def test_edit_lists_the_answers_with_their_current_values(db, world):
    _to_summary()
    tap(STRANGER, "desk:edit")
    ask = _last()
    assert ask.template == "frontdesk.book_edit" and ask.params["__ui"] == {"kind": "list"}
    assert _payloads(ask) == ["desk:fix:name", "desk:fix:type", "desk:fix:place", "desk:fix:date", "desk:fix:time",
                              "desk:fix:cars", "desk:fix:notes", "desk:back"]
    assert ask.buttons[0][2] == {"title": "الاسم", "desc": "Synthetic Organiser"}
    assert ask.buttons[4][2]["desc"] == "8:00 م – 1:00 ص"
    tap(STRANGER, "desk:back")
    assert _last().template == "frontdesk.book_summary"


def test_changing_the_date_returns_straight_to_the_summary(db, world):
    _to_summary()
    tap(STRANGER, "desk:edit")
    tap(STRANGER, "desk:fix:date")
    assert _last().template == "frontdesk.book_date" and _last().params["progress"] == ""
    new_day = _today() + timedelta(days=5)
    tap(STRANGER, f"desk:date:{new_day.isoformat()}")
    summary = _last()
    assert summary.template == "frontdesk.book_summary" and summary.params["start"] == "8:00 م"
    tap(STRANGER, "desk:send")
    assert BookingRequest.objects.get().event_date == new_day


def test_changing_the_time_asks_start_then_end_then_shows_the_summary(db, world):
    _to_summary()
    tap(STRANGER, "desk:edit")
    tap(STRANGER, "desk:fix:time")
    tap(STRANGER, "desk:start:18:00")
    assert _step() == "book_end"
    tap(STRANGER, "desk:until:22:00")
    assert _last().template == "frontdesk.book_summary" and _last().params["end"] == "10:00 م"


def test_changing_the_place_asks_for_its_location_too(db, world):
    _to_summary()
    tap(STRANGER, "desk:edit")
    tap(STRANGER, "desk:fix:place")
    say(STRANGER, "Another Synthetic Hall")
    assert _step() == "book_location"
    tap(STRANGER, "desk:skip")
    summary = _last()
    assert summary.template == "frontdesk.book_summary" and summary.params["place"] == "Another Synthetic Hall"


def test_back_from_the_changed_question_returns_to_the_summary_unchanged(db, world):
    _to_summary()
    tap(STRANGER, "desk:edit")
    tap(STRANGER, "desk:fix:name")
    tap(STRANGER, "desk:back")
    assert _last().template == "frontdesk.book_summary" and _last().params["name"] == "Synthetic Organiser"
