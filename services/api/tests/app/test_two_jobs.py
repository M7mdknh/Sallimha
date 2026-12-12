"""One car to bring back (or move) and one car being registered at the same time (ADR-0014), never two of the same
kind. Customer messages are SIMULATED."""


import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from ops.models import RetrievalRequest, Shift, Task, Ticket
from ops.services import dispatch, retrieval, shifts
from tests.app.test_valet_api import car, park, post, register, work
from tests.console.conftest import login_as
from tests.factories import open_shift


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def waiting_car(ops, valet_index=1, phone="+966501234002", hook=8):
    """A car parked by another valet and asked for by its customer."""
    other = login_as(ops.valets[valet_index])
    ticket_id = register(other, phone=phone, vehicle=f"OTH {hook}00")
    park(other, ticket_id)  # on its own tag's hook (ADR-0026)
    ticket = Ticket.objects.get(pk=ticket_id)
    retrieval.request_retrieval(ticket.bindings.get(), ticket)
    return ticket


def give_job(ops, valet, ticket):
    """The valet takes the waiting request from the open list (ADR-0014)."""
    req = RetrievalRequest.objects.get(ticket=ticket, state="QUEUED")
    assert dispatch.take_request(valet, req.id) == "taken"
    return Task.objects.get(request=req, status="ACCEPTED")


def test_a_valet_registering_a_car_can_take_a_car_to_bring_back(ops):
    ticket = waiting_car(ops)
    app = login_as(ops.valets[0])
    register(app, vehicle="REG 1000")  # a registration in progress
    offer = give_job(ops, ops.valets[0], ticket)
    assert post(app, f"/api/valet/tasks/{offer.id}/accept").status_code == 200
    home = work(app)
    assert (home["task"]["type"], home["task"]["step"]) == ("RETRIEVAL", "bring")
    assert (home["intake"]["type"], home["intake"]["step"]) == ("INTAKE", "photos")


def test_a_valet_bringing_a_car_back_can_register_a_new_car(ops):
    ticket = waiting_car(ops)
    app = login_as(ops.valets[0])
    offer = give_job(ops, ops.valets[0], ticket)
    assert post(app, f"/api/valet/tasks/{offer.id}/accept").status_code == 200
    register(app, vehicle="REG 2000")
    home = work(app)
    assert home["task"]["id"] == offer.id and home["intake"]["ticket"]["vehicle"].startswith("REG 2000")


def test_never_two_registrations_at_once(ops):
    app = login_as(ops.valets[0])
    register(app, vehicle="REG 3000")
    second = post(app, "/api/valet/intake", {"guest_phone": "0501234003", **car("REG 3001")})
    assert second.status_code == 409 and second.json()["code"] == "busy"


@pytest.mark.django_db
def test_the_database_refuses_two_cars_to_bring_back_for_one_valet(ops):
    first = waiting_car(ops)
    second = waiting_car(ops, valet_index=2, phone="+966501234003", hook=9)
    valet = ops.valets[0]
    now = timezone.now()
    Task.objects.create(event=ops.event, ticket=first, type=Task.Type.RETRIEVAL, status=Task.Status.ACCEPTED,
                        assignee=valet, reserved_at=now, accepted_at=now)
    with pytest.raises(IntegrityError), transaction.atomic():
        Task.objects.create(event=ops.event, ticket=second, type=Task.Type.RELOCATION, status=Task.Status.OFFERED,
                            assignee=valet, reserved_at=now)


def test_a_valet_with_a_car_to_bring_back_cannot_take_a_second_one(ops):
    ticket = waiting_car(ops)
    second = waiting_car(ops, valet_index=2, phone="+966501234003", hook=9)
    give_job(ops, ops.valets[0], ticket)
    req = RetrievalRequest.objects.get(ticket=second)
    assert dispatch.take_request(ops.valets[0], req.id) == "busy"


def test_a_break_starts_only_when_both_are_finished(ops):
    ticket = waiting_car(ops)
    app = login_as(ops.valets[0])
    intake_id = register(app, vehicle="REG 4000")
    offer = give_job(ops, ops.valets[0], ticket)
    assert post(app, f"/api/valet/tasks/{offer.id}/accept").status_code == 200
    assert shifts.set_availability(ops.valets[0], False) == "break_pending"
    assert post(app, f"/api/valet/tasks/{offer.id}/ready").status_code == 200
    assert post(app, f"/api/valet/tasks/{offer.id}/deliver").status_code == 200
    shift = Shift.objects.get(staff=ops.valets[0], ended_at__isnull=True)
    assert shift.break_pending and shift.availability == Shift.Availability.AVAILABLE  # still registering
    park(app, intake_id)
    shift.refresh_from_db()
    assert not shift.break_pending and shift.availability == Shift.Availability.UNAVAILABLE


def test_the_supervisor_sees_both_jobs_on_the_team_row(ops):
    ticket = waiting_car(ops)
    app = login_as(ops.valets[0])
    register(app, vehicle="REG 5000")
    offer = give_job(ops, ops.valets[0], ticket)
    assert post(app, f"/api/valet/tasks/{offer.id}/accept").status_code == 200
    live = login_as(ops.supervisor).get(f"/api/events/{ops.event.id}/live").json()
    (row,) = [m for m in live["team"] if m["staff_id"] == ops.valets[0].id]
    assert (row["task"]["type"], row["also"]["type"]) == ("RETRIEVAL", "INTAKE")
    assert row["free_for_job"] is False


def test_a_valet_only_registering_is_still_free_for_a_car_to_bring_back(ops):
    register(login_as(ops.valets[0]), vehicle="REG 6000")
    live = login_as(ops.supervisor).get(f"/api/events/{ops.event.id}/live").json()
    (row,) = [m for m in live["team"] if m["staff_id"] == ops.valets[0].id]
    assert row["status"] == "busy" and row["free_for_job"] is True


def test_a_registration_can_be_handed_to_a_valet_bringing_a_car_back_but_not_to_one_already_registering(ops):
    ticket = waiting_car(ops)
    give_job(ops, ops.valets[0], ticket)  # valet 0 is bringing a car back
    registering = login_as(ops.valets[2])
    register(registering, phone="+966501234011", vehicle="REG 7001")  # valet 2 is registering
    first = login_as(ops.valets[1])
    ticket_id = register(first, phone="+966501234012", vehicle="REG 7000")
    sup = login_as(ops.supervisor)
    busy = post(sup, f"/api/tickets/{ticket_id}/intake-transfer", {"to_staff_id": ops.valets[2].id, "reason": "x"})
    assert busy.status_code == 409 and busy.json()["code"] == "receiver_unavailable"
    moved = post(sup, f"/api/tickets/{ticket_id}/intake-transfer", {"to_staff_id": ops.valets[0].id, "reason": "x"})
    assert moved.status_code == 200, moved.content
    home = work(login_as(ops.valets[0]))
    assert home["task"]["type"] == "RETRIEVAL" and home["intake"]["step"] == "custody_ack"


def test_a_break_waits_for_the_car_when_the_registration_finishes_first(ops):
    ticket = waiting_car(ops)
    app = login_as(ops.valets[0])
    intake_id = register(app, vehicle="REG 8000")
    offer = give_job(ops, ops.valets[0], ticket)
    assert shifts.set_availability(ops.valets[0], False) == "break_pending"
    park(app, intake_id)  # the registration ends first
    shift = Shift.objects.get(staff=ops.valets[0], ended_at__isnull=True)
    assert shift.break_pending and shift.availability == Shift.Availability.AVAILABLE  # still bringing a car
    assert post(app, f"/api/valet/tasks/{offer.id}/ready").status_code == 200
    assert post(app, f"/api/valet/tasks/{offer.id}/deliver").status_code == 200
    shift.refresh_from_db()
    assert not shift.break_pending and shift.availability == Shift.Availability.UNAVAILABLE
