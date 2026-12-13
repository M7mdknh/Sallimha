"""WhatsApp notices to valets (ADR-0028): an alert to the valets on shift when a request joins the open list, a staff
reply to a valet who writes during their project, and no customer ticket on a valet's number at their project.
Synthetic data; WhatsApp results are SIMULATED or built without any network call."""

import pytest
from django.utils import timezone

from core.errors import DomainError
from messaging import hooks, outbox
from messaging.models import MessageOutbox
from messaging.transport import build_cloud_request
from ops.models import RetrievalRequest
from ops.services import dispatch, events, intake, retrieval, shifts
from tests.factories import make_event, make_staff, open_shift
from tests.ops.intake_helpers import park
from tests.wa import say

GUEST = "+966501234567"


@pytest.fixture
def ops(world, settings):
    settings.VALET_WHATSAPP_ALERTS = True  # on after the template's approval
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def test_no_alert_is_queued_until_the_setting_is_on(world, settings):
    settings.VALET_WHATSAPP_ALERTS = False
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    ticket = park(world.valets[0], world.event, GUEST)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    assert not _alerts().exists()


def _alerts(ticket=None):
    rows = MessageOutbox.objects.filter(kind="valet.request_alert")
    return rows.filter(ticket=ticket) if ticket else rows


def test_a_request_alerts_every_valet_on_shift_and_nobody_else(ops):
    on_break = ops.valets[2]
    shifts.set_availability(on_break, False)  # unavailable: not alerted
    off_shift = make_staff(ops.org, name="Not on shift")
    from ops.models import EventAssignment

    EventAssignment.objects.create(event=ops.event, staff=off_shift)
    ticket = park(ops.valets[0], ops.event, GUEST)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    alerted = set(_alerts(ticket).values_list("staff_id", flat=True))
    assert alerted == {ops.valets[0].id, ops.valets[1].id}
    row = _alerts(ticket).first()
    assert row.params["ticket"] == f"#{ticket.display_number:03d}" and row.params["venue"] == ops.event.venue.name
    assert row.params["__ui"] == {"kind": "url", "url": "https://www.sallimhom.app/work", "cta_key": "open_app"}


def test_an_early_request_alerts_when_parking_ends(ops):
    valet = ops.valets[0]
    from tests.ops.intake_helpers import register_and_confirm, through_photos

    ticket = register_and_confirm(valet, ops.event, GUEST)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    assert not _alerts(ticket).exists()  # not on the list yet
    intake.confirm_guest_receipt(valet, ticket, True)
    through_photos(valet, ticket)
    intake.start_parking(valet, ticket)
    intake.record_location(valet, ticket, "A", "1")
    intake.complete_parking(valet, ticket, ticket.display_number)
    assert _alerts(ticket).count() == 3


def test_an_alert_is_dropped_once_the_request_is_taken(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    req, _ = retrieval.request_retrieval(ticket.bindings.get(), ticket)
    row = _alerts(ticket).first()
    assert hooks.still_relevant(row)
    assert dispatch.take_request(ops.valets[1], req.id) == "taken"
    assert not hooks.still_relevant(row)


def test_the_alert_is_a_template_outside_the_window_and_a_link_message_inside(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    row = _alerts(ticket).get(staff=ops.valets[1])
    payload = outbox.render(row, timezone.now())
    assert payload.mode == "template" and payload.buttons == []
    body = build_cloud_request(payload)
    assert body["template"]["name"] == "valet_request_alert_ar"  # the Arabic text is its own Utility template
    assert [c["type"] for c in body["template"]["components"]] == ["body"]  # the link is fixed in the template
    outbox.note_inbound(staff=ops.valets[1])
    session = build_cloud_request(outbox.render(row, timezone.now()))
    assert session["interactive"]["type"] == "cta_url"
    assert session["interactive"]["action"]["parameters"] == {"display_text": "افتح التطبيق",
                                                              "url": "https://www.sallimhom.app/work"}


# --- a valet is a customer only while none of their projects is open --------------------------------------------

def test_a_valet_writing_during_their_project_gets_the_staff_reply_not_the_menu(ops):
    valet = ops.valets[0]
    say(valet.phone_e164, "مرحبًا سلّمهم")
    row = MessageOutbox.objects.filter(staff=valet).latest("id")
    assert row.kind == "valet.on_duty" and row.params["__ui"]["kind"] == "url"
    assert not MessageOutbox.objects.filter(kind__startswith="frontdesk.").exists()


def test_once_their_projects_are_closed_a_valet_is_a_customer_again(ops):
    valet = make_staff(ops.org, name="Valet between projects")
    from ops.models import EventAssignment

    closed = make_event(venue=ops.event.venue, name="Last night")
    EventAssignment.objects.create(event=closed, staff=valet)
    events.close_event(ops.admin, closed)
    say(valet.phone_e164, "مرحبًا سلّمهم")
    assert MessageOutbox.objects.filter(kind="frontdesk.welcome").exists()
    assert not MessageOutbox.objects.filter(kind="valet.on_duty").exists()


def test_a_valets_number_cannot_be_a_customer_of_their_project(ops):
    from core.plate import saudi_plate  # noqa: F401 (the entry below is a Saudi plate)

    entry = intake.vehicle_entry("SAUDI", letters="ابح", digits="1234", description="سيارة")
    with pytest.raises(DomainError, match="guest_is_staff"):
        intake.register_with_guest(ops.valets[1], ops.valets[0].phone_e164, entry)
    ticket = park(ops.valets[0], ops.event, GUEST)
    with pytest.raises(DomainError, match="guest_is_staff"):
        retrieval.correct_guest_phone(ops.supervisor, ticket, ops.valets[2].phone_e164, "typo")


def test_a_valet_of_another_project_can_still_be_a_customer_here_and_request_their_car(ops):
    """Their own car, registered here while they work another open project: its ticket keeps working."""
    from ops.models import EventAssignment
    from tests.wa import button, last, tap

    elsewhere = make_event(venue=ops.event.venue, name="Another project here")
    their_valet = make_staff(ops.org, name="Valet with a car here")
    EventAssignment.objects.create(event=elsewhere, staff=their_valet)  # on duty elsewhere
    entry = intake.vehicle_entry("SAUDI", letters="ابح", digits="1234", description="سيارة")
    ticket = intake.register_with_guest(ops.valets[1], their_valet.phone_e164, entry)
    binding = ticket.bindings.get()
    intake.except_intake_requirement(ops.supervisor, ticket, "photos", "test")
    intake.start_parking(ops.valets[1], ticket)
    intake.record_location(ops.valets[1], ticket, "A", "1")
    intake.complete_parking(ops.valets[1], ticket, ticket.display_number)
    tap(their_valet.phone_e164, button(last(binding=binding, kind="guest.ticket"), "request_car"))
    assert RetrievalRequest.objects.get(ticket=ticket).state == "QUEUED"
    say(their_valet.phone_e164, "مرحبًا")
    assert not MessageOutbox.objects.filter(kind="valet.on_duty", staff=their_valet).exists()


def test_an_english_valet_gets_the_english_template_under_its_own_name(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    row = _alerts(ticket).get(staff=ops.valets[1])
    row.language = "en"
    body = build_cloud_request(outbox.render(row, timezone.now()))
    assert body["template"]["name"] == "valet_request_alert" and body["template"]["language"] == {"code": "en"}
