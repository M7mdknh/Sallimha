"""Races proven with real concurrent PostgreSQL transactions (docs/06: an in-memory DB cannot prove this)."""

import threading
from datetime import timedelta

import pytest
from django.db import connection
from django.utils import timezone

from core.errors import DomainError
from ops.models import LIVE_TASK_STATUSES, Task
from ops.services import dispatch, intake
from tests.factories import assign, make_event, make_staff, open_shift
from tests.ops.dispatch_helpers import make_busy, parked_with_request

pytestmark = pytest.mark.django_db(transaction=True)


def _race(*fns):
    barrier = threading.Barrier(len(fns))
    results, errors = [None] * len(fns), [None] * len(fns)

    def run(i, fn):
        try:
            barrier.wait()
            results[i] = fn()
        except Exception as exc:  # noqa: BLE001
            errors[i] = exc
        finally:
            connection.close()

    threads = [threading.Thread(target=run, args=(i, fn)) for i, fn in enumerate(fns)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results, errors


def _world():
    from ops.models import Role
    event = make_event()
    sup = make_staff(event.org, Role.SUPERVISOR)
    valets = [make_staff(event.org) for _ in range(3)]
    assign(event, sup, *valets)
    for v in valets:
        open_shift(event, v, sup)
    return event, sup, valets


@pytest.mark.whatsapp_staff  # automatic offers: the retired flow only (ADR-0014)
def test_two_dispatchers_one_reservation():
    """AT-08."""
    event, sup, valets = _world()
    ticket, req = parked_with_request(valets[0], event)
    results, errors = _race(lambda: dispatch.dispatch_event(event.id), lambda: dispatch.dispatch_event(event.id))
    assert errors == [None, None]
    assert sum(len(r) for r in results) == 1
    assert Task.objects.filter(request=req, status__in=LIVE_TASK_STATUSES).count() == 1


def test_intake_and_retrieval_no_longer_contend_in_the_app():
    """AT-09 as revised by ADR-0014: a registration and a car to bring back can be held together, so a race between
    them gives the valet both, each exactly once."""
    event, sup, valets = _world()
    a, b, c = valets
    ticket, req = parked_with_request(b, event)
    make_busy(b)
    make_busy(c)
    results, errors = _race(lambda: intake.register_vehicle(a), lambda: dispatch.take_request(a, req.id))
    assert errors == [None, None] and results[1] == "taken"
    live = Task.objects.filter(assignee=a, status__in=LIVE_TASK_STATUSES)
    assert sorted(live.values_list("type", flat=True)) == ["INTAKE", "RETRIEVAL"]


def test_two_valets_take_the_same_request_and_exactly_one_gets_it():
    """ADR-0014: the open list under real concurrency — the first tap wins, the other is told it was taken."""
    event, sup, valets = _world()
    a, b, c = valets
    ticket, req = parked_with_request(c, event)
    results, errors = _race(lambda: dispatch.take_request(a, req.id), lambda: dispatch.take_request(b, req.id))
    assert errors == [None, None]
    assert sorted(results) == ["gone", "taken"]
    assert Task.objects.filter(ticket=ticket, status__in=LIVE_TASK_STATUSES).count() == 1
    req.refresh_from_db()
    assert req.state == "ACCEPTED"


@pytest.mark.whatsapp_staff
def test_intake_vs_retrieval_capacity():
    """AT-09 (retired valet WhatsApp flow): intake and retrieval contend on the same staff capacity."""
    event, sup, valets = _world()
    a, b, c = valets
    ticket, req = parked_with_request(b, event)
    make_busy(b)
    make_busy(c)
    results, errors = _race(lambda: intake.register_vehicle(a), lambda: dispatch.dispatch_event(event.id))
    live = Task.objects.filter(assignee=a, status__in=LIVE_TASK_STATUSES).count()
    assert live == 1
    intake_won = errors[0] is None
    offer_won = bool(results[1])
    assert intake_won != offer_won
    if not intake_won:
        assert isinstance(errors[0], DomainError) and errors[0].code in {"busy", "not_available"}


@pytest.mark.whatsapp_staff
def test_accept_races_expiry_single_winner():
    """AT-11."""
    event, sup, valets = _world()
    a = valets[0]
    ticket, req = parked_with_request(a, event)
    (task,) = dispatch.dispatch_event(event.id)
    deadline = timezone.now() + timedelta(milliseconds=50)
    Task.objects.filter(pk=task.pk).update(offer_sent_at=timezone.now(), offer_deadline=deadline)
    from messaging.models import MessageOutbox
    offer = MessageOutbox.objects.get(kind="valet.offer", task=task)
    payload = next(b[0] for b in offer.buttons if b[1] == "accept")
    results, errors = _race(lambda: dispatch.accept_task(a, payload, now=deadline),
                            lambda: dispatch.expire_offers(deadline + timedelta(milliseconds=1)))
    assert errors == [None, None]
    task.refresh_from_db()
    accepted = results[0] == "accepted"
    expired = results[1] == 1
    assert accepted != expired
    assert task.status == ("ACCEPTED" if accepted else "RELEASED")


def test_concurrent_request_taps_single_request():
    """AT-10 under real concurrency."""
    from ops.services import retrieval
    event, sup, valets = _world()
    ticket, req = parked_with_request(valets[0], event)
    from ops.models import RetrievalRequest
    RetrievalRequest.objects.all().delete()
    binding = ticket.bindings.get()
    results, errors = _race(*[lambda: retrieval.request_retrieval(binding, ticket) for _ in range(4)])
    assert errors == [None] * 4
    assert RetrievalRequest.objects.filter(ticket=ticket).count() == 1
    assert sum(1 for _, created in results if created) == 1


def test_one_valet_tapping_two_cars_at_once_gets_exactly_one():
    """ADR-0014: the database allows one live car per valet; the losing tap is told the valet is busy and its
    request stays on the list untouched."""
    from ops.models import AssignmentAttempt, RetrievalRequest

    event, sup, valets = _world()
    a, b, c = valets
    _t1, first = parked_with_request(b, event)
    _t2, second = parked_with_request(c, event)
    results, errors = _race(lambda: dispatch.take_request(a, first.id), lambda: dispatch.take_request(a, second.id))
    assert errors == [None, None]
    assert sorted(results) == ["busy", "taken"]
    assert Task.objects.filter(assignee=a, type="RETRIEVAL", status__in=LIVE_TASK_STATUSES).count() == 1
    loser = RetrievalRequest.objects.get(pk=(second if results[0] == "taken" else first).id)
    assert loser.state == "QUEUED" and loser.current_task_id is None
    assert not AssignmentAttempt.objects.filter(request=loser).exists()


@pytest.mark.whatsapp_staff  # one live task of any kind: the retired flow only
def test_a_registration_hand_over_racing_an_automatic_offer_leaves_the_valet_one_task():
    """Code review (19 Nov): the per-kind constraints no longer stop this in the retired flow, so the intake
    hand-over takes the dispatcher's lock like registration does."""
    event, sup, valets = _world()
    a, b, c = valets
    _ticket, _req = parked_with_request(b, event)
    pending = intake.register_vehicle(c)  # c's registration, to be handed to a
    make_busy(b)
    make_busy(c)
    results, errors = _race(lambda: dispatch.dispatch_event(event.id),
                            lambda: intake.transfer_intake(sup, pending, a, "called away"))
    assert Task.objects.filter(assignee=a, status__in=LIVE_TASK_STATUSES).count() == 1
    assert (errors[1] is None) != bool(results[0])  # exactly one of them reached a


def test_a_supervisors_hand_over_racing_a_valets_take_leaves_one_live_task():
    """B09-06 (app): handing a request to A while B takes it from the list: one of them gets it, never both."""
    event, sup, valets = _world()
    a, b, c = valets
    ticket, req = parked_with_request(c, event)
    results, errors = _race(lambda: dispatch.offer_request_to(sup, ticket, a),
                            lambda: dispatch.take_request(b, req.id))
    assert Task.objects.filter(ticket=ticket, status__in=LIVE_TASK_STATUSES).count() == 1
    assert (results[1] == "taken") != (errors[0] is None)  # exactly one succeeded


def test_accepting_a_handed_offer_racing_its_lapse_has_one_outcome():
    """B09-06 (app): the valet's accept at the last moment versus the worker's expiry: accepted or lapsed, not both."""
    event, sup, valets = _world()
    a, _b, c = valets
    ticket, _req = parked_with_request(c, event)
    offer = dispatch.offer_request_to(sup, ticket, a)
    deadline = Task.objects.get(pk=offer.pk).hard_deadline
    results, errors = _race(lambda: dispatch.accept_offer(a, offer.id, now=deadline - timedelta(milliseconds=1)),
                            lambda: dispatch.expire_offers(now=deadline + timedelta(milliseconds=1)))
    assert errors == [None, None]
    offer.refresh_from_db()
    assert (results[0] == "accepted") == (offer.status == "ACCEPTED")
    assert (results[1] == 1) == (offer.status != "ACCEPTED")


def test_a_delivery_racing_a_new_handover_hold_never_both_succeed():
    """B09-06 (app): either the car was delivered and the hold is refused, or the hold stands and delivery waits."""
    from ops.models import SafetyHold, Ticket
    from ops.services import handover, holds

    event, sup, valets = _world()
    a, _b, c = valets
    ticket, req = parked_with_request(c, event)
    assert dispatch.take_request(a, req.id) == "taken"
    task = Task.objects.get(request=req)
    assert handover.mark_ready_by(a, task.id) == "ready"
    results, errors = _race(lambda: handover.deliver(a, task.id),
                            lambda: holds.place_hold(sup, ticket, "Police interest", blocks_dispatch=False,
                                                     blocks_handover=True))
    ticket.refresh_from_db()
    delivered = ticket.state == Ticket.State.DELIVERED
    held = SafetyHold.objects.filter(ticket=ticket).exists()
    assert delivered != held
    assert (results[0] == "delivered") == delivered
    assert (errors[1] is None) == held
