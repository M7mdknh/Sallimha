"""Valets choose their work (ADR-0014): every free valet sees every waiting request at once and the first to take one
gets it; the parker's car is only marked. Nothing is offered automatically in the app. A request nobody takes turns
late, raises the supervisor's issue, and the supervisor may hand it to a named valet. Customer messages are
SIMULATED."""

from datetime import timedelta

import pytest
from django.utils import timezone

from core.models import AuditEvent
from messaging.models import MessageOutbox
from ops.models import Alert, RetrievalRequest, Task, Ticket
from ops.services import dispatch, holds, retrieval, shifts
from tests.app.test_valet_api import park, post, register, work
from tests.console.conftest import login_as
from tests.factories import make_event, open_shift, tag


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def requested(ops, valet_index=0, phone="+966501234001", vehicle="ABC 1234", hook=None, ago_s=0):
    app = login_as(ops.valets[valet_index])
    ticket_id = register(app, phone=phone, vehicle=vehicle)
    park(app, ticket_id, hook=hook)
    ticket = Ticket.objects.get(pk=ticket_id)
    req, _ = retrieval.request_retrieval(ticket.bindings.get(), ticket,
                                         now=timezone.now() - timedelta(seconds=ago_s))
    return ticket, req


def take(client, req):
    return post(client, f"/api/valet/requests/{req.id}/take")


def test_every_free_valet_sees_the_waiting_car_and_the_parker_sees_it_marked(ops):
    ticket, req = requested(ops)
    parker, other = work(login_as(ops.valets[0])), work(login_as(ops.valets[1]))
    for home, mine in ((parker, True), (other, False)):
        (row,) = home["requests"]
        assert (row["request_id"], row["ticket"], row["mine"], row["level"]) == (req.id, "#001", mine, "ok")
        assert row["vehicle"] == "ABC 1234 تويوتا Camry أبيض"
        assert (row["location"], row["hook"]) == ("A 12", tag(ticket))
        assert home["can_take"] is True


def test_reading_the_list_changes_nothing(ops):
    _ticket, req = requested(ops)
    app = login_as(ops.valets[1])
    work(app)
    work(app)
    req.refresh_from_db()
    assert req.state == "QUEUED" and not Task.objects.filter(type="RETRIEVAL").exists()


def test_nothing_is_offered_automatically_in_the_app(ops):
    _ticket, req = requested(ops)
    assert dispatch.dispatch_all() == 0
    req.refresh_from_db()
    assert req.state == "QUEUED"


def test_the_first_tap_wins_and_the_customer_is_told(ops):
    ticket, req = requested(ops)
    first, second = login_as(ops.valets[1]), login_as(ops.valets[2])
    assert take(first, req).json() == {"outcome": "taken"}
    late = take(second, req)
    assert late.status_code == 409 and late.json()["code"] == "request_taken"
    ticket.refresh_from_db()
    task = Task.objects.get(ticket=ticket, type="RETRIEVAL")
    assert (ticket.state, task.status, task.assignee_id) == ("RETRIEVING", "ACCEPTED", ops.valets[1].id)
    assert MessageOutbox.objects.filter(ticket=ticket, kind="guest.accepted").exists()
    assert work(first)["task"]["step"] == "bring" and work(second)["requests"] == []
    taken = AuditEvent.objects.get(action="dispatch.taken", entity_id=ticket.id)
    assert taken.summary["parker"] is False


def test_a_repeated_tap_by_the_same_valet_is_calm(ops):
    _ticket, req = requested(ops)
    app = login_as(ops.valets[0])
    assert take(app, req).json() == {"outcome": "taken"}
    assert take(app, req).json() == {"outcome": "duplicate"}


def test_a_valet_on_break_or_already_bringing_a_car_cannot_take_another(ops):
    _first, req = requested(ops)
    _second, other = requested(ops, valet_index=1, phone="+966501234002", vehicle="XYZ 9")
    resting = login_as(ops.valets[2])
    shifts.set_availability(ops.valets[2], False)
    assert work(resting)["can_take"] is False
    refused = take(resting, req)
    assert refused.status_code == 409 and refused.json()["code"] == "not_available"
    busy = login_as(ops.valets[0])
    assert take(busy, req).json()["outcome"] == "taken"
    assert work(busy)["can_take"] is False
    again = take(busy, other)
    assert again.status_code == 409 and again.json()["code"] == "busy"


def test_a_valet_registering_a_car_can_still_take_one(ops):
    _ticket, req = requested(ops)
    app = login_as(ops.valets[1])
    register(app, phone="+966501234009", vehicle="REG 1")
    assert work(app)["can_take"] is True
    assert take(app, req).json() == {"outcome": "taken"}
    home = work(app)
    assert home["task"]["type"] == "RETRIEVAL" and home["intake"]["type"] == "INTAKE"


def test_a_held_car_is_not_listed_and_cannot_be_taken(ops):
    ticket, req = requested(ops)
    holds.place_hold(ops.supervisor, ticket, reason="Damage check", blocks_dispatch=True, blocks_handover=False)
    app = login_as(ops.valets[1])
    assert work(app)["requests"] == []
    refused = take(app, req)
    assert refused.status_code == 409 and refused.json()["code"] == "request_taken"


def test_a_valet_of_another_operation_neither_sees_nor_takes_it(ops):
    _ticket, req = requested(ops)
    stranger = ops.valets[2]
    shift = shifts.open_shift_for(stranger)
    shifts.end_shift(ops.supervisor, shift)
    other_event = make_event(venue=ops.event.venue, name="Other night")
    open_shift(other_event, stranger, ops.manager)
    app = login_as(stranger)
    assert work(app)["requests"] == []
    assert take(app, req).status_code == 404


def test_waiting_requests_turn_late_then_very_late_and_raise_the_supervisors_issue(ops):
    cfg = dispatch.timings(ops.event)
    _a, late = requested(ops, ago_s=cfg["wait_warning_s"] + 5)
    _b, later = requested(ops, valet_index=1, phone="+966501234002", vehicle="XYZ 9",
                          ago_s=cfg["wait_critical_s"] + 5)
    rows = {r["request_id"]: r["level"] for r in work(login_as(ops.valets[2]))["requests"]}
    assert rows == {late.id: "late", later.id: "very_late"}
    assert list(rows) == [later.id, late.id]  # the longest wait first
    dispatch.raise_alerts()
    kinds = set(Alert.objects.filter(acknowledged_at__isnull=True).values_list("kind", flat=True))
    assert {"wait_warning", "wait_critical"} <= kinds


def test_the_supervisor_hands_a_waiting_request_to_a_named_valet(ops):
    ticket, req = requested(ops)
    sup = login_as(ops.supervisor)
    assert "offer_to" in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    response = post(sup, f"/api/tickets/{ticket.id}/offer-to", {"valet_id": ops.valets[1].id})
    assert response.status_code == 200, response.content
    assert "offer_to" not in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]  # offered now
    app = login_as(ops.valets[1])
    task = work(app)["task"]
    assert (task["type"], task["step"]) == ("RETRIEVAL", "offer")
    assert work(login_as(ops.valets[2]))["requests"] == []  # reserved for that valet while the offer lasts
    assert post(app, f"/api/valet/tasks/{task['id']}/accept").status_code == 200
    assert work(app)["task"]["step"] == "bring"
    handed = AuditEvent.objects.get(action="dispatch.handed", entity_id=ticket.id)
    assert handed.actor_id == ops.supervisor.id and handed.summary["valet"] == ops.valets[1].id


def test_a_handed_request_that_lapses_returns_to_the_list(ops):
    ticket, req = requested(ops)
    sup = login_as(ops.supervisor)
    assert post(sup, f"/api/tickets/{ticket.id}/offer-to", {"valet_id": ops.valets[1].id}).status_code == 200
    offer = Task.objects.get(ticket=ticket, status="OFFERED")
    dispatch.expire_offers(offer.hard_deadline + timedelta(seconds=1))
    req.refresh_from_db()
    assert req.state == "QUEUED"
    assert [r["request_id"] for r in work(login_as(ops.valets[2]))["requests"]] == [req.id]


def test_the_supervisor_cannot_hand_it_to_a_valet_on_break_or_already_bringing_a_car(ops):
    ticket, _req = requested(ops)
    shifts.set_availability(ops.valets[1], False)
    sup = login_as(ops.supervisor)
    refused = post(sup, f"/api/tickets/{ticket.id}/offer-to", {"valet_id": ops.valets[1].id})
    assert refused.status_code == 409 and refused.json()["code"] == "receiver_unavailable"
    assert RetrievalRequest.objects.get(ticket=ticket).state == "QUEUED"


def test_a_valet_cannot_hand_out_work(ops):
    ticket, _req = requested(ops)
    app = login_as(ops.valets[0])
    assert post(app, f"/api/tickets/{ticket.id}/offer-to", {"valet_id": ops.valets[1].id}).status_code == 403


def _moving(ops, ticket):
    """A supervisor's move of the same car is offered (the ticket stays PARKED with a live RELOCATION task)."""
    from ops.services import relocation

    return relocation.start_relocation(ops.supervisor, ticket, ops.valets[2], "make room")


def test_a_car_being_moved_is_not_taken_and_the_valet_is_not_told_they_are_busy(ops):
    ticket, req = requested(ops)
    _moving(ops, ticket)
    response = take(login_as(ops.valets[1]), req)
    assert response.status_code == 409 and response.json()["code"] == "request_taken"  # not "busy"


def test_a_car_being_moved_is_not_offered_to_hand_over(ops):
    ticket, _req = requested(ops)
    _moving(ops, ticket)
    sup = login_as(ops.supervisor)
    assert "offer_to" not in sup.get(f"/api/tickets/{ticket.id}").json()["allowed_actions"]
    refused = post(sup, f"/api/tickets/{ticket.id}/offer-to", {"valet_id": ops.valets[1].id})
    assert refused.status_code == 409 and refused.json()["code"] == "invalid_state"  # the car, not the valet


@pytest.mark.parametrize("who", ["has_job", "other_event", "supervisor"])
def test_the_supervisor_cannot_hand_a_request_to_an_ineligible_receiver(ops, who):
    ticket, req = requested(ops)
    if who == "has_job":
        other, other_req = requested(ops, valet_index=2, phone="+966501234003", vehicle="JOB 1")
        assert dispatch.take_request(ops.valets[1], other_req.id) == "taken"
        receiver = ops.valets[1]
    elif who == "other_event":
        receiver = ops.valets[1]
        shifts.end_shift(ops.supervisor, shifts.open_shift_for(receiver))
        open_shift(make_event(venue=ops.event.venue, name="Other night"), receiver, ops.manager)
    else:
        receiver = ops.supervisor
    refused = post(login_as(ops.supervisor), f"/api/tickets/{ticket.id}/offer-to", {"valet_id": receiver.id})
    assert refused.status_code == 409 and refused.json()["code"] == "receiver_unavailable"
    req.refresh_from_db()
    assert req.state == "QUEUED" and not Task.objects.filter(ticket=ticket).exclude(type="INTAKE").exists()
