"""Protected behaviour proven in the staff app (STAFF_CHANNEL=app), through the API, where only the retired flow had
tests (B09-01, B09-02, B09-03)."""

import uuid
from datetime import timedelta

import pytest
from django.utils import timezone

from core import worker
from ops.models import Alert, CustodyTransfer, KeyOccupancy, RetrievalRequest, Task, Ticket
from ops.services import dispatch, handover, holds
from tests.console.conftest import login_as
from tests.factories import open_shift
from tests.ops.dispatch_helpers import parked_with_request


def post(client, url, data=None):
    return client.post(url, data or {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def taken(ops):
    """A request the first valet took from the open list (accepted retrieval)."""
    ticket, req = parked_with_request(ops.valets[1], ops.event)
    assert dispatch.take_request(ops.valets[0], req.id) == "taken"
    return ticket, req, Task.objects.get(request=req)


def test_a_handover_hold_blocks_the_supervisors_assisted_handover_until_cleared(ops):
    ticket, _req, task = taken(ops)
    assert handover.mark_ready_by(ops.valets[0], task.id) == "ready"
    hold = holds.place_hold(ops.supervisor, ticket, "Ownership dispute", blocks_dispatch=False, blocks_handover=True)
    supervisor = login_as(ops.supervisor)
    body = {"method": "in_person_check", "reason": "Customer showed ID at the stand"}
    refused = post(supervisor, f"/api/tickets/{ticket.id}/assisted-handover", body)
    assert (refused.status_code, refused.json()["code"]) == (409, "handover_blocked")
    ticket.refresh_from_db()
    assert ticket.state == Ticket.State.READY
    holds.clear_hold(ops.supervisor, hold, "Dispute settled")
    assert post(supervisor, f"/api/tickets/{ticket.id}/assisted-handover", body).status_code == 200
    ticket.refresh_from_db()
    assert ticket.state == Ticket.State.DELIVERED
    assert not KeyOccupancy.objects.filter(ticket=ticket, released_at__isnull=True).exists()


def test_withdrawing_an_accepted_request_records_where_the_car_and_key_are(ops):
    """AT-57: after acceptance a withdrawal is a custody resolution, never a silent release."""
    ticket, req, task = taken(ops)
    supervisor = login_as(ops.supervisor)
    assert post(supervisor, f"/api/tickets/{ticket.id}/withdraw", {"reason": "Customer left"}).status_code == 409
    response = post(supervisor, f"/api/tickets/{ticket.id}/withdraw-with-custody",
                    {"zone_code": "A", "detail": "Back in its spot", "hook_number": 77, "reason": "Customer left"})
    assert response.status_code == 200, response.json()
    req.refresh_from_db()
    task.refresh_from_db()
    assert req.state == RetrievalRequest.State.WITHDRAWN and task.status != Task.Status.ACCEPTED
    transfer = CustodyTransfer.objects.get(ticket=ticket, kind=CustodyTransfer.Kind.WITHDRAWAL_RESOLUTION)
    assert transfer.from_staff_id == ops.valets[0].id and "77" in transfer.key_location
    assert KeyOccupancy.objects.get(ticket=ticket, released_at__isnull=True).hook_number == 77


def test_an_accepted_job_is_never_released_or_reassigned_automatically(ops):
    """AT-13: however long it takes, the worker only alerts; custody changes need a supervisor."""
    ticket, _req, task = taken(ops)
    later = timezone.now() + timedelta(hours=3)
    worker.run_once(now=later, worker_id="at13")
    task.refresh_from_db()
    assert (task.status, task.assignee_id) == (Task.Status.ACCEPTED, ops.valets[0].id)
    assert Task.objects.filter(ticket=ticket, status__in=["RESERVED", "OFFERED", "ACCEPTED"]).count() == 1
    assert Alert.objects.filter(kind="accepted_overdue", ticket=ticket).exists()
