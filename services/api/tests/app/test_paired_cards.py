"""Paired cards (ADR-0022): the valet enters the number of the card handed to the customer; the ticket, the WhatsApp
ticket and the key tag share it. A number is held only while its car is with us. Synthetic data only."""

import pytest

from core.errors import DomainError
from messaging.models import MessageOutbox
from ops.models import Ticket
from ops.services import intake
from tests.app.test_valet_api import car, post
from tests.console.conftest import login_as
from tests.factories import open_shift


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def _register(client, card, phone="0501234567", plate="CRD 1001"):
    return post(client, "/api/valet/intake", {"guest_phone": phone, **car(plate), "card_number": card})


def test_the_ticket_takes_the_card_number_and_the_whatsapp_ticket_shows_it(ops):
    app = login_as(ops.valets[0])
    response = _register(app, 27)
    assert response.status_code == 200, response.json()
    assert response.json()["ticket"] == "#027"
    ticket = Ticket.objects.get(pk=response.json()["id"])
    assert ticket.display_number == 27
    sent = MessageOutbox.objects.filter(ticket=ticket, template="guest.ticket").get()
    assert sent.params["ticket"] == "#027"


def test_registration_needs_a_card_number_in_range(ops):
    app = login_as(ops.valets[0])
    body = {"guest_phone": "0501234567", **car("CRD 1002")}
    body.pop("card_number")
    assert post(app, "/api/valet/intake", body).status_code == 400
    assert _register(app, 0).status_code == 400
    assert _register(app, 1000).status_code == 400
    assert not Ticket.objects.exists()


def test_a_card_held_by_a_car_with_us_is_refused_and_nothing_is_registered(ops):
    assert _register(login_as(ops.valets[0]), 27).status_code == 200
    refused = _register(login_as(ops.valets[1]), 27, phone="0501234568", plate="CRD 2002")
    assert refused.status_code == 409 and refused.json()["code"] == "card_in_use"
    assert Ticket.objects.count() == 1


def test_a_card_is_free_again_once_its_registration_is_cancelled(ops):
    app = login_as(ops.valets[0])
    first = _register(app, 27).json()["id"]
    assert post(app, f"/api/valet/tickets/{first}/start-over",
                {"reason": "mistake", "guest_has_vehicle_and_keys": True}).status_code == 200
    assert Ticket.objects.get(pk=first).state == Ticket.State.CANCELLED
    again = _register(login_as(ops.valets[1]), 27, phone="0501234568", plate="CRD 2002")
    assert again.status_code == 200, again.json()
    assert Ticket.objects.filter(display_number=27).count() == 2


def test_a_card_number_is_per_project(ops):
    from tests.factories import make_event, open_shift

    assert _register(login_as(ops.valets[0]), 27).status_code == 200
    other = make_event(org=ops.org, name="Second night")
    valet = ops.valets[1]
    from ops.services import shifts

    shifts.end_shift(ops.supervisor, shifts.open_shift_for(valet))
    open_shift(other, valet, ops.supervisor)
    ticket = intake.register_vehicle(valet, card_number=27)
    assert ticket.event_id == other.id and ticket.display_number == 27


def test_registrations_without_a_card_skip_numbers_a_card_holds(ops):
    held = intake.register_vehicle(ops.valets[0], card_number=1)
    auto = intake.register_vehicle(ops.valets[1])
    assert (held.display_number, auto.display_number) == (1, 2)


def test_the_service_refuses_an_out_of_range_card(ops):
    with pytest.raises(DomainError, match="card_invalid"):
        intake.register_vehicle(ops.valets[0], card_number=0)
