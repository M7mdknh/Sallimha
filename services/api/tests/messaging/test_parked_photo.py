"""The parked message (ADR-0016, ADR-0023): the customer's digital card, with the car's first drop-off photo, and the
Request my car button. Synthetic data only; WhatsApp results here are SIMULATED (FakeTransport) or built without any
network call."""

import io

import pytest
from django.utils import timezone
from PIL import Image

from messaging import card, outbox
from messaging.models import MessageOutbox
from ops.models import Media, RetrievalRequest
from ops.services import intake, retrieval
from tests.factories import open_shift
from tests.ops.intake_helpers import JPEG, park, register_and_confirm
from tests.wa import button, tap

GUEST = "+966501234567"


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def _parked(ticket, binding=None) -> MessageOutbox:
    binding = binding or ticket.bindings.get(revoked_at__isnull=True)
    return MessageOutbox.objects.get(kind="guest.parked", ticket=ticket, binding=binding)


def _real_photo(ticket) -> None:
    """Replaces the stored drop-off photos' bytes with a real (synthetic) JPEG, so the card can draw it."""
    out = io.BytesIO()
    Image.new("RGB", (800, 600), "#8a9bb0").save(out, "JPEG")
    from ops.services import media

    for photo in Media.objects.filter(ticket=ticket):
        media.storage().put(photo.storage_key, out.getvalue(), "image/jpeg")


def _size(image: bytes) -> tuple[int, int]:
    return Image.open(io.BytesIO(image)).size


def test_parking_queues_the_card_with_the_first_photo_and_the_request_button(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    row = _parked(ticket)
    first = Media.objects.filter(ticket=ticket, kind=Media.Kind.INTAKE).order_by("id").first()
    assert row.template == "guest.parked_photo"
    assert row.params == {"ticket": f"#{ticket.display_number:03d}", "__card": True, "__photo_id": first.id}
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


def test_without_a_photo_the_card_is_still_sent_with_the_button(ops):
    valet = ops.valets[0]
    ticket = register_and_confirm(valet, ops.event, GUEST)
    intake.confirm_guest_receipt(valet, ticket, True)
    intake.record_vehicle(valet, ticket, "ABC 1234")
    intake.except_intake_requirement(ops.supervisor, ticket, "photos", "camera failure")
    intake.start_parking(valet, ticket)
    intake.record_location(valet, ticket, "A", "12")
    intake.complete_parking(valet, ticket, 9)
    row = _parked(ticket)
    assert row.template == "guest.parked_photo" and "__photo_id" not in row.params and row.params["__card"]
    payload = outbox.render(row, timezone.now())
    assert payload.template == "guest.parked_photo" and payload.image_type == "image/jpeg"
    assert _size(payload.image) == (card.WIDTH, card.BAND + card.FOOT)  # the card alone
    assert [b[1] for b in row.buttons] == ["request_car"]


def test_render_draws_the_card_with_the_photo_below(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    _real_photo(ticket)
    payload = outbox.render(_parked(ticket), timezone.now())
    assert payload.template == "guest.parked_photo" and payload.image_type == "image/jpeg"
    assert payload.image[:3] == b"\xff\xd8\xff" and payload.image != JPEG
    assert _size(payload.image) == (card.WIDTH, card.BAND + card.PHOTO)
    assert len(payload.image) <= card.MAX_BYTES
    assert not {"__photo_id", "__card"} & set(payload.params) and "بطاقتها" in payload.text
    assert [title for _p, title in payload.buttons] == ["اطلب سيارتي"]


def test_the_card_reads_the_ticket_in_the_customers_language(ops, monkeypatch):
    ticket = park(ops.valets[0], ops.event, GUEST)
    drawn = []
    monkeypatch.setattr(card, "render", lambda data, photo=None: drawn.append(data) or b"\xff\xd8\xffcard")
    outbox.render(_parked(ticket), timezone.now())
    ticket.refresh_from_db()
    assert drawn == [card.CardData(number=f"#{ticket.display_number:03d}", plate=ticket.vehicle_plate,
                                   car=drawn[0].car, venue=ticket.event.venue.name, language="ar")]


def test_a_photo_deleted_before_the_send_leaves_the_card_without_it(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    _real_photo(ticket)
    Media.objects.filter(ticket=ticket).update(deleted_at=timezone.now())
    payload = outbox.render(_parked(ticket), timezone.now())
    assert payload.template == "guest.parked_photo"
    assert _size(payload.image) == (card.WIDTH, card.BAND + card.FOOT)
    assert [t for _p, t in payload.buttons] == ["اطلب سيارتي"]


def test_a_photo_meta_would_refuse_is_left_off_the_card(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    _real_photo(ticket)
    Media.objects.filter(ticket=ticket).update(content_type="image/webp")  # Meta: JPEG or PNG for us, 5 MB
    payload = outbox.render(_parked(ticket), timezone.now())
    assert _size(payload.image) == (card.WIDTH, card.BAND + card.FOOT)


def test_a_card_that_cannot_be_drawn_falls_back_to_text_with_the_button(ops, monkeypatch):
    ticket = park(ops.valets[0], ops.event, GUEST)

    def broken(data, photo=None):
        raise OSError("font missing")

    monkeypatch.setattr(card, "render", broken)
    payload = outbox.render(_parked(ticket), timezone.now())
    assert payload.template == "guest.parked" and payload.image is None
    assert "بطاقتها" not in payload.text and [t for _p, t in payload.buttons] == ["اطلب سيارتي"]


def test_a_message_queued_before_the_card_still_sends_the_photo_alone(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    row = _parked(ticket)
    row.params = {k: v for k, v in row.params.items() if k != "__card"}
    row.save(update_fields=["params"])
    payload = outbox.render(row, timezone.now())
    assert payload.template == "guest.parked_photo" and payload.image == JPEG


def test_a_corrected_number_never_receives_the_old_card(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    row = _parked(ticket)
    ticket.bindings.update(revoked_at=timezone.now())
    from messaging import hooks

    assert not hooks.still_relevant(row)


def test_a_number_corrected_after_parking_gets_its_own_card(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    old = _parked(ticket)
    binding = retrieval.correct_guest_phone(ops.supervisor, ticket, "+966509998877", "wrong number")
    new = _parked(ticket, binding)
    assert new.id != old.id and new.params["__card"] and [b[1] for b in new.buttons] == ["request_car"]
    from messaging import hooks

    assert hooks.still_relevant(new) and not hooks.still_relevant(old)


def test_the_card_is_still_sent_while_the_car_is_being_brought(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    row = _parked(ticket)
    ticket.state = "RETRIEVING"
    ticket.save(update_fields=["state"])
    from messaging import hooks

    assert hooks.still_relevant(row)


# --- transports ------------------------------------------------------------------------------------------------------

from messaging import transport  # noqa: E402
from messaging.transport import CloudApiTransport, OutboundPayload, build_cloud_request  # noqa: E402


def _photo_payload(mode, buttons=(("v1:req", "اطلب سيارتي"),)):
    return OutboundPayload(outbox_id=1, to_phone="+966501234567", mode=mode, template="guest.parked_photo",
                           language="ar", text="تم ركن مركبتك", params={"ticket": "#012"}, buttons=list(buttons),
                           image=JPEG, image_type="image/jpeg")


def test_template_request_carries_the_image_header_first():
    body = build_cloud_request(_photo_payload("template"), media_id="M1")
    components = body["template"]["components"]
    assert components[0] == {"type": "header", "parameters": [{"type": "image", "image": {"id": "M1"}}]}
    assert [c["type"] for c in components] == ["header", "body", "button"]
    assert body["template"]["name"] == "guest_parked_photo"


def test_session_reply_buttons_carry_the_image_as_header():
    body = build_cloud_request(_photo_payload("session"), media_id="M1")
    assert body["type"] == "interactive"
    assert body["interactive"]["header"] == {"type": "image", "image": {"id": "M1"}}
    assert body["interactive"]["action"]["buttons"][0]["reply"]["id"] == "v1:req"


def test_session_without_buttons_sends_the_image_with_the_text_as_caption():
    body = build_cloud_request(_photo_payload("session", buttons=()), media_id="M1")
    assert body["type"] == "image" and body["image"] == {"id": "M1", "caption": "تم ركن مركبتك"}


class _Response:
    def __init__(self, data):
        self.data = data

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def test_cloud_send_uploads_the_photo_privately_then_sends_it_by_id(monkeypatch, settings):
    import json

    settings.WHATSAPP_ACCESS_TOKEN, settings.WHATSAPP_PHONE_NUMBER_ID = "token", "123"
    calls = []

    def urlopen(request, timeout):
        calls.append(request)
        if request.full_url.endswith("/media"):
            return _Response(b'{"id": "MEDIA-9"}')
        return _Response(b'{"messages": [{"id": "wamid.X"}]}')

    monkeypatch.setattr(transport.urllib.request, "urlopen", urlopen)
    result = CloudApiTransport().send(_photo_payload("template"))
    assert result.provider_message_id == "wamid.X"
    upload, message = calls
    assert upload.full_url == f"https://graph.facebook.com/{CloudApiTransport.graph_version}/123/media"
    assert upload.get_header("Content-type").startswith("multipart/form-data; boundary=")
    form = upload.data
    for part in (b'name="messaging_product"\r\n\r\nwhatsapp', b'name="type"\r\n\r\nimage/jpeg',
                 b'name="file"; filename="car.jpg"\r\nContent-Type: image/jpeg\r\n\r\n' + JPEG):
        assert part in form
    sent = json.loads(message.data)
    assert sent["template"]["components"][0]["parameters"][0]["image"] == {"id": "MEDIA-9"}
    assert "link" not in json.dumps(sent)  # never a public link to the photo


def test_an_upload_refusal_is_classed_like_a_send(monkeypatch, settings):
    import io
    import urllib.error

    settings.WHATSAPP_ACCESS_TOKEN, settings.WHATSAPP_PHONE_NUMBER_ID = "token", "123"
    sent = []

    def urlopen(request, timeout):
        if request.full_url.endswith("/media"):
            raise urllib.error.HTTPError(request.full_url, 503, "busy", {}, io.BytesIO(b"{}"))
        sent.append(request)

    monkeypatch.setattr(transport.urllib.request, "urlopen", urlopen)
    with pytest.raises(transport.TransientSendError):
        CloudApiTransport().send(_photo_payload("template"))
    assert sent == []  # no message without its photo


def test_an_upload_with_an_unknown_outcome_is_retried_not_left_unknown(monkeypatch, settings):
    settings.WHATSAPP_ACCESS_TOKEN, settings.WHATSAPP_PHONE_NUMBER_ID = "token", "123"

    def urlopen(request, timeout):
        raise TimeoutError

    monkeypatch.setattr(transport.urllib.request, "urlopen", urlopen)
    with pytest.raises(transport.TransientSendError):
        CloudApiTransport().send(_photo_payload("template"))


def test_the_simulator_shows_the_photo_it_was_given(ops):
    from messaging.models import SimulatedMessage
    from tests.console.conftest import login_as

    ticket = park(ops.valets[0], ops.event, GUEST)
    outbox.send_due(timezone.now())
    row = SimulatedMessage.objects.get(outbox_id=_parked(ticket).id)
    assert row.media_id.startswith("SIMMEDIA.")
    client = login_as(ops.supervisor)
    shown = [m for m in client.get("/api/dev/sim/messages", {"phone": GUEST}).json() if m["photo_url"]]
    assert len(shown) == 1 and "بطاقتها" in shown[0]["body"]
    photo = client.get(shown[0]["photo_url"])
    assert photo.status_code == 200 and photo["Content-Type"] == "image/jpeg"
    shown_bytes = b"".join(photo.streaming_content if photo.streaming else [photo.content])
    assert _size(shown_bytes)[0] == card.WIDTH  # the digital card


def test_the_simulator_photo_is_absent_when_the_simulator_is_off(ops, settings):
    from tests.console.conftest import login_as

    ticket = park(ops.valets[0], ops.event, GUEST)
    outbox.send_due(timezone.now())
    from messaging.models import SimulatedMessage

    media_id = SimulatedMessage.objects.get(outbox_id=_parked(ticket).id).media_id
    settings.SIMULATOR_ENABLED = False
    assert login_as(ops.supervisor).get(f"/api/dev/sim/media/{media_id}").status_code == 404
