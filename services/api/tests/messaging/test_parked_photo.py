"""The parked message (ADR-0016): the car's first drop-off photo and the Request my car button. Synthetic data only;
WhatsApp results here are SIMULATED (FakeTransport) or built without any network call."""

import pytest
from django.utils import timezone

from messaging import outbox
from messaging.models import MessageOutbox
from ops.models import Media, RetrievalRequest
from ops.services import intake
from tests.factories import open_shift
from tests.ops.intake_helpers import JPEG, park, register_and_confirm
from tests.wa import button, tap

GUEST = "+966501234567"


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def _parked(ticket) -> MessageOutbox:
    return MessageOutbox.objects.get(kind="guest.parked", ticket=ticket)


def test_parking_queues_the_first_drop_off_photo_with_the_request_button(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    row = _parked(ticket)
    first = Media.objects.filter(ticket=ticket, kind=Media.Kind.INTAKE).order_by("id").first()
    assert row.template == "guest.parked_photo"
    assert row.params == {"ticket": f"#{ticket.display_number:03d}", "__photo_id": first.id}
    assert [b[1] for b in row.buttons] == ["request_car"]
    assert row.binding == ticket.bindings.get(revoked_at__isnull=True)


def test_the_parked_message_button_requests_the_car(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    tap(GUEST, button(_parked(ticket), "request_car"))
    assert RetrievalRequest.objects.get(ticket=ticket).state == "QUEUED"


def test_the_first_message_button_still_works_after_parking(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    first = MessageOutbox.objects.get(kind="guest.ticket", ticket=ticket)
    tap(GUEST, button(first, "request_car"))
    assert RetrievalRequest.objects.filter(ticket=ticket).count() == 1


def test_without_a_photo_the_text_version_still_carries_the_button(ops):
    valet = ops.valets[0]
    ticket = register_and_confirm(valet, ops.event, GUEST)
    intake.confirm_guest_receipt(valet, ticket, True)
    intake.record_vehicle(valet, ticket, "ABC 1234")
    intake.except_intake_requirement(ops.supervisor, ticket, "photos", "camera failure")
    intake.start_parking(valet, ticket)
    intake.record_location(valet, ticket, "A", "12")
    intake.complete_parking(valet, ticket, 9)
    row = _parked(ticket)
    assert row.template == "guest.parked" and "__photo_id" not in row.params
    assert [b[1] for b in row.buttons] == ["request_car"]


def test_render_attaches_the_photo(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    payload = outbox.render(_parked(ticket), timezone.now())
    assert payload.template == "guest.parked_photo"
    assert payload.image == JPEG and payload.image_type == "image/jpeg"
    assert "__photo_id" not in payload.params and "صورتها" in payload.text
    assert [title for _p, title in payload.buttons] == ["اطلب سيارتي"]


def test_a_photo_deleted_before_the_send_falls_back_to_text_with_the_button(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    Media.objects.filter(ticket=ticket).update(deleted_at=timezone.now())
    payload = outbox.render(_parked(ticket), timezone.now())
    assert payload.template == "guest.parked" and payload.image is None
    assert "صورتها" not in payload.text and [t for _p, t in payload.buttons] == ["اطلب سيارتي"]


def test_a_photo_meta_would_refuse_falls_back_to_text(ops, settings):
    ticket = park(ops.valets[0], ops.event, GUEST)
    Media.objects.filter(ticket=ticket).update(content_type="image/webp")  # Meta: JPEG or PNG for us, 5 MB
    payload = outbox.render(_parked(ticket), timezone.now())
    assert payload.template == "guest.parked" and payload.image is None


def test_a_corrected_number_never_receives_the_parked_photo(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    row = _parked(ticket)
    ticket.bindings.update(revoked_at=timezone.now())
    from messaging import hooks

    assert not hooks.still_relevant(row)
