"""How Cloud API refusals are classed (B05-08; Meta's error-code reference, read 2026-11-21): temporary and
throttling codes retry; token and permission codes keep the message queued while an operator fixes the
configuration; 131047 (24-hour window closed) is retried at once as a template; anything else is permanent. Only the
HTTP status and Graph codes are recorded, never the provider's message text."""

import io
import json
import urllib.error

import pytest
from django.utils import timezone

from messaging import transport
from messaging.transport import (
    CloudApiTransport,
    OutboundPayload,
    PermanentSendError,
    SessionWindowClosed,
    TransientSendError,
)


def _refused(monkeypatch, settings, status, code=None, subcode=None):
    settings.WHATSAPP_ACCESS_TOKEN, settings.WHATSAPP_PHONE_NUMBER_ID = "token", "123"
    body = json.dumps({"error": {"message": "Recipient +966500000000 detail", "code": code,
                                 **({"error_subcode": subcode} if subcode else {})}}).encode()

    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, status, "refused", {}, io.BytesIO(body))

    monkeypatch.setattr(transport.urllib.request, "urlopen", refuse)
    payload = OutboundPayload(outbox_id=1, to_phone="+966501234567", mode="session", template="guest.parked",
                              language="ar", text="t", params={"ticket": "#1"}, buttons=[])
    with pytest.raises(Exception) as err:
        CloudApiTransport().send(payload)
    return err.value


@pytest.mark.parametrize("code", [2, 4, 80007, 130429, 131000, 131016, 131056])
def test_temporary_and_throttling_codes_are_retried(monkeypatch, settings, code):
    error = _refused(monkeypatch, settings, 400, code)
    assert isinstance(error, TransientSendError) and not isinstance(error, SessionWindowClosed)
    assert str(error).startswith(f"http 400 code {code}")


@pytest.mark.parametrize(("status", "code"), [(401, 190), (400, 0), (403, 10), (403, 200)])
def test_token_and_permission_problems_keep_the_message_queued(monkeypatch, settings, status, code):
    error = _refused(monkeypatch, settings, status, code)
    assert isinstance(error, TransientSendError) and "configuration" in str(error)


def test_a_closed_window_is_its_own_case(monkeypatch, settings):
    assert isinstance(_refused(monkeypatch, settings, 400, 131047), SessionWindowClosed)


@pytest.mark.parametrize("code", [131026, 131048, 100])
def test_other_refusals_are_permanent_and_never_record_the_provider_text(monkeypatch, settings, code):
    error = _refused(monkeypatch, settings, 400, code, subcode=2494010)
    assert isinstance(error, PermanentSendError)
    assert str(error) == f"http 400 code {code}/2494010" and "966" not in str(error)


@pytest.mark.django_db
def test_a_closed_window_is_retried_at_once_as_a_template(monkeypatch):
    from messaging import outbox
    from messaging.models import Conversation, MessageOutbox
    from messaging.transport import SendResult

    row = outbox.enqueue("test.note", to_phone="+966501234567", template="guest.parked", params={"ticket": "#1"},
                         dedupe_key="window", language="ar")
    Conversation.objects.create(party_key=outbox.party_key(phone_hash=row.to_phone_hash),
                                last_inbound_at=timezone.now())  # we believe the window is open
    modes = []

    class Provider:
        def send(self, payload):
            modes.append(payload.mode)
            if payload.mode == "session":
                raise SessionWindowClosed("http 400 code 131047")
            return SendResult(provider_message_id="wamid.template")

    monkeypatch.setattr(outbox, "get_transport", lambda: Provider())
    outbox.send_due(timezone.now())
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    assert modes == ["session", "template"] and row.status == MessageOutbox.Status.SENT and row.sent_via == "template"
