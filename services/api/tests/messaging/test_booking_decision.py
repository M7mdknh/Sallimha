"""The customer hears the team's decision on a booking request (ADR-0020 amendment 2026-12-14): a confirmation when
an admin turns it into a project, an apology when an admin declines it, once each, in the request's language, by
template when the 24-hour window has closed. Synthetic numbers; WhatsApp results are SIMULATED."""

import dataclasses
import uuid
from datetime import timedelta

from django.test import Client
from django.utils import timezone

from core.crypto import keyed_hash
from messaging.flows.front_desk import _today
from messaging.models import MessageOutbox
from messaging.outbox import render
from messaging.transport import build_cloud_request
from ops.models import BookingRequest
from tests.console.conftest import login_as
from tests.wa import say, tap

PAGE_PHONE = "+966551112299"
WA_PHONE = "+966551113377"


def _post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def _page_booking(language="en") -> int:
    day = (_today() + timedelta(days=10)).isoformat()
    body = {"name": "Synthetic Organiser", "phone": "055 111 2299", "event_type": "wedding", "place": "Synthetic Hall",
            "date": day, "start": "20:00", "end": "23:00", "cars": "50_150", "language": language}
    assert Client().post("/api/public/booking", body, content_type="application/json",
                         REMOTE_ADDR="203.0.113.9").status_code == 200
    return BookingRequest.objects.get().id


def _sent(phone):
    return MessageOutbox.objects.filter(to_phone_hash=keyed_hash(phone, "phone")).order_by("id")


def test_declining_tells_the_customer_once_by_template_when_no_window_is_open(world):
    booking_id = _page_booking("en")
    admin = login_as(world.admin)
    assert _post(admin, f"/api/requests/bookings/{booking_id}/status", {"status": "CONTACTED"}).status_code == 200
    assert not _sent(PAGE_PHONE).exists()  # being contacted is not a decision
    assert _post(admin, f"/api/requests/bookings/{booking_id}/status", {"status": "DECLINED"}).status_code == 200
    [row] = _sent(PAGE_PHONE)
    assert (row.kind, row.language, row.params) == ("booking.declined", "en", {"ref": f"B-{booking_id}"})
    payload = render(row, timezone.now())
    assert payload.mode == "template"  # the page's number never wrote to us
    request = build_cloud_request(payload)["template"]
    assert request["name"] == "booking_declined"
    assert [p["text"] for p in request["components"][0]["parameters"]] == [f"B-{booking_id}"]
    # declined again after reopening it: still one apology
    assert _post(admin, f"/api/requests/bookings/{booking_id}/status", {"status": "NEW"}).status_code == 200
    assert _post(admin, f"/api/requests/bookings/{booking_id}/status", {"status": "DECLINED"}).status_code == 200
    assert _sent(PAGE_PHONE).count() == 1


def test_turning_a_whatsapp_booking_into_a_project_confirms_it_in_arabic_with_date_and_place(world, settings):
    settings.WHATSAPP_BOOKING_FLOW_ID = "1234567890"
    from tests.wa import submit_form

    say(WA_PHONE, "مرحبًا سلّمهم")
    tap(WA_PHONE, "desk:lang:ar")
    tap(WA_PHONE, "desk:menu:book")
    day = (_today() + timedelta(days=5)).isoformat()
    submit_form(WA_PHONE, {"name": "Synthetic", "place": "Synthetic Hall", "type": "party", "cars": "lt50",
                           "date": day, "start": "18:00", "end": "22:00"})
    booking = BookingRequest.objects.get()
    before = _sent(WA_PHONE).count()
    admin = login_as(world.admin)
    made = _post(admin, f"/api/requests/bookings/{booking.id}/convert",
                 {"name": "Party", "starts_at_local": "2027-01-14T20:00", "venue_id": world.event.venue_id})
    assert made.status_code == 200, made.json()
    row = _sent(WA_PHONE).last()
    assert _sent(WA_PHONE).count() == before + 1 and row.kind == "booking.confirmed" and row.language == "ar"
    assert row.params == {"ref": booking.reference, "date": "الخميس 14 يناير 2027، 8:00 م",
                          "place": world.event.venue.name}
    payload = render(row, timezone.now())
    assert payload.mode == "session"  # the customer wrote minutes ago: a plain message inside the window
    assert "تم تأكيد حجزك" in payload.text and "الخميس 14 يناير 2027، 8:00 م" in payload.text
    # after the window: the Arabic template under its own name, variables in order
    request = build_cloud_request(dataclasses.replace(payload, mode="template"))["template"]
    assert request["name"] == "booking_confirmed_ar"
    assert [p["text"] for p in request["components"][0]["parameters"]][1:] == [
        "الخميس 14 يناير 2027، 8:00 م", world.event.venue.name]


def test_a_supervisor_cannot_decide_so_nothing_is_sent(world):
    booking_id = _page_booking()
    supervisor = login_as(world.supervisor)
    assert _post(supervisor, f"/api/requests/bookings/{booking_id}/status", {"status": "DECLINED"}).status_code == 403
    assert not _sent(PAGE_PHONE).exists()


def test_a_page_booking_hears_the_decision_without_being_marked_contacted(world):
    """Website customers always get their answer (owner, 2026-12-16): straight from New, a confirmation."""
    booking_id = _page_booking("ar")
    admin = login_as(world.admin)
    made = _post(admin, f"/api/requests/bookings/{booking_id}/convert",
                 {"name": "Wedding", "starts_at_local": "2027-01-14T20:00", "venue_id": world.event.venue_id})
    assert made.status_code == 200, made.json()
    [row] = _sent(PAGE_PHONE)
    assert (row.kind, row.language) == ("booking.confirmed", "ar")
    assert row.params["date"] == "الخميس 14 يناير 2027، 8:00 م"
    request = build_cloud_request(render(row, timezone.now()))["template"]  # never wrote to us: the template
    assert request["name"] == "booking_confirmed_ar"


def test_declining_a_page_booking_tells_the_customer_unless_the_admin_marks_it_spam(world):
    from core.models import AuditEvent

    admin = login_as(world.admin)
    booking_id = _page_booking("en")
    assert _post(admin, f"/api/requests/bookings/{booking_id}/status", {"status": "DECLINED"}).status_code == 200
    [row] = _sent(PAGE_PHONE)
    assert row.kind == "booking.declined"
    BookingRequest.objects.all().delete()
    MessageOutbox.objects.all().delete()

    spam_id = _page_booking("en")  # a junk request with someone else's number: the admin's own call
    assert _post(admin, f"/api/requests/bookings/{spam_id}/status",
                 {"status": "DECLINED", "notify_customer": False}).status_code == 200
    assert not _sent(PAGE_PHONE).exists()
    entry = AuditEvent.objects.filter(action="frontdesk.booking_status", entity_id=spam_id).latest("id")
    assert entry.summary["customer_told"] is False
