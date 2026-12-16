"""Booking in one message (ADR-0020 amendment, 2026-12-12): while the booking form waits for Meta's business
verification, the customer gets one message listing the details, answers it once and gets the reference with what was
understood. Also: an answer reaches its question even while a customer-service conversation is open, and the menu
switches language. Synthetic numbers; WhatsApp results are SIMULATED."""

from datetime import date, time, timedelta

import pytest

from core.crypto import keyed_hash
from messaging.flows.booking_text import parse_date, parse_time, read_details
from messaging.models import Conversation, MessageOutbox
from ops.models import BookingRequest
from tests.wa import PIN, say, share_location, tap

STRANGER = "+966551117788"
DAY = date(2026, 12, 12)  # a Saturday

ARABIC = """الاسم: محمد التجريبي
نوع المناسبة: حفل زواج
المكان: قاعة تجريبية
الموقع (رابط خرائط قوقل إن وُجد):
التاريخ: {day}
الوقت (من – إلى): من 8 م إلى 1 ص
عدد السيارات تقريبًا: حوالي 120
ملاحظات: مدخلان"""


def _rows():
    return MessageOutbox.objects.filter(to_phone_hash=keyed_hash(STRANGER, "phone")).order_by("-id")


def _last():
    return _rows().first()


def _payloads(row):
    return [b[0] for b in row.buttons]


def _step():
    return Conversation.objects.get(party_key=f"guest:{keyed_hash(STRANGER, 'phone')}").step


def _today():
    from messaging.flows.front_desk import _today

    return _today()


def _book(lang="ar"):
    say(STRANGER, "مرحبًا سلّمهم")
    tap(STRANGER, f"desk:lang:{lang}")
    tap(STRANGER, "desk:menu:book")


def _future(days=9):
    day = _today() + timedelta(days=days)
    return day, f"{day.day}/{day.month}"


# --- the one message -------------------------------------------------------------------------------------------------

def test_booking_sends_the_instructions_then_a_plain_form_to_copy(db, world):
    _book()
    form, instructions = list(_rows()[:2])
    assert instructions.template == "frontdesk.book_details" and _payloads(instructions) == []  # no Cancel
    assert form.template == "frontdesk.book_details_form" and form.buttons == []  # plain text: easy to copy
    assert _step() == "book_details"


def test_the_filled_form_is_recorded_at_once_and_repeated_back(db, world):
    _book()
    day, typed = _future()
    say(STRANGER, ARABIC.format(day=typed))
    booking = BookingRequest.objects.get()
    assert (booking.contact_name, booking.event_type, booking.place_text, booking.cars_range, booking.notes) == (
        "محمد التجريبي", "wedding", "قاعة تجريبية", "50_150", "مدخلان")
    assert (booking.event_date, booking.start_time, booking.end_time, booking.ends_next_day) == (
        day, time(20), time(1), True)
    received, pin = list(_rows()[:2])[::-1]
    assert received.template == "frontdesk.book_received" and received.params["ref"] == f"B-{booking.id}"
    assert _payloads(received) == ["desk:restart"]  # Start over
    from datetime import timedelta

    from messaging.flows.front_desk import show_date

    next_day = show_date((day + timedelta(days=1)).isoformat(), "ar", year=False)  # ends after midnight, named
    assert f"8:00 م – 1:00 ص (صباح {next_day})" in received.params["details"]
    assert pin.template == "frontdesk.book_pin" and pin.params["__ui"]["kind"] == "location"  # no location written
    assert _step() == "book_pin"


def test_a_pin_sent_after_the_booking_is_added_to_it(db, world):
    _book()
    say(STRANGER, ARABIC.format(day=_future()[1]))
    share_location(STRANGER)
    booking = BookingRequest.objects.get()
    assert (booking.latitude, booking.location_name) == (PIN["latitude"], PIN["name"])
    assert _last().template == "frontdesk.book_pin_thanks" and _payloads(_last()) == ["desk:restart"]
    assert _step() == "idle"


def test_writing_after_the_booking_starts_again_instead_of_a_second_booking(db, world):
    _book()
    say(STRANGER, ARABIC.format(day=_future()[1]))
    say(STRANGER, "شكرا جزيلا لكم")
    assert BookingRequest.objects.count() == 1 and _last().template == "frontdesk.welcome"


def test_an_english_form_with_a_maps_link_needs_no_pin(db, world):
    _book("en")
    day, typed = _future(4)
    say(STRANGER, f"Name: Synthetic Organiser\nEvent type: Conference\nPlace: Synthetic Hotel\n"
                  f"Location (Google Maps link, if you have one): https://maps.app.goo.gl/synthetic\nDate: {typed}\n"
                  f"Time (from – to): 9 - 2\nApproximate number of cars: 40\nNotes:")
    booking = BookingRequest.objects.get()
    assert (booking.event_type, booking.cars_range, booking.location_name) == (
        "conference", "lt50", "https://maps.app.goo.gl/synthetic")
    assert (booking.start_time, booking.end_time, booking.ends_next_day) == (time(9), time(14), False)
    assert _last().template == "frontdesk.book_received" and _step() == "menu"
    assert _payloads(_last()) == ["desk:restart"]
    assert "Time: 9:00 am – 2:00 pm" in _last().params["details"]


def test_a_greeting_instead_of_the_details_asks_again(db, world):
    _book()
    say(STRANGER, "تمام")
    assert not BookingRequest.objects.exists() and _step() == "book_details"
    assert list(_rows()[:2])[1].template == "frontdesk.book_details_again"


def test_details_written_freely_are_kept_for_the_team(db, world):
    _book()
    say(STRANGER, "أبغى خدمة صف سيارات لزواج يوم الخميس في قاعة الورود")
    booking = BookingRequest.objects.get()
    assert booking.notes == "أبغى خدمة صف سيارات لزواج يوم الخميس في قاعة الورود"
    assert (booking.contact_name, booking.cars_range) == ("—", "unknown")


def test_an_old_cancel_button_starts_again_at_the_language(db, world):
    _book()
    tap(STRANGER, "desk:cancel")  # from a message sent before Cancel was removed
    assert _last().template == "frontdesk.welcome" and not BookingRequest.objects.exists()


# --- answers are not swallowed by an open customer-service conversation ---------------------------------------------

def test_an_answer_reaches_its_question_while_a_support_conversation_is_open(db, world):
    from ops.models import SupportMessage

    say(STRANGER, "مرحبًا سلّمهم")
    tap(STRANGER, "desk:lang:ar")
    tap(STRANGER, "desk:menu:support")
    say(STRANGER, "hello team")
    say(STRANGER, "القائمة")
    tap(STRANGER, "desk:menu:book")
    say(STRANGER, ARABIC.format(day=_future()[1]))
    assert BookingRequest.objects.count() == 1
    assert list(SupportMessage.objects.values_list("text", flat=True)) == ["hello team"]
    say(STRANGER, "one more thing for the team")  # between questions: to the team again
    assert SupportMessage.objects.count() == 2


# --- language --------------------------------------------------------------------------------------------------------

def test_the_language_comes_first_and_is_not_in_the_menu(db, world):
    say(STRANGER, "مرحبًا سلّمهم")
    assert _last().template == "frontdesk.welcome" and _payloads(_last()) == ["desk:lang:ar", "desk:lang:en"]
    tap(STRANGER, "desk:lang:en")
    menu = _last()
    assert menu.template == "frontdesk.menu" and menu.language == "en"
    assert not [p for p in _payloads(menu) if p.startswith("desk:lang")]
    tap(STRANGER, "desk:menu:book")
    assert list(_rows()[:2])[1].language == "en"


def test_start_over_after_a_finished_request_asks_the_language_again(db, world):
    _book()
    say(STRANGER, ARABIC.format(day=_future()[1]))
    tap(STRANGER, "desk:restart")
    assert _last().template == "frontdesk.welcome" and _step() == "lang"
    tap(STRANGER, "desk:lang:en")
    assert _last().template == "frontdesk.menu" and _last().language == "en"


def test_a_greeting_always_asks_the_language_first(db, world):
    say(STRANGER, "مرحبًا سلّمهم")
    tap(STRANGER, "desk:lang:ar")
    say(STRANGER, "القائمة")
    assert _last().template == "frontdesk.welcome"


# --- reading what was written ----------------------------------------------------------------------------------------

@pytest.mark.parametrize(("text", "expected"), [
    ("25/12", date(2026, 12, 25)), ("٢٥/١٢", date(2026, 12, 25)), ("25-12-2026", date(2026, 12, 25)),
    ("2027-01-05", date(2027, 1, 5)), ("5/1", date(2027, 1, 5)), ("20 ديسمبر", date(2026, 12, 20)),
    ("20 December", date(2026, 12, 20)), ("Dec 20", date(2026, 12, 20)), ("اليوم", DAY), ("بكرة", date(2026, 12, 13)),
    ("tomorrow", date(2026, 12, 13)), ("بعد بكرة", date(2026, 12, 14)),
])
def test_dates_are_read_in_arabic_and_english(text, expected):
    assert parse_date(text, DAY) == expected


@pytest.mark.parametrize("text", ["10/12/2026", "31/2", "1448-06-01", "next week", "", "45/1"])
def test_past_impossible_or_unclear_dates_are_not_read(text):
    assert parse_date(text, DAY) is None


@pytest.mark.parametrize(("text", "expected"), [
    ("8:30 م", ("20:30", False)), ("٨ مساءً", ("20:00", False)), ("20:30", ("20:30", False)), ("8 pm", ("20:00", False)),
    ("8:15PM", ("20:15", False)), ("12 am", ("00:00", False)), ("12 ظهرًا", ("12:00", False)),
    ("9 صباحا", ("09:00", False)), ("8 ونص م", ("20:30", False)), ("08:00", ("08:00", False)),
    ("منتصف الليل", ("00:00", False)), ("8", ("08:00", True)), ("8:30", ("08:30", True)),
])
def test_times_are_read_in_arabic_and_english(text, expected):
    assert parse_time(text) == expected


@pytest.mark.parametrize(("time_text", "event", "start", "end"), [
    ("من 8 م إلى 1 ص", "زواج", "20:00", "01:00"), ("8 - 12", "حفلة", "20:00", "00:00"),
    ("9 - 2", "مؤتمر", "09:00", "14:00"), ("8:30pm to 11", "party", "20:30", "23:00"),
    ("بعد العشاء", "زواج", "بعد العشاء", ""),
])
def test_a_time_range_is_read_with_sensible_am_and_pm(time_text, event, start, end):
    details = read_details(f"المناسبة: {event}\nالوقت: {time_text}", DAY)
    assert (details["start"], details["end"]) == (start, end)


def test_an_answer_on_the_line_after_its_label_is_read():
    details = read_details("الاسم:\nمحمد\nالتاريخ:\n25/12\nعدد السيارات:\n300 تقريبًا", DAY)
    assert (details["name"], details["date"], details["cars"]) == ("محمد", "2026-12-25", "150_300")


def test_unlabelled_lines_go_to_the_notes():
    details = read_details("الاسم: محمد\nنحتاج 4 موظفين\nNotes: VIP entrance", DAY)
    assert details["notes"] == "VIP entrance / نحتاج 4 موظفين"
