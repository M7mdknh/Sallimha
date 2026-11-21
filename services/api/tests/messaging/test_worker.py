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


# --- a customer's message that cannot be processed (B05-02) ---------------------------------------------------------

def _fail_until_dead(monkeypatch):
    """Fails the handler on every attempt, advancing the clock by each backoff; returns the total time to DEAD."""
    from datetime import timedelta

    from messaging import inbound

    def boom(inb):
        raise RuntimeError("handler bug")

    monkeypatch.setattr(inbound, "handle_message", boom)
    row = WebhookInbox.objects.get()
    start = now = timezone.now()
    while row.status != WebhookInbox.Status.DEAD:
        inbound.process_inbox(now)
        row.refresh_from_db()
        now = max(now, row.next_attempt_at or now) + timedelta(milliseconds=1)
    return row, now - start


def test_a_failing_customer_message_is_retried_for_minutes_not_seconds(world, monkeypatch):
    from messaging import inbound

    post_inbound(build_message_payload(from_phone="+966501234567", text="request"))
    row, took = _fail_until_dead(monkeypatch)
    assert row.attempts == inbound.MAX_ATTEMPTS
    assert took.total_seconds() >= 10 * 60  # a short lock or database problem does not use up every attempt
    assert max(inbound.backoff(n).total_seconds() for n in range(1, 20)) == 300


def test_a_customer_message_that_cannot_be_processed_alerts_the_event_of_their_ticket(world, monkeypatch):
    from ops.models import Alert
    from tests.factories import open_shift
    from tests.ops.intake_helpers import park

    valet = world.valets[0]
    open_shift(world.event, valet, world.supervisor)
    ticket = park(valet, world.event, phone="+966501234567")
    post_inbound(build_message_payload(from_phone="+966501234567", text="request my car"))
    row, _took = _fail_until_dead(monkeypatch)
    alert = Alert.objects.get(kind="guest_message_unprocessed")
    assert (alert.event_id, alert.ticket_id, alert.severity) == (world.event.id, ticket.id, "critical")
    assert alert.detail == {"inbox_id": row.id}  # no phone number or message text in the alert


def test_dead_inbox_rows_are_listed_and_replayed_by_the_audited_server_command(world, monkeypatch):
    import io

    from core.models import AuditEvent
    from messaging import inbound

    post_inbound(build_message_payload(from_phone="+966501234567", text="request my car"))
    row, _took = _fail_until_dead(monkeypatch)
    out = io.StringIO()
    call_command("inbox_dead", stdout=out)
    assert f"{row.id} " in out.getvalue() and "966501234567" not in out.getvalue()
    call_command("inbox_dead", "--replay", str(row.id), "--operator", "Tech Owner", stdout=io.StringIO())
    row.refresh_from_db()
    assert (row.status, row.attempts) == (WebhookInbox.Status.RECEIVED, 0)
    assert AuditEvent.objects.filter(action="inbox.replay", entity_id=row.id).exists()
    handled = []
    monkeypatch.setattr(inbound, "handle_message", handled.append)
    inbound.process_inbox(timezone.now())
    row.refresh_from_db()
    assert row.status == WebhookInbox.Status.PROCESSED and len(handled) == 1


def test_replaying_needs_the_operator_and_only_touches_dead_rows(world):
    import io

    post_inbound(build_message_payload(from_phone="+966501234567", text="x"))
    row = WebhookInbox.objects.get()
    with pytest.raises(Exception, match="operator"):
        call_command("inbox_dead", "--replay", str(row.id), stdout=io.StringIO())
    with pytest.raises(Exception, match="not a dead"):
        call_command("inbox_dead", "--replay", str(row.id), "--operator", "Tech", stdout=io.StringIO())


@pytest.mark.django_db
def test_the_previous_release_can_still_write_its_heartbeat_after_this_schema_change():
    """Rollback keeps the newer schema (docs/runbooks/rollback.md). The previous worker inserts a heartbeat row
    without `failing_steps` (a new worker id at each start), so the column needs a database default."""
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("INSERT INTO core_workerheartbeat (worker_id, beat_at) VALUES ('previous-release', now())")
    assert WorkerHeartbeat.objects.get(worker_id="previous-release").failing_steps == ""


def test_each_inbox_item_and_worker_step_has_its_own_correlation_id(world, monkeypatch):
    """B05-09: every audit row the worker wrote shared one id for the life of the process, so an investigation
    linked unrelated actions and could not tie a row to the message that caused it."""
    from core.audit import audit
    from core.models import AuditEvent
    from messaging import inbound

    monkeypatch.setattr(inbound, "handle_message", lambda inb: audit("test.inbound", actor_id=None,
                                                                     actor_label="guest", channel="whatsapp"))
    for text in ("one", "two"):
        post_inbound(build_message_payload(from_phone="+966501234567", text=text))
    inbound.process_inbox(timezone.now())
    monkeypatch.setattr(worker, "_steps", [(50, "auditing", lambda now: audit("test.step", actor_id=None,
                                                                             actor_label="worker", channel="worker"))])
    worker.run_once(worker_id="corr")
    worker.run_once(worker_id="corr")
    ids = list(AuditEvent.objects.filter(action__startswith="test.").values_list("correlation_id", flat=True))
    assert len(ids) == 4 and len(set(ids)) == 4 and all(ids)
