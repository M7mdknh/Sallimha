import pytest
from django.core.management import call_command
from django.utils import timezone

from core import worker
from core.models import WorkerHeartbeat
from messaging import outbox
from messaging.models import MessageOutbox, WebhookInbox
from messaging.simulator import build_message_payload, build_status_payload, post_inbound


@pytest.mark.whatsapp_staff
def test_run_once_applies_status_inbox_and_beats(world):
    row = outbox.enqueue("valet.available_ok", staff=world.valets[0], template="valet.available_ok", params={},
                         dedupe_key="w-1")
    worker.run_once(worker_id="t1")
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.SENT
    post_inbound(build_status_payload(row.provider_message_id, "delivered", 1750000001))
    worker.run_once(worker_id="t1")
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.DELIVERED
    assert WebhookInbox.objects.filter(status="PROCESSED").count() == 1
    assert WorkerHeartbeat.objects.get(worker_id="t1").beat_at <= timezone.now()


def test_inbox_handler_failure_retries_then_dead(world, monkeypatch):
    from messaging import inbound

    def boom(inb):
        raise RuntimeError("handler bug")

    monkeypatch.setattr(inbound, "handle_message", boom)
    post_inbound(build_message_payload(from_phone="+966501234567", text="x"))
    row = WebhookInbox.objects.get()
    for hour in range(1, inbound.MAX_ATTEMPTS + 1):
        inbound.process_inbox(timezone.now() + timezone.timedelta(hours=hour))
    row.refresh_from_db()
    assert row.status == WebhookInbox.Status.DEAD and row.attempts == inbound.MAX_ATTEMPTS


def test_inbox_processes_in_arrival_order(world, monkeypatch):
    from messaging import inbound

    seen = []
    monkeypatch.setattr(inbound, "handle_message", lambda inb: seen.append(inb.text))
    for text in ("first", "second", "third"):
        post_inbound(build_message_payload(from_phone="+966501234567", text=text))
    inbound.process_inbox(timezone.now())
    assert seen == ["first", "second", "third"]


@pytest.mark.django_db
def test_run_worker_command_once():
    call_command("run_worker", "--once", "--id", "cmd-test")
    assert WorkerHeartbeat.objects.filter(worker_id="cmd-test").exists()


@pytest.mark.django_db
def test_a_failing_step_does_not_stop_the_others_and_is_reported(monkeypatch):
    """B05-04: one poison row or bug in an early step must not stop customer messages (the outbox runs last); the
    heartbeat names the failing step, so /readyz and Operations say "failing" instead of going quiet."""
    from core.views_health import worker_status

    later = []

    def boom(now):
        raise RuntimeError("poison row")

    monkeypatch.setattr(worker, "_steps", [(10, "early", boom), (90, "late", lambda now: later.append(now) or 1)])
    stats = worker.run_once(worker_id="iso")
    assert later and stats == {"early": "error", "late": 1}
    assert WorkerHeartbeat.objects.get(worker_id="iso").failing_steps == "early"
    assert worker_status() == "failing"

    monkeypatch.setattr(worker, "_steps", [(10, "early", lambda now: 0), (90, "late", lambda now: 0)])
    worker.run_once(worker_id="iso")
    assert WorkerHeartbeat.objects.get(worker_id="iso").failing_steps == ""
    assert worker_status() == "ok"
