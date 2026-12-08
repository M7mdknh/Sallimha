"""Worker passes without a long-running process (ADR-0017): one pass after a request that queued work, and a
per-minute tick called by a Cloudflare Cron Trigger. Synthetic data; WhatsApp results are SIMULATED (FakeTransport)."""

import json
import logging

import pytest
from django.http import HttpResponse
from django.test import RequestFactory

from core import wake, worker
from core.middleware import RunWorkerAfterRequest
from core.models import WorkerHeartbeat
from messaging.models import MessageOutbox, WebhookInbox
from messaging.simulator import build_message_payload, sign
from ops.models import RetrievalRequest
from tests.factories import open_shift
from tests.ops.intake_helpers import park
from tests.wa import button

GUEST = "+966501234567"
SECRET = "t" * 40


@pytest.fixture
def ops(world):
    for v in world.valets:
        open_shift(world.event, v, world.supervisor)
    return world


def _tick(client, token=SECRET, method="post"):
    headers = {"Authorization": f"Bearer {token}"} if token is not None else {}
    return getattr(client, method)("/internal/worker-tick", headers=headers)


# --- the per-minute tick ---------------------------------------------------------------------------------------------

def test_tick_is_absent_when_no_secret_is_configured(client, db, settings):
    settings.WORKER_TICK_SECRET = ""
    assert _tick(client, token="").status_code == 404
    assert not WorkerHeartbeat.objects.exists()


@pytest.mark.parametrize("token", [None, "", "wrong", SECRET + "x"])
def test_tick_refuses_a_missing_or_wrong_secret(client, db, settings, token):
    settings.WORKER_TICK_SECRET = SECRET
    assert _tick(client, token=token).status_code == 403
    assert not WorkerHeartbeat.objects.exists()


def test_tick_only_accepts_post(client, db, settings):
    settings.WORKER_TICK_SECRET = SECRET
    assert _tick(client, method="get").status_code == 405


def test_tick_runs_one_pass_and_sends_due_messages(client, ops, settings):
    settings.WORKER_TICK_SECRET = SECRET
    ticket = park(ops.valets[0], ops.event, GUEST)
    assert MessageOutbox.objects.filter(ticket=ticket, status=MessageOutbox.Status.PENDING).exists()
    response = _tick(client)
    assert response.status_code == 200 and response.json() == {"ok": True, "failing": []}
    assert not MessageOutbox.objects.filter(ticket=ticket, status=MessageOutbox.Status.PENDING).exists()
    assert WorkerHeartbeat.objects.filter(worker_id="cron").exists()


def test_tick_reports_a_failing_step_without_failing(client, db, settings, monkeypatch):
    settings.WORKER_TICK_SECRET = SECRET

    def broken(now):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(worker, "_steps", [(1, "broken", broken)])
    response = _tick(client)
    assert response.status_code == 200 and response.json() == {"ok": False, "failing": ["broken"]}


def test_tick_reports_a_failure_in_the_first_of_two_passes(client, db, settings, monkeypatch):
    settings.WORKER_TICK_SECRET = SECRET
    results = iter([{"inbox": "error"}, {"inbox": 0, "outbox": 1}])

    def two_passes(**kw):
        wake.wake("outbox")
        return next(results)

    monkeypatch.setattr(worker, "run_once", two_passes)
    assert _tick(client).json() == {"ok": False, "failing": ["inbox"]}


# --- one pass after a request that queued work -----------------------------------------------------------------------

def _signed_tap(client, payload):
    raw = json.dumps(build_message_payload(from_phone=GUEST, button_payload=payload)).encode()
    return client.post("/webhooks/whatsapp", data=raw, content_type="application/json",
                       headers={"X-Hub-Signature-256": sign(raw)})


def _parked_and_sent(ops):
    ticket = park(ops.valets[0], ops.event, GUEST)
    worker.run_once()  # the parked message is out before the customer taps its button
    return ticket, MessageOutbox.objects.get(kind="guest.parked", ticket=ticket)


def test_request_mode_handles_a_customer_tap_within_the_webhook_request(client, ops, settings):
    settings.WORKER_MODE = "request"
    ticket, parked = _parked_and_sent(ops)
    assert _signed_tap(client, button(parked, "request_car")).status_code == 200
    assert RetrievalRequest.objects.get(ticket=ticket).state == "QUEUED"
    assert not WebhookInbox.objects.filter(status=WebhookInbox.Status.RECEIVED).exists()
    assert not MessageOutbox.objects.filter(ticket=ticket, status=MessageOutbox.Status.PENDING).exists()


def test_process_mode_only_stores_the_tap_for_the_running_worker(client, ops, settings):
    settings.WORKER_MODE = "process"
    ticket, parked = _parked_and_sent(ops)
    assert _signed_tap(client, button(parked, "request_car")).status_code == 200
    assert WebhookInbox.objects.filter(status=WebhookInbox.Status.RECEIVED).count() == 1
    assert not RetrievalRequest.objects.filter(ticket=ticket).exists()


def _view_that_wakes(request):
    wake.wake("outbox")
    return HttpResponse("done")


def _quiet_view(request):
    return HttpResponse("done")


def test_a_request_that_queued_nothing_runs_no_pass(db, settings, monkeypatch):
    settings.WORKER_MODE = "request"
    passes = []
    monkeypatch.setattr(worker, "run_once", lambda **kw: passes.append(kw))
    RunWorkerAfterRequest(_quiet_view)(RequestFactory().post("/api/x"))
    assert passes == []


def test_a_request_that_queued_work_runs_exactly_one_pass(db, settings, monkeypatch):
    settings.WORKER_MODE = "request"
    passes = []
    monkeypatch.setattr(worker, "run_once", lambda **kw: passes.append(kw))
    response = RunWorkerAfterRequest(_view_that_wakes)(RequestFactory().post("/api/x"))
    assert response.content == b"done" and passes == [{"worker_id": "request"}]
    RunWorkerAfterRequest(_quiet_view)(RequestFactory().post("/api/x"))
    assert len(passes) == 1  # the mark does not leak into the next request


def test_a_failing_pass_never_fails_the_request(db, settings, monkeypatch, caplog):
    settings.WORKER_MODE = "request"

    def broken(**kw):
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(worker, "run_once", broken)
    with caplog.at_level(logging.ERROR):
        response = RunWorkerAfterRequest(_view_that_wakes)(RequestFactory().post("/api/x"))
    assert response.status_code == 200 and response.content == b"done"
    assert "worker pass after the request failed" in caplog.text


def test_process_mode_never_runs_a_pass_in_the_request(db, settings, monkeypatch):
    settings.WORKER_MODE = "process"
    passes = []
    monkeypatch.setattr(worker, "run_once", lambda **kw: passes.append(kw))
    RunWorkerAfterRequest(_view_that_wakes)(RequestFactory().post("/api/x"))
    assert passes == []


def test_work_queued_during_a_pass_gets_one_follow_up_pass(db, settings, monkeypatch):
    # The pass's own clock starts before it queues the reply, so the reply is due only in the next pass; the running
    # worker gets that pass from NOTIFY at once, a request gets it here (at most one, never a loop).
    settings.WORKER_MODE = "request"
    passes = []

    def pass_that_queues(**kw):
        passes.append(kw)
        wake.wake("outbox")
        return {}

    monkeypatch.setattr(worker, "run_once", pass_that_queues)
    RunWorkerAfterRequest(_view_that_wakes)(RequestFactory().post("/api/x"))
    assert passes == [{"worker_id": "request"}] * 2


def test_the_tick_does_not_trigger_further_passes_in_the_middleware(client, db, settings, monkeypatch):
    settings.WORKER_MODE, settings.WORKER_TICK_SECRET = "request", SECRET
    passes = []

    def pass_that_queues(**kw):
        passes.append(kw)
        wake.wake("outbox")
        return {}

    monkeypatch.setattr(worker, "run_once", pass_that_queues)
    assert _tick(client).status_code == 200
    assert passes == [{"worker_id": "cron"}] * 2  # the pass and its one follow-up, nothing more
