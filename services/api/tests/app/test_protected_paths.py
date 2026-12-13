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
from tests.factories import open_shift, tag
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
                    {"zone_code": "A", "detail": "Back in its spot", "hook_number": tag(ticket),
                     "reason": "Customer left"})
    assert response.status_code == 200, response.json()
    req.refresh_from_db()
    task.refresh_from_db()
    assert req.state == RetrievalRequest.State.WITHDRAWN and task.status != Task.Status.ACCEPTED
    transfer = CustodyTransfer.objects.get(ticket=ticket, kind=CustodyTransfer.Kind.WITHDRAWAL_RESOLUTION)
    assert transfer.from_staff_id == ops.valets[0].id and str(tag(ticket)) in transfer.key_location
    assert KeyOccupancy.objects.get(ticket=ticket, released_at__isnull=True).hook_number == tag(ticket)


def test_an_accepted_job_is_never_released_or_reassigned_automatically(ops):
    """AT-13: however long it takes, the worker only alerts; custody changes need a supervisor."""
    ticket, _req, task = taken(ops)
    later = timezone.now() + timedelta(hours=3)
    worker.run_once(now=later, worker_id="at13")
    task.refresh_from_db()
    assert (task.status, task.assignee_id) == (Task.Status.ACCEPTED, ops.valets[0].id)
    assert Task.objects.filter(ticket=ticket, status__in=["RESERVED", "OFFERED", "ACCEPTED"]).count() == 1
    assert Alert.objects.filter(kind="accepted_overdue", ticket=ticket).exists()


def test_an_incident_alone_does_not_block_the_handover(ops):
    """AT-22 in the app (B09-12): only an explicit safety hold blocks; opening an incident does not."""
    from ops.services import incidents

    ticket, _req, task = taken(ops)
    assert handover.mark_ready_by(ops.valets[0], task.id) == "ready"
    incidents.open_incident(ops.supervisor, ops.event, "damage", "Scratch on the rear bumper", ticket=ticket)
    assert handover.deliver(ops.valets[0], task.id) == "delivered"


def test_withdrawing_a_handed_request_cancels_the_offer(ops):
    """AT-54 in the app (B09-11): a request handed to a named valet can be withdrawn before they accept."""
    from ops.services import retrieval

    ticket, req = parked_with_request(ops.valets[1], ops.event)
    offer = dispatch.offer_request_to(ops.supervisor, ticket, ops.valets[2])
    retrieval.withdraw_request(ops.supervisor, req, "Customer decided to stay")
    req.refresh_from_db()
    offer.refresh_from_db()
    assert req.state == RetrievalRequest.State.WITHDRAWN and offer.status not in ("RESERVED", "OFFERED", "ACCEPTED")
    assert dispatch.accept_offer(ops.valets[2], offer.id) == "stale"


def test_repeated_taps_and_an_early_delivered_change_nothing(ops):
    """B09-09: Ready and Delivered twice, Delivered before Ready; the key hook is released exactly once."""
    ticket, _req, task = taken(ops)
    assert handover.deliver(ops.valets[0], task.id) != "delivered"  # not ready yet
    assert handover.mark_ready_by(ops.valets[0], task.id) == "ready"
    assert handover.mark_ready_by(ops.valets[0], task.id) == "duplicate"
    assert handover.deliver(ops.valets[0], task.id) == "delivered"
    assert handover.deliver(ops.valets[0], task.id) == "duplicate"
    ticket.refresh_from_db()
    assert ticket.state == Ticket.State.DELIVERED
    assert not KeyOccupancy.objects.filter(ticket=ticket, released_at__isnull=True).exists()


def test_a_number_corrected_while_waiting_does_not_stop_the_car_being_taken(ops):
    """B09-10: the correction revokes the old binding; the waiting request still goes through to delivery."""
    from ops.services import retrieval

    ticket, req = parked_with_request(ops.valets[1], ops.event)
    retrieval.correct_guest_phone(ops.supervisor, ticket, "+966501234599", "Customer gave a wrong digit")
    assert dispatch.take_request(ops.valets[0], req.id) == "taken"
    task = Task.objects.get(request=req)
    assert handover.mark_ready_by(ops.valets[0], task.id) == "ready"
    assert handover.deliver(ops.valets[0], task.id) == "delivered"


def test_a_full_flow_writes_no_phone_number_code_or_token_to_the_logs(ops, caplog):
    """AT-49 (B09-15, B10-11): everything logged during a registration-to-delivery flow, as the configured handler
    writes it, holds no customer number, action token or secret."""
    import io
    import logging

    from core.logging import MaskingFilter
    from messaging import inbound, outbox
    from messaging.simulator import build_message_payload, post_inbound

    root = logging.getLogger()
    handler = next(h for h in root.handlers if any(isinstance(f, MaskingFilter) for f in h.filters))
    stream, previous = io.StringIO(), handler.stream
    handler.setStream(stream)
    previous_level = root.level
    root.setLevel(logging.DEBUG)
    try:
        ticket, req = parked_with_request(ops.valets[1], ops.event)
        post_inbound(build_message_payload(from_phone="+966501234567", text="where is my car? 0501234567"))
        inbound.process_inbox(timezone.now())
        assert dispatch.take_request(ops.valets[0], req.id) == "taken"
        task = Task.objects.get(request=req)
        handover.mark_ready_by(ops.valets[0], task.id)
        handover.deliver(ops.valets[0], task.id)
        outbox.send_due(timezone.now())
        logging.getLogger("sallimha.test").warning("probe +966501234567 token=v1:abcdefghijklmnopqrstu")
    finally:
        handler.setStream(previous)
        root.setLevel(previous_level)
    written = stream.getvalue()
    assert "probe" in written  # the handler did write
    assert "501234567" not in written and "v1:abcdefghijklmnop" not in written
    flow_phone = ticket.bindings.get().phone_masked  # the flow's own customer (B13-08)
    from core.crypto import decrypt_text

    number = decrypt_text(ticket.bindings.get().phone_enc).lstrip("+")
    assert number[-9:] not in written, flow_phone


@pytest.mark.parametrize("value", ["EXCELLENT", "OKAY", "POOR"])
def test_rating_outcomes_in_the_app(ops, value):
    """AT-23 in the app (B10-12): every rating is recorded against the delivering valet; poor raises a critical alert
    and a complaint incident and is acknowledged to the customer; nothing is sent to staff on WhatsApp (ADR-0011).
    How the app tells the valet about an excellent rating is an open owner decision (decisions-needed V4)."""
    from messaging.models import MessageOutbox
    from ops.models import Incident, Rating
    from ops.services import ratings

    ticket, _req, task = taken(ops)
    handover.mark_ready_by(ops.valets[0], task.id)
    assert handover.deliver(ops.valets[0], task.id) == "delivered"
    ticket.refresh_from_db()
    binding = ticket.bindings.order_by("-id").first()
    assert ratings.record_rating(binding, ticket, value, source_message_id=f"wamid.{value}") is not None
    assert Rating.objects.get(ticket=ticket).delivering_valet_id == ops.valets[0].id
    assert ratings.record_rating(binding, ticket, value, source_message_id=f"wamid.{value}-again") is None  # once
    poor = value == "POOR"
    assert Alert.objects.filter(kind="poor_rating", ticket=ticket).exists() == poor
    assert Incident.objects.filter(ticket=ticket).exists() == poor
    assert MessageOutbox.objects.filter(kind="guest.poor_ack", ticket=ticket).exists() == poor
    # Only the new-request notices of ADR-0028 ever reach staff on WhatsApp; no step of the work does.
    assert set(MessageOutbox.objects.filter(staff__isnull=False).values_list("kind", flat=True)) <= {
        "valet.request_alert"}
