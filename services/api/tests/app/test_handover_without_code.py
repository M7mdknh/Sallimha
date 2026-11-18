"""Handover without a collection code (ADR-0014): Ready tells the customer to show their ticket; the valet compares
the ticket number and plate and taps Delivered. A safety hold still blocks handover. Customer messages are
SIMULATED."""

import pytest

from ops.models import Task, Ticket
from ops.services import retrieval
from tests.app.test_valet_api import park, post, register, take
from tests.console.conftest import login_as
from tests.factories import open_shift
from tests.wa import last


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def ready_car(ops):
    app = login_as(ops.valets[0])
    ticket_id = register(app)
    park(app, ticket_id)
    ticket = Ticket.objects.get(pk=ticket_id)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    offer = Task.objects.get(pk=take(app, ticket))
    assert post(app, f"/api/valet/tasks/{offer.id}/ready").status_code == 200
    ticket.refresh_from_db()
    return app, ticket, offer


def test_the_ready_message_names_the_ticket_and_pickup_point_and_carries_no_code(ops):
    _app, ticket, _offer = ready_car(ops)
    message = last(binding=ticket.bindings.get(), kind="guest.car_ready")
    venue = ops.event.venue
    assert message.params == {"ticket": f"#{ticket.display_number:03d}", "pickup_point": venue.pickup_point_ar}
    assert not ticket.codes.exists()


def test_a_number_corrected_while_the_car_waits_gets_the_ready_message_too(ops):
    _app, ticket, _offer = ready_car(ops)
    sup = login_as(ops.supervisor)
    assert post(sup, f"/api/tickets/{ticket.id}/correct-phone",
                {"phone": "0501234777", "reason": "Customer gave the wrong number"}).status_code == 200
    new = ticket.bindings.get(revoked_at__isnull=True)
    assert last(binding=new, kind="guest.car_ready") is not None and not ticket.codes.exists()


def test_the_app_no_longer_takes_a_code(ops):
    app, _ticket, offer = ready_car(ops)
    assert post(app, f"/api/valet/tasks/{offer.id}/code", {"code": "123456"}).status_code == 404


def test_a_car_ready_message_that_fails_raises_the_supervisors_issue(ops):
    """The customer may not know the car is waiting: as with the old ready message, a failure is one issue."""
    from django.utils import timezone

    from messaging import outbox
    from messaging.models import SimulatorControl
    from ops.models import Alert
    from ops.services.handover import announce_ready

    _app, ticket, _offer = ready_car(ops)
    outbox.send_due(timezone.now())  # everything queued so far goes out
    ticket.version += 1  # a fresh "car ready" (as after a correction), which the provider refuses
    ticket.save(update_fields=["version"])
    announce_ready(ticket, ticket.bindings.get())
    SimulatorControl.set_next("permanent")
    outbox.send_due(timezone.now())
    assert Alert.objects.filter(ticket=ticket, kind="guest_message_failed", acknowledged_at__isnull=True).count() == 1
