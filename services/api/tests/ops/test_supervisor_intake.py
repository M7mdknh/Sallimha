"""The supervisor registers cars at the entrance; valets park them from a waiting list or by the supervisor's offer
(ADR-0031). Synthetic people, numbers and cars; WhatsApp is SIMULATED."""

import uuid

import pytest
from django.utils import timezone

from core.errors import DomainError
from core.models import AuditEvent
from messaging.models import MessageOutbox
from ops.models import Task, Ticket
from ops.services import events, intake
from tests.console.conftest import login_as
from tests.factories import make_event, open_shift

GUEST = "+966501110001"


def _entry(plate="ABC 1234"):
    return intake.vehicle_entry("OTHER", text=plate, description="Synthetic sedan")


def _register(world, card=11, phone=GUEST, actor=None, plate="ABC 1234", **kw):
    return intake.register_by_supervisor(actor or world.supervisor, world.event, phone, _entry(plate),
                                         card_number=card, **kw)


def _post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


# --- registering ---------------------------------------------------------------------------------------------------

def test_the_supervisor_registers_a_car_without_a_job_and_the_customer_gets_the_ticket(world):
    ticket = _register(world)
    assert (ticket.state, ticket.display_number, ticket.registered_by_id) == ("RECEIVED", 11, world.supervisor.id)
    assert not Task.objects.filter(ticket=ticket).exists()  # nobody holds a job: the supervisor holds the car
    assert ticket.vehicle_plate == "ABC 1234" and ticket.bindings.get().language == "ar"
    assert MessageOutbox.objects.filter(kind="guest.ticket", ticket=ticket).exists()
    assert AuditEvent.objects.filter(action="ticket.register", entity_id=ticket.id, channel="console").exists()
    # several in a row, without waiting for anyone
    second = _register(world, card=12, phone="+966501110002", plate="XYZ 9")
    assert list(intake.waiting_cars(world.event)) == [ticket, second]


def test_only_a_supervisor_or_admin_of_the_open_project_registers(world):
    with pytest.raises(DomainError, match="forbidden"):
        _register(world, actor=world.valets[0])
    other = make_event(name="Elsewhere")  # another organisation
    with pytest.raises(DomainError, match="forbidden"):
        intake.register_by_supervisor(world.supervisor, other, GUEST, _entry(), card_number=11)
    assert _register(world, actor=world.admin).registered_by_id == world.admin.id
    world.event.status = world.event.Status.CLOSED
    world.event.save(update_fields=["status"])
    with pytest.raises(DomainError, match="event_closed"):
        _register(world, card=13, phone="+966501110003")


def test_a_card_in_use_or_a_possible_duplicate_is_refused_and_leaves_nothing(world):
    _register(world)
    with pytest.raises(DomainError, match="card_in_use"):
        _register(world, phone="+966501110002", plate="NEW 1")
    with pytest.raises(DomainError, match="possible_duplicate"):
        _register(world, card=12, phone="+966501110002")  # same plate still here
    assert Ticket.objects.count() == 1
    assert _register(world, card=12, phone="+966501110002", confirm_duplicate=True).display_number == 12


def test_a_waiting_car_leaves_the_list_when_cancelled_and_blocks_closing(world):
    ticket = _register(world)
    with pytest.raises(DomainError, match="custody_open"):
        events.close_event(world.admin, world.event)
    intake.cancel_ticket(world.supervisor, ticket, "customer left", guest_has_vehicle_and_keys=True)
    assert list(intake.waiting_cars(world.event)) == []


def test_valets_on_shift_are_alerted_only_when_alerts_are_on(world, settings):
    open_shift(world.event, world.valets[0], world.supervisor)
    open_shift(world.event, world.valets[1], world.supervisor)
    settings.VALET_WHATSAPP_ALERTS = True  # the request alert's switch alone sends nothing: own templates, own switch
    settings.VALET_PARK_ALERTS = False
    _register(world)
    assert not MessageOutbox.objects.filter(kind="valet.park_alert").exists()
    settings.VALET_PARK_ALERTS = True
    ticket = _register(world, card=12, phone="+966501110002", plate="XYZ 9")
    rows = MessageOutbox.objects.filter(kind="valet.park_alert", ticket=ticket)
    assert {r.staff_id for r in rows} == {world.valets[0].id, world.valets[1].id}
    assert rows[0].params["ticket"] == "#012"


def test_the_api_registers_and_the_live_page_lists_waiting_cars(world):
    client = login_as(world.supervisor)
    body = {"card_number": 21, "guest_phone": "0501110021", "guest_region": "SA", "language": "en",
            "plate_kind": "OTHER", "plate_text": "API 21", "make_other": "Synthetic"}
    response = _post(client, f"/api/events/{world.event.id}/intake", body)
    assert response.status_code == 200, response.json()
    assert response.json()["ticket"] == "#021"
    live = client.get(f"/api/events/{world.event.id}/live").json()
    (row,) = live["waiting"]
    assert (row["ticket"], row["offered_to"], row["registered_by"]) == ("#021", None, world.supervisor.full_name)
    assert _post(login_as(world.valets[0]), f"/api/events/{world.event.id}/intake", body).status_code in (403, 404)


def test_registered_at_is_now(world):
    before = timezone.now()
    assert _register(world).created_at >= before


# --- a valet takes a waiting car -----------------------------------------------------------------------------------

def test_a_valet_takes_a_waiting_car_and_parks_it_as_usual(world):
    from tests.ops.intake_helpers import JPEG

    valet = world.valets[0]
    open_shift(world.event, valet, world.supervisor)
    ticket = _register(world)
    app = login_as(valet)
    (row,) = app.get("/api/valet/work").json()["waiting"]
    assert (row["ticket_id"], row["ticket"], app.get("/api/valet/work").json()["can_park"]) == (ticket.id, "#011", True)
    assert _post(app, f"/api/valet/waiting/{ticket.id}/take").json() == {"outcome": "taken"}
    task = Task.objects.get(ticket=ticket)
    assert (task.type, task.status, task.assignee_id) == ("INTAKE", "ACCEPTED", valet.id)
    work = app.get("/api/valet/work").json()
    assert work["intake"]["step"] == "photos" and work["waiting"] == [] and work["can_park"] is False
    assert AuditEvent.objects.filter(action="ticket.take_waiting", entity_id=ticket.id).exists()
    for _ in range(intake.REQUIRED_PHOTOS):
        intake.attach_intake_media(valet, ticket, JPEG, "image/jpeg")
    intake.start_parking(valet, ticket)
    intake.record_location(valet, ticket, "A", "3")
    intake.complete_parking(valet, ticket, ticket.display_number)
    ticket.refresh_from_db()
    assert (ticket.state, ticket.parked_by_id, ticket.registered_by_id) == ("PARKED", valet.id, world.supervisor.id)


def test_the_first_valet_wins_and_a_busy_or_other_project_valet_is_refused(world):
    a, b, c = world.valets
    for v in (a, b):
        open_shift(world.event, v, world.supervisor)
    ticket = _register(world)
    assert intake.take_waiting(a, ticket.id) == "taken"
    assert intake.take_waiting(a, ticket.id) == "duplicate"
    assert intake.take_waiting(b, ticket.id) == "gone"
    second = _register(world, card=12, phone="+966501110002", plate="XYZ 9")
    assert intake.take_waiting(a, second.id) == "busy"  # one car in registration at a time
    other = make_event(org=world.org, name="Other night")
    from tests.factories import assign

    assign(other, c)
    open_shift(other, c, world.supervisor)
    assert _post(login_as(c), f"/api/valet/waiting/{second.id}/take").status_code == 404
    refused = _post(login_as(a), f"/api/valet/waiting/{second.id}/take")
    assert refused.status_code == 409 and refused.json()["code"] == "busy"


# --- the supervisor assigns a waiting car (an offer) ---------------------------------------------------------------

def test_an_assigned_car_is_an_offer_the_valet_accepts(world):
    a, b = world.valets[0], world.valets[1]
    for v in (a, b):
        open_shift(world.event, v, world.supervisor)
    ticket = _register(world)
    sup = login_as(world.supervisor)
    live = sup.get(f"/api/tickets/{ticket.id}").json()
    assert "offer_parking" in live["allowed_actions"]
    assert _post(sup, f"/api/tickets/{ticket.id}/offer-parking", {"valet_id": a.id}).status_code == 200
    task = Task.objects.get(ticket=ticket)
    assert (task.type, task.status, task.assignee_id) == ("INTAKE", "OFFERED", a.id) and task.hard_deadline
    assert intake.take_waiting(b, ticket.id) == "gone"  # offered: not on the list for others
    assert sup.get(f"/api/events/{world.event.id}/live").json()["waiting"][0]["offered_to"] == a.full_name
    app = login_as(a)
    offer = app.get("/api/valet/work").json()["intake"]
    assert (offer["step"], offer["deadline"] is not None) == ("offer", True)
    assert _post(app, f"/api/valet/tasks/{task.id}/accept").json() == {"outcome": "accepted"}
    task.refresh_from_db()
    assert task.status == "ACCEPTED" and app.get("/api/valet/work").json()["intake"]["step"] == "photos"
    assert AuditEvent.objects.filter(action="ticket.offer_parking", entity_id=ticket.id).exists()


def test_a_declined_or_lapsed_offer_puts_the_car_back_on_the_list(world):
    from datetime import timedelta

    from ops.services import dispatch

    a = world.valets[0]
    open_shift(world.event, a, world.supervisor)
    ticket = _register(world)
    task = intake.offer_parking_to(world.supervisor, ticket, a)
    assert _post(login_as(a), f"/api/valet/tasks/{task.id}/decline").json() == {"outcome": "declined"}
    task.refresh_from_db()
    assert task.status == "RELEASED" and list(intake.waiting_cars(world.event)) == [ticket]
    again = intake.offer_parking_to(world.supervisor, ticket, a)
    assert dispatch.expire_offers(timezone.now() + timedelta(hours=2)) == 1  # the worker's offer expiry
    again.refresh_from_db()
    assert again.status == "RELEASED" and list(intake.waiting_cars(world.event)) == [ticket]
    assert intake.accept_parking_offer(a, again.id) == "stale"


def test_an_offer_needs_a_free_valet_of_the_project_and_a_waiting_car(world):
    a, b = world.valets[0], world.valets[1]
    open_shift(world.event, a, world.supervisor)
    ticket = _register(world)
    with pytest.raises(DomainError, match="receiver_unavailable"):
        intake.offer_parking_to(world.supervisor, ticket, b)  # not on shift
    second = _register(world, card=12, phone="+966501110002", plate="XYZ 9")
    assert intake.take_waiting(a, second.id) == "taken"
    with pytest.raises(DomainError, match="receiver_unavailable"):
        intake.offer_parking_to(world.supervisor, ticket, a)  # already registering a car
    open_shift(world.event, b, world.supervisor)
    with pytest.raises(DomainError, match="invalid_state"):
        intake.offer_parking_to(world.supervisor, second, b)  # not waiting any more
    with pytest.raises(DomainError, match="forbidden"):
        intake.offer_parking_to(world.valets[2], ticket, a)



def test_an_offered_car_is_not_the_valets_until_they_accept(world):
    from tests.ops.intake_helpers import JPEG

    a = world.valets[0]
    open_shift(world.event, a, world.supervisor)
    ticket = _register(world)
    intake.offer_parking_to(world.supervisor, ticket, a)
    with pytest.raises(DomainError, match="not_intake_owner"):
        intake.attach_intake_media(a, ticket, JPEG, "image/jpeg")
    with pytest.raises(DomainError, match="not_intake_owner"):
        intake.start_parking(a, ticket)
    with pytest.raises(DomainError, match="forbidden"):
        intake.cancel_ticket(a, ticket, "start over", guest_has_vehicle_and_keys=True)
    app = login_as(a)
    assert _post(app, f"/api/valet/tickets/{ticket.id}/start-parking").status_code in (404, 409)  # refused
    assert _post(app, f"/api/valet/tickets/{ticket.id}/phone",
                 {"guest_phone": "0501110099", "guest_region": "SA", "language": "ar"}).status_code in (404, 409)
    ticket.refresh_from_db()
    assert (ticket.state, ticket.parking_started_at) == ("RECEIVED", None)


def test_a_customer_may_ask_for_the_car_while_it_still_waits_at_the_entrance(world):
    from ops.models import RetrievalRequest
    from ops.services import retrieval

    ticket = _register(world)
    req, _ = retrieval.request_retrieval(ticket.bindings.get(), ticket)
    assert req.state == RetrievalRequest.State.WAITING_FOR_PARKING  # handled once it is parked, as for any car
    assert list(intake.waiting_cars(world.event)) == [ticket]  # still waiting to be parked


def test_a_valet_who_registers_a_waiting_car_by_its_card_continues_it(world):
    """Owner, 2026-12-16: the valet received the car and typed it in the registration form with the same card: it is
    the waiting car, continued at the photos, not refused as a new car. The customer is not sent a second ticket."""
    a, b = world.valets[0], world.valets[1]
    for v in (a, b):
        open_shift(world.event, v, world.supervisor)
    ticket = _register(world)
    sent = MessageOutbox.objects.filter(kind="guest.ticket").count()
    app = login_as(a)
    body = {"card_number": 11, "guest_phone": "0501110001", "guest_region": "SA", "language": "ar",
            "plate_kind": "OTHER", "plate_text": "ABC 1234", "make_other": "Synthetic"}
    response = _post(app, "/api/valet/intake", body)
    assert response.status_code == 200, response.json()
    assert response.json() == {"id": ticket.id, "ticket": "#011"}
    assert Task.objects.get(ticket=ticket).assignee_id == a.id
    assert app.get("/api/valet/work").json()["intake"]["step"] == "photos"
    assert MessageOutbox.objects.filter(kind="guest.ticket").count() == sent and Ticket.objects.count() == 1
    # the same card for another plate is a mistake, said plainly
    other = _register(world, card=12, phone="+966501110002", plate="XYZ 9")
    refused = _post(login_as(b), "/api/valet/intake", {**body, "card_number": 12})
    assert refused.status_code == 409 and refused.json()["code"] == "card_waiting_other_car"
    assert not Task.objects.filter(ticket=other).exists()


def test_a_car_offered_to_the_valet_is_accepted_through_the_registration_form(world):
    a = world.valets[0]
    open_shift(world.event, a, world.supervisor)
    ticket = _register(world)
    offer = intake.offer_parking_to(world.supervisor, ticket, a)
    again = intake.register_with_guest(a, "0501110001", _entry(), card_number=11)
    offer.refresh_from_db()
    assert again.id == ticket.id and offer.status == "ACCEPTED"


def test_a_card_whose_hook_still_holds_an_earlier_projects_key_is_refused_at_the_entrance(world):
    """Owner, 2026-12-17: hooks belong to the place and keep a key across projects until it is released. A card whose
    hook still holds another car's key is refused when the car is registered (supervisor or valet), naming that car
    and project, instead of at parking."""
    from tests.factories import assign
    from tests.ops.intake_helpers import park

    earlier = make_event(venue=world.event.venue, org=world.org, name="Earlier night")
    other = world.valets[2]
    assign(earlier, other)
    open_shift(earlier, other, world.supervisor)
    park(other, earlier, phone="+966501110077", card=11)  # its key hangs on hook 11 at this place
    with pytest.raises(DomainError, match="card_hook_held") as refused:
        _register(world, card=11)
    assert refused.value.detail == {"ticket": "#011", "project": "Earlier night"}
    valet = world.valets[0]
    open_shift(world.event, valet, world.supervisor)
    with pytest.raises(DomainError, match="card_hook_held"):
        intake.register_with_guest(valet, "0501110005", _entry("NEW 5"), card_number=11)
    assert _register(world, card=12).display_number == 12  # another card is fine


def test_parking_on_a_hook_another_key_holds_names_that_car(world):
    from ops.models import KeyOccupancy
    from tests.factories import assign
    from tests.ops.intake_helpers import JPEG, park

    valet = world.valets[0]
    open_shift(world.event, valet, world.supervisor)
    ticket = _register(world, card=14)
    assert intake.take_waiting(valet, ticket.id) == "taken"
    intake.attach_intake_media(valet, ticket, JPEG, "image/jpeg")
    intake.start_parking(valet, ticket)
    intake.record_location(valet, ticket, "A", "1")
    earlier = make_event(venue=world.event.venue, org=world.org, name="Earlier night")
    assign(earlier, world.valets[2])
    open_shift(earlier, world.valets[2], world.supervisor)
    old = park(world.valets[2], earlier, phone="+966501110078", card=15)
    KeyOccupancy.objects.filter(ticket=old).update(hook_number=14)  # a key hung there after this car was registered
    with pytest.raises(DomainError, match="hook_occupied") as refused:
        intake.complete_parking(valet, ticket, 14)
    assert refused.value.detail == {"ticket": "#015", "project": "Earlier night"}
