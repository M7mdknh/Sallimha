"""The delivered message ends with the rating form when it is published (2026-12-16): rating and an optional note for
that ticket, once; three buttons without it. Synthetic people and cars; WhatsApp is SIMULATED."""

import uuid

from core.crypto import decrypt_text
from messaging.models import MessageOutbox
from messaging.transport import OutboundPayload, build_cloud_request
from ops.models import Incident, Rating
from tests.console.conftest import login_as
from tests.factories import open_shift
from tests.ops.dispatch_helpers import parked_with_request
from tests.wa import submit_form

FLOW_ID = "1234567890"


def _post(client, url):
    return client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY=uuid.uuid4().hex)


def _delivered(world):
    """A car taken from the open list, brought and handed over in the valet app."""
    valet = world.valets[0]
    open_shift(world.event, valet, world.supervisor)
    ticket, req = parked_with_request(valet, world.event)
    app = login_as(valet)
    assert _post(app, f"/api/valet/requests/{req.id}/take").json() == {"outcome": "taken"}
    task_id = app.get("/api/valet/work").json()["task"]["id"]
    assert _post(app, f"/api/valet/tasks/{task_id}/ready").status_code == 200
    assert _post(app, f"/api/valet/tasks/{task_id}/deliver").status_code == 200
    binding = ticket.bindings.get()
    return ticket, decrypt_text(binding.phone_enc), MessageOutbox.objects.get(kind="guest.delivered", ticket=ticket)


def test_with_the_form_published_the_delivered_message_opens_it_and_the_answer_lands_on_the_ticket(world, settings):
    settings.WHATSAPP_RATING_FLOW_ID = FLOW_ID
    ticket, phone, row = _delivered(world)
    ui = row.params["__ui"]
    assert row.buttons == [] and (ui["kind"], ui["flow_id"], ui["screen"], ui["cta_key"]) == (
        "flow", FLOW_ID, "RATING", "rate_service")

    submit_form(phone, {"form": "rating", "rating": "POOR", "notes": "  Waited   too long  ",
                        "flow_token": ui["token"]})
    rating = Rating.objects.get(ticket=ticket)
    assert (rating.value, rating.note) == ("POOR", "Waited too long")
    assert "Waited too long" in Incident.objects.get(ticket=ticket).description  # the supervisor reads it
    # once: the same form sent again changes nothing
    submit_form(phone, {"form": "rating", "rating": "EXCELLENT", "notes": "", "flow_token": ui["token"]})
    assert Rating.objects.get(ticket=ticket).value == "POOR"


def test_another_number_cannot_answer_someone_elses_rating_form(world, settings):
    settings.WHATSAPP_RATING_FLOW_ID = FLOW_ID
    ticket, _phone, row = _delivered(world)
    submit_form("+966509999111", {"form": "rating", "rating": "EXCELLENT", "notes": "",
                                  "flow_token": row.params["__ui"]["token"]})
    assert not Rating.objects.filter(ticket=ticket).exists()


def test_without_the_form_the_delivered_message_keeps_three_buttons(world, settings):
    settings.WHATSAPP_RATING_FLOW_ID = ""
    _ticket, _phone, row = _delivered(world)
    assert [b[1] for b in row.buttons] == ["rate_excellent", "rate_okay", "rate_poor"]
    assert "__ui" not in row.params


def test_the_delivered_template_carries_the_form_token_on_its_flow_button():
    ui = {"kind": "flow", "flow_id": FLOW_ID, "token": "v1:abc", "cta": "قيّم الخدمة", "screen": "RATING"}
    body = build_cloud_request(OutboundPayload(outbox_id=1, to_phone="+966501234567", mode="template",
                                               template="guest.delivered", language="ar", text="", params={},
                                               buttons=[], ui=ui))
    assert body["template"]["name"] == "guest_delivered_ar"
    assert body["template"]["components"] == [{"type": "button", "sub_type": "flow", "index": "0",
                                               "parameters": [{"type": "action",
                                                               "action": {"flow_token": "v1:abc"}}]}]
    session = build_cloud_request(OutboundPayload(outbox_id=1, to_phone="+966501234567", mode="session",
                                                  template="guest.delivered", language="ar", text="تم", params={},
                                                  buttons=[], ui=ui))
    action = session["interactive"]["action"]["parameters"]
    assert (session["interactive"]["type"], action["flow_id"], action["flow_token"]) == ("flow", FLOW_ID, "v1:abc")
