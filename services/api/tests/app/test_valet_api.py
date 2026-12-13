"""The valet app's API (ADR-0011): the whole intake-to-delivery journey without any staff WhatsApp message, and the
limits of what a valet may read or do. Customer messages are SIMULATED."""

import uuid
from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from messaging.models import MessageOutbox
from ops.models import ActionToken, RetrievalRequest, Task, Ticket
from ops.services import dispatch, retrieval
from tests.console.conftest import login_as
from tests.factories import next_card, open_shift, tag
from tests.ops.intake_helpers import JPEG
from tests.wa import button, last, tap

GUEST = "+966501234001"


def post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def photo(client, ticket_id, content=JPEG, name="car.jpg"):
    return client.post(f"/api/valet/tickets/{ticket_id}/photo",
                       {"photo": SimpleUploadedFile(name, content, content_type="image/jpeg")},
                       format="multipart", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def work(client):
    response = client.get("/api/valet/work")
    assert response.status_code == 200, response.content
    return response.json()


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def toyota_camry_white() -> dict:
    """A test car picked from the catalogue (ADR-0015); described as "تويوتا Camry أبيض"."""
    from ops.models import VehicleModel
    from ops.services.vehicles import ensure_catalogue

    ensure_catalogue()  # a test that flushed the database empties the migration-loaded catalogue
    camry = VehicleModel.objects.select_related("make").get(make__name_en="Toyota", name="Camry")
    return {"make_id": camry.make_id, "model_id": camry.id, "colour": "white"}


def car(vehicle: str) -> dict:
    """The structured entry (ADR-0013, ADR-0015) for a test car: its plate typed as an 'other' plate, and a Toyota
    Camry from the catalogue."""
    return {"plate_kind": "OTHER", "plate_text": vehicle, "card_number": next_card(), **toyota_camry_white()}


def register(client, phone=GUEST, vehicle="ABC 1234"):
    response = post(client, "/api/valet/intake", {"guest_phone": phone, **car(vehicle)})
    assert response.status_code == 200, response.content
    return response.json()["id"]


def park(client, ticket_id, hook=None):
    assert photo(client, ticket_id).status_code == 200
    assert post(client, f"/api/valet/tickets/{ticket_id}/start-parking").status_code == 200
    response = post(client, f"/api/valet/tickets/{ticket_id}/park", {"zone_code": "A", "detail": "12",
                                                                     "hook_number": hook or tag(ticket_id)})
    assert response.status_code == 200, response.content


def take(client, ticket) -> int:
    """The valet takes the ticket's waiting request from the open list (ADR-0014); returns the task id."""
    req = RetrievalRequest.objects.get(ticket=ticket, state="QUEUED")
    assert post(client, f"/api/valet/requests/{req.id}/take").json() == {"outcome": "taken"}
    return Task.objects.get(request=req, status="ACCEPTED").id


def hand(world, ticket, valet, now=None):
    """The supervisor hands the waiting request to a named valet (ADR-0014): an offer, accepted in the app."""
    return dispatch.offer_request_to(world.supervisor, ticket, valet, now=now)


def test_full_journey_in_the_app_without_any_staff_whatsapp_message(ops):
    valet = ops.valets[0]
    app = login_as(valet)
    home = work(app)
    assert home["task"] is None and home["shift"]["availability"] == "available"
    assert home["shift"]["event"]["name"] == ops.event.name  # the operation comes from the assignment
    assert [z["code"] for z in home["venue"]["zones"]] == ["A", "B"]

    ticket_id = register(app)
    ticket = Ticket.objects.get(pk=ticket_id)
    binding = ticket.bindings.get()
    assert last(binding=binding, kind="guest.ticket") is not None  # the customer's ticket is queued at once
    task = work(app)["intake"]
    assert (task["type"], task["step"]) == ("INTAKE", "photos")
    assert task["ticket"]["phone_masked"] == binding.phone_masked and GUEST not in str(task)

    for n in range(1, 5):
        assert photo(app, ticket_id).json()["count"] == n
    assert work(app)["intake"]["step"] == "start_parking"  # no receipt question (ADR-0013)
    assert post(app, f"/api/valet/tickets/{ticket_id}/start-parking").status_code == 200
    assert work(app)["intake"]["step"] == "park"
    parked = post(app, f"/api/valet/tickets/{ticket_id}/park", {"zone_code": "a", "detail": "12",
                                                                        "hook_number": tag(ticket_id)})
    assert parked.status_code == 200
    ticket.refresh_from_db()
    assert ticket.state == "PARKED" and ticket.parked_by_id == valet.id
    assert work(app)["intake"] is None

    tap(GUEST, button(last(binding=binding, kind="guest.ticket"), "request_car"))  # the customer, in WhatsApp
    assert dispatch.dispatch_all() == 0  # nothing is offered automatically (ADR-0014)
    (row,) = work(app)["requests"]  # the open list: the valet who parked it sees it marked theirs
    assert row["mine"] and (row["location"], row["hook"]) == ("A 12", tag(ticket_id))
    assert post(app, f"/api/valet/requests/{row['request_id']}/take").json() == {"outcome": "taken"}
    task = work(app)["task"]
    assert (task["type"], task["step"]) == ("RETRIEVAL", "bring")
    assert task["ticket"]["location"] == "A 12" and task["ticket"]["hook"] == tag(ticket_id)
    offer = Task.objects.get(pk=task["id"])
    assert post(app, f"/api/valet/tasks/{offer.id}/ready").status_code == 200
    # No collection code (ADR-0014): the customer is told the car is ready and to show their ticket; the valet
    # compares it and hands over with one tap.
    ready = last(binding=binding, kind="guest.car_ready")
    assert ready is not None and ready.params["ticket"] == f"#{ticket.display_number:03d}"
    assert last(binding=binding, kind="guest.ready") is None and not ticket.codes.exists()
    assert work(app)["task"]["step"] == "deliver"
    assert post(app, f"/api/valet/tasks/{offer.id}/code", {"code": "123456"}).status_code == 404
    assert post(app, f"/api/valet/tasks/{offer.id}/deliver").status_code == 200
    ticket.refresh_from_db()
    assert ticket.state == "DELIVERED" and ticket.delivered_by_id == valet.id
    from core.models import AuditEvent

    delivered = AuditEvent.objects.get(action="ticket.delivered", entity_id=ticket.id)
    assert delivered.summary["verification"] == "ticket_shown"
    home = work(app)
    assert home["task"] is None and [r["type"] for r in home["recent"]] == ["RETRIEVAL", "INTAKE"]

    # Nothing of the work was ever queued to staff: only the new-request notice of ADR-0028.
    assert set(MessageOutbox.objects.filter(staff__isnull=False).values_list("kind", flat=True)) <= {
        "valet.request_alert"}
    assert not ActionToken.objects.filter(staff__isnull=False).exists()
    assert last(binding=binding, kind="guest.delivered") is not None


def test_a_refused_number_or_vehicle_registers_nothing(ops):
    app = login_as(ops.valets[0])
    bad = post(app, "/api/valet/intake", {"guest_phone": "12", **car("ABC 1234")})
    assert bad.status_code == 409 and bad.json()["code"] == "phone_too_short"
    blank = post(app, "/api/valet/intake", {"guest_phone": GUEST, **car(" ")})
    assert blank.json()["code"] == "plate_other_invalid"
    assert blank.status_code in (400, 409)
    assert not Ticket.objects.exists() and work(app)["task"] is None


def test_double_tap_and_a_second_tab_never_register_or_deliver_twice(ops):
    valet = ops.valets[0]
    tab_one = login_as(valet)
    tab_two = login_as(valet)
    key = uuid.uuid4().hex
    body = {"guest_phone": GUEST, **car("ABC 1234")}
    first = tab_one.post("/api/valet/intake", body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    again = tab_one.post("/api/valet/intake", body, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert first.json() == again.json() and Ticket.objects.count() == 1
    other = post(tab_two, "/api/valet/intake", {"guest_phone": "+966501234002", **car("XYZ 77")})
    assert other.status_code == 409 and other.json()["code"] == "busy"  # one live task per valet
    ticket_id = first.json()["id"]
    park(tab_one, ticket_id)
    stale = post(tab_two, f"/api/valet/tickets/{ticket_id}/park", {"zone_code": "B", "detail": "1", "hook_number": 9})
    assert stale.status_code in (404, 409)
    ticket = Ticket.objects.get(pk=ticket_id)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    req = RetrievalRequest.objects.get(ticket=ticket)
    assert post(tab_one, f"/api/valet/requests/{req.id}/take").json() == {"outcome": "taken"}
    assert post(tab_two, f"/api/valet/requests/{req.id}/take").json() == {"outcome": "duplicate"}  # no change
    assert Task.objects.filter(type="RETRIEVAL", status="ACCEPTED").count() == 1
    task_id = Task.objects.get(type="RETRIEVAL").id
    declined = post(tab_two, f"/api/valet/tasks/{task_id}/decline")
    assert declined.status_code == 409 and Task.objects.get(pk=task_id).status == "ACCEPTED"


def test_an_unseen_handed_offer_lapses_at_the_hard_limit_and_returns_to_the_list(ops):
    first_valet, second_valet = ops.valets[0], ops.valets[1]
    app = login_as(first_valet)
    park(app, register(app))
    ticket = Ticket.objects.get()
    start = timezone.now()
    retrieval.request_retrieval(ticket.bindings.get(), ticket, now=start)
    offer = hand(ops, ticket, first_valet, now=start)
    assert dispatch.expire_offers(start + timedelta(seconds=45)) == 0  # never shown: only the hard limit applies
    assert dispatch.expire_offers(start + timedelta(seconds=61)) == 1
    late = post(app, f"/api/valet/tasks/{offer.id}/accept")
    assert late.status_code == 409 and late.json()["code"] == "stale"
    assert RetrievalRequest.objects.get().requested_at == start  # the customer's waiting time is not reset
    other = login_as(second_valet)
    assert [r["ticket"] for r in work(other)["requests"]] == ["#001"]  # back on the open list
    take(other, ticket)


def test_a_seen_offer_expires_after_its_response_window(ops):
    app = login_as(ops.valets[0])
    park(app, register(app))
    ticket = Ticket.objects.get()
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    offer = hand(ops, ticket, ops.valets[0])
    assert post(app, f"/api/valet/tasks/{offer.id}/shown").status_code == 200
    shown = work(app)["task"]
    offer.refresh_from_db()
    assert shown["deadline"] is not None and offer.offer_deadline - offer.offer_sent_at == timedelta(seconds=30)
    assert dispatch.expire_offers(offer.offer_deadline + timedelta(seconds=1)) == 1
    assert work(app)["task"] is None


def test_a_declined_offer_goes_back_on_the_open_list(ops):
    app = login_as(ops.valets[0])
    park(app, register(app))
    ticket = Ticket.objects.get()
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    offer = hand(ops, ticket, ops.valets[0])
    assert post(app, f"/api/valet/tasks/{offer.id}/decline").status_code == 200
    assert [r["ticket"] for r in work(login_as(ops.valets[1]))["requests"]] == ["#001"]  # back on the list


def test_parking_needs_the_photos_and_a_free_valid_hook(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    early = post(app, f"/api/valet/tickets/{ticket_id}/start-parking")
    assert early.status_code == 409 and early.json()["code"] == "photos_incomplete"
    not_an_image = photo(app, ticket_id, content=b"not an image")
    assert not_an_image.status_code == 409 and not_an_image.json()["code"] == "media_content_mismatch"
    park(app, ticket_id)
    other = login_as(ops.valets[1])
    second = register(other, phone="+966501234002", vehicle="XYZ 77")
    photo(other, second)
    post(other, f"/api/valet/tickets/{second}/start-parking")
    # The key tag must be this car's (ADR-0026): another car's tag is refused, with nothing recorded.
    wrong = post(other, f"/api/valet/tickets/{second}/park", {"zone_code": "A", "detail": "3",
                                                              "hook_number": tag(ticket_id)})
    assert wrong.status_code == 409 and wrong.json()["code"] == "tag_mismatch"
    assert Ticket.objects.get(pk=second).location_zone_id is None  # refused whole: no half-recorded location
    unknown = post(other, f"/api/valet/tickets/{second}/park", {"zone_code": "Z", "detail": "",
                                                                "hook_number": tag(second)})
    assert unknown.json()["code"] == "zone_invalid"


def test_early_request_is_kept_and_shown_to_the_valet_who_is_parking(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    ticket = Ticket.objects.get(pk=ticket_id)
    binding = ticket.bindings.get()
    tap(GUEST, button(last(binding=binding, kind="guest.ticket"), "request_car"))
    assert RetrievalRequest.objects.get().state == "WAITING_FOR_PARKING"
    assert work(app)["intake"]["ticket"]["early_request"] is True
    park(app, ticket_id)
    assert RetrievalRequest.objects.get().state == "QUEUED"


def test_availability_and_break(ops):
    app = login_as(ops.valets[0])
    assert post(app, "/api/valet/availability", {"available": False}).json()["availability"] == "unavailable"
    refused = post(app, "/api/valet/intake", {"guest_phone": GUEST, **car("ABC 1234")})
    assert refused.status_code == 409 and refused.json()["code"] == "not_available"
    assert post(app, "/api/valet/availability", {"available": True}).json()["availability"] == "available"
    ticket_id = register(app)
    assert post(app, "/api/valet/availability", {"available": False}).json()["availability"] == "break_pending"
    park(app, ticket_id)
    assert work(app)["shift"]["availability"] == "unavailable"  # the break starts when the car is parked


def test_no_shift_shows_the_assigned_operation_and_refuses_work(world):
    app = login_as(world.valets[0])
    home = work(app)
    assert home["shift"] is None and home["assigned"]["event"] == world.event.name
    refused = post(app, "/api/valet/intake", {"guest_phone": GUEST, **car("ABC 1234")})
    assert refused.status_code == 409 and refused.json()["code"] == "not_on_shift"


def test_a_valet_reads_and_acts_on_their_own_work_only(ops):
    mine, theirs = login_as(ops.valets[0]), login_as(ops.valets[1])
    ticket_id = register(mine)
    assert photo(theirs, ticket_id).status_code == 404
    assert post(theirs, f"/api/valet/tickets/{ticket_id}/start-parking").status_code == 404
    assert work(theirs)["task"] is None
    park(mine, ticket_id)
    ticket = Ticket.objects.get(pk=ticket_id)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    offer = hand(ops, ticket, ops.valets[0])
    for action in ("accept", "decline", "ready", "deliver"):
        assert post(theirs, f"/api/valet/tasks/{offer.id}/{action}").status_code == 404
    assert post(theirs, f"/api/valet/tasks/{offer.id}/code", {"code": "123456"}).status_code == 404
    assert Task.objects.get(pk=offer.id).status == "OFFERED"


@pytest.mark.parametrize("url", [
    "/api/events/", "/api/staff", "/api/carryover", "/api/config", "/api/outages", "/api/ops/dead-letters",
    "/api/integrations/whatsapp", "/api/dashboard",
])
def test_a_valet_account_has_no_console_access(ops, url):
    app = login_as(ops.valets[0])
    assert app.get(url).status_code == 403
    event = ops.event.id
    assert app.get(f"/api/events/{event}/live").status_code == 403
    assert app.get(f"/api/events/{event}/tickets?q=1").status_code == 403
    assert app.get(f"/api/events/{event}/export/guest-phones.csv").status_code == 403


def test_console_roles_cannot_use_the_valet_endpoints(ops):
    for person in (ops.supervisor, ops.admin):
        client = login_as(person)
        assert client.get("/api/valet/work").status_code == 403
        assert post(client, "/api/valet/intake", {"guest_phone": GUEST, **car("ABC 1234")}).status_code == 403


def test_signed_out_requests_are_refused(ops):
    from rest_framework.test import APIClient

    assert APIClient().get("/api/valet/work").status_code == 403


def test_handover_hold_blocks_delivery_in_the_app(ops):
    from ops.services import holds

    app = login_as(ops.valets[0])
    ticket_id = register(app)
    park(app, ticket_id)
    ticket = Ticket.objects.get(pk=ticket_id)
    binding = ticket.bindings.get()
    retrieval.request_retrieval(binding, ticket)
    task_id = take(app, ticket)
    post(app, f"/api/valet/tasks/{task_id}/ready")
    holds.place_hold(ops.supervisor, ticket, reason="Ownership dispute", blocks_dispatch=False, blocks_handover=True)
    assert work(app)["task"]["ticket"]["handover_blocked"] is True
    blocked = post(app, f"/api/valet/tasks/{task_id}/deliver")
    assert blocked.status_code == 409 and blocked.json()["code"] == "handover_blocked"
    assert Ticket.objects.get(pk=ticket_id).state == "READY"
