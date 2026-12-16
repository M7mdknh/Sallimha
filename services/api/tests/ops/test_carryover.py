import pytest

from core.errors import DomainError
from ops.models import CarryoverCase, Event, KeyOccupancy, Ticket
from ops.services import carryover, events, intake
from tests.factories import make_event, make_staff, open_shift
from tests.ops.intake_helpers import park, register_and_confirm, through_photos


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def test_unclaimed_requires_manager_approval_named_custodian(ops):
    """AT-24 (unclaimed part)."""
    ticket = park(ops.valets[0], ops.event)
    with pytest.raises(DomainError):
        carryover.propose_unclaimed(ops.supervisor, ticket, custodian="", plan="Night storage")
    case = carryover.propose_unclaimed(ops.supervisor, ticket, custodian="Venue security (Ali)", plan="Keep in B2")
    ticket.refresh_from_db()
    assert ticket.state == Ticket.State.PARKED  # a proposal changes nothing yet
    with pytest.raises(DomainError) as err:
        carryover.approve_unclaimed(ops.supervisor, case)
    assert err.value.code == "forbidden"
    carryover.approve_unclaimed(ops.manager, case)
    ticket.refresh_from_db()
    case.refresh_from_db()
    assert ticket.state == Ticket.State.UNCLAIMED and case.status == CarryoverCase.Status.APPROVED
    assert ticket.delivered_at is None  # never a fake delivery


def test_key_hook_reserved_across_events_until_explicit_release(ops):
    """AT-43 / AT-58."""
    ticket = park(ops.valets[0], ops.event)
    case = carryover.approve_unclaimed(ops.manager, carryover.propose_unclaimed(ops.supervisor, ticket,
                                                                               custodian="Security", plan="Hold"))
    next_event = make_event(venue=ops.event.venue, name="Next night")
    v = make_staff(ops.org)
    open_shift(next_event, v, ops.manager)
    with pytest.raises(DomainError) as err:  # the same tag number: refused at registration (2026-12-17)
        register_and_confirm(v, next_event, "+966501112222", card=ticket.display_number)
    assert err.value.code == "card_hook_held"
    with pytest.raises(DomainError):
        carryover.release_carryover(ops.supervisor, case, "collected_verified", "Owner collected")
    carryover.release_carryover(ops.manager, case, "collected_verified", "Owner showed ticket and ID in person")
    assert KeyOccupancy.objects.get(ticket=ticket, hook_number=ticket.display_number).release_reason == \
        "carryover_release"
    other = register_and_confirm(v, next_event, "+966501112222", card=ticket.display_number)
    through_photos(v, other)
    intake.start_parking(v, other)
    intake.record_location(v, other, "A", "1")
    intake.complete_parking(v, other, other.display_number)


@pytest.mark.parametrize(("handover", "dispatch", "method", "code"), [
    (True, False, "collected_verified", "handover_blocked"),
    (True, False, "moved_to_storage", "handover_blocked"),
    (False, True, "moved_to_storage", "hold_active"),
    (False, True, "other", "hold_active"),
])
def test_a_safety_hold_blocks_releasing_an_unclaimed_car_until_it_is_cleared(ops, handover, dispatch, method, code):
    """B02-16: a release takes the car and key off the venue's board, so it never bypasses an active hold; the admin
    clears the hold first, with a reason (holds are never bypassed: SYSTEM_OVERVIEW §4)."""
    from ops.services import holds

    ticket = park(ops.valets[0], ops.event)
    case = carryover.approve_unclaimed(ops.manager, carryover.propose_unclaimed(ops.supervisor, ticket,
                                                                               custodian="Security", plan="Hold"))
    hold = holds.place_hold(ops.supervisor, ticket, "Identity dispute", blocks_dispatch=dispatch,
                            blocks_handover=handover)
    with pytest.raises(DomainError) as err:
        carryover.release_carryover(ops.manager, case, method, "Owner showed ID")
    assert err.value.code == code
    case.refresh_from_db()
    assert case.status == CarryoverCase.Status.APPROVED
    assert KeyOccupancy.objects.filter(ticket=ticket, released_at__isnull=True).exists()  # the key stays reserved
    holds.clear_hold(ops.supervisor, hold, "Identity confirmed with the police report")
    carryover.release_carryover(ops.manager, case, method, "Owner showed ID")
    case.refresh_from_db()
    assert case.status == CarryoverCase.Status.RELEASED


def test_event_close_refused_with_open_custody(ops):
    park(ops.valets[0], ops.event)
    with pytest.raises(DomainError) as err:
        events.close_event(ops.manager, ops.event)
    assert err.value.code == "custody_open"


def test_event_close_allowed_after_reconciliation(ops):
    ticket = park(ops.valets[0], ops.event)
    carryover.approve_unclaimed(ops.manager, carryover.propose_unclaimed(ops.supervisor, ticket, custodian="Sec",
                                                                       plan="Hold"))
    from ops.models import Shift
    for shift in Shift.objects.filter(event=ops.event, ended_at__isnull=True):
        from ops.services import shifts
        shifts.end_shift(ops.supervisor, shift)
    with pytest.raises(DomainError):
        events.close_event(ops.supervisor, ops.event)
    events.close_event(ops.manager, ops.event)
    ops.event.refresh_from_db()
    assert ops.event.status == Event.Status.CLOSED and ops.event.closed_by == ops.manager
    assert CarryoverCase.objects.filter(ticket=ticket, status="APPROVED").exists()  # carryover remains visible


def test_open_carryover_case_blocks_new_requests_and_approval_rechecks(ops):
    """Security review regression: no request may slip in around an unclaimed proposal."""
    from ops.models import RetrievalRequest
    from ops.services import retrieval
    ticket = park(ops.valets[0], ops.event)
    case = carryover.propose_unclaimed(ops.supervisor, ticket, custodian="Security", plan="Hold")
    with pytest.raises(DomainError) as err:
        retrieval.request_retrieval(ticket.bindings.get(), ticket)
    assert err.value.code == "carryover_open"
    RetrievalRequest.objects.create(event=ops.event, ticket=ticket, state="QUEUED", requested_at=ticket.created_at,
                                    requested_via="guest_whatsapp")  # simulates a request that raced the proposal
    with pytest.raises(DomainError) as err:
        carryover.approve_unclaimed(ops.manager, case)
    assert err.value.code == "invalid_state"


def test_a_car_being_moved_cannot_be_proposed_approved_or_released_as_unclaimed(ops):
    """B02-03: a carryover named a custodian while a valet held the car and key on an accepted move."""
    from ops.services import relocation

    ticket = park(ops.valets[0], ops.event)
    case = carryover.propose_unclaimed(ops.supervisor, ticket, custodian="Security", plan="Hold")
    move = relocation.start_relocation(ops.supervisor, ticket, ops.valets[1], "To the storage zone")
    assert relocation.accept_move(ops.valets[1], move.id) == "accepted"
    with pytest.raises(DomainError) as err:
        carryover.approve_unclaimed(ops.manager, case)
    assert err.value.code == "car_being_moved"

    other = park(ops.valets[2], ops.event, phone="+966501234568")
    second = relocation.start_relocation(ops.supervisor, other, ops.valets[2], "Blocking the exit")
    with pytest.raises(DomainError) as err:
        carryover.propose_unclaimed(ops.supervisor, other, custodian="Security", plan="Hold")
    assert err.value.code == "car_being_moved"  # an offered move counts too: the car may be moving any moment
    relocation.cancel_relocation(ops.supervisor, second, reason="Not needed", car_returned=True)
    carryover.propose_unclaimed(ops.supervisor, other, custodian="Security", plan="Hold")
