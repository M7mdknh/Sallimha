from datetime import timedelta

import pytest
from django.utils import timezone

from messaging import outbox
from messaging.models import MessageOutbox, SimulatedMessage, SimulatorControl
from messaging.status import apply_status
from tests.factories import make_staff


@pytest.fixture
def valet(world):
    return world.valets[0]


def _enqueue(valet, key="k1"):
    return outbox.enqueue("valet.available_ok", staff=valet, template="valet.available_ok", params={}, dedupe_key=key)


@pytest.mark.whatsapp_staff
def test_enqueue_is_deduplicated(valet):
    a = _enqueue(valet)
    b = _enqueue(valet)
    assert a.pk == b.pk


@pytest.mark.whatsapp_staff
def test_outbox_sent_after_restart(valet):
    """AT-25: a row committed by business code is sent by a fresh worker pass."""
    row = _enqueue(valet)
    assert row.status == MessageOutbox.Status.PENDING
    sent = outbox.send_due(timezone.now())
    row.refresh_from_db()
    assert sent == 1 and row.status == MessageOutbox.Status.SENT and row.provider_message_id
    assert SimulatedMessage.objects.filter(direction="out", provider_message_id=row.provider_message_id).exists()


@pytest.mark.whatsapp_staff
def test_lost_response_marks_delivery_unknown(valet):
    """AT-26: provider may have accepted; never claim delivery, never blindly resend."""
    SimulatorControl.set_next("unknown")
    row = _enqueue(valet)
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.DELIVERY_UNKNOWN
    assert outbox.send_due(timezone.now() + timedelta(minutes=5)) == 0


@pytest.mark.whatsapp_staff
def test_crashed_send_lease_becomes_delivery_unknown(valet):
    row = _enqueue(valet)
    MessageOutbox.objects.filter(pk=row.pk).update(status="SENDING", lease_until=timezone.now() - timedelta(seconds=1))
    outbox.recover_expired_leases(timezone.now())
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.DELIVERY_UNKNOWN


@pytest.mark.whatsapp_staff
def test_transient_failure_retries_with_backoff(valet):
    SimulatorControl.set_next("transient")
    row = _enqueue(valet)
    now = timezone.now()
    outbox.send_due(now)
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.PENDING and row.next_attempt_at > now
    assert outbox.send_due(row.next_attempt_at) == 1


@pytest.mark.whatsapp_staff
def test_permanent_failure_goes_dead_and_replay_is_once(valet):
    """AT-51."""
    SimulatorControl.set_next("permanent")
    row = _enqueue(valet)
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.DEAD
    outbox.replay(row.pk)
    outbox.replay(row.pk)
    outbox.send_due(timezone.now())
    assert SimulatedMessage.objects.filter(direction="out", outbox_id=row.pk).count() == 1


@pytest.mark.whatsapp_staff
def test_status_out_of_order_no_regression(valet):
    """AT-27."""
    row = _enqueue(valet)
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    pid = row.provider_message_id
    apply_status(pid, "read", 200)
    apply_status(pid, "delivered", 150)
    apply_status(pid, "sent", 100)
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.READ
    assert row.status_events.count() == 3


@pytest.mark.whatsapp_staff
def test_failed_status_after_read_is_recorded_not_applied(valet):
    row = _enqueue(valet)
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    apply_status(row.provider_message_id, "read", 200)
    apply_status(row.provider_message_id, "failed", 300)
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.READ
    assert row.status_events.filter(status="failed").exists()


@pytest.mark.whatsapp_staff
def test_window_selects_template_when_closed(world):
    """AT-28: no inbound within 24 h → approved template path."""
    fresh = make_staff(world.org)
    row = outbox.enqueue("valet.available_ok", staff=fresh, template="valet.available_ok", params={}, dedupe_key="w1")
    assert outbox.choose_mode(row, timezone.now()) == "template"
    outbox.note_inbound(staff=fresh, at=timezone.now() - timedelta(hours=1))
    assert outbox.choose_mode(row, timezone.now()) == "session"
    assert outbox.choose_mode(row, timezone.now() + timedelta(hours=24)) == "template"


@pytest.mark.whatsapp_staff
def test_transient_failures_keep_a_message_queued_through_a_long_outage(valet, settings):
    """ADR-0010: an outage longer than a few retries must not drop messages; they wait (capped backoff) for the
    retry window, then become dead letters."""
    from datetime import timedelta

    SimulatorControl.set_outage(True)
    row = _enqueue(valet)
    now = timezone.now()
    for _ in range(30):  # 30 minutes of failures
        now += timedelta(minutes=1)
        outbox.send_due(now)
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.PENDING and row.attempts > 6
    assert row.next_attempt_at - now <= timedelta(minutes=5)
    SimulatorControl.set_outage(False)
    outbox.send_due(row.next_attempt_at)
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.SENT
    settings.OUTBOX_TRANSIENT_RETRY_WINDOW_S = 60
    SimulatorControl.set_outage(True)
    stale = _enqueue(valet, key="window-ends")
    outbox.send_due(timezone.now() + timedelta(minutes=10))
    stale.refresh_from_db()
    assert stale.status == MessageOutbox.Status.DEAD and stale.failure_class == "exhausted"


# --- the send loop (B05-01, B05-05, B05-06): one message claimed at a time, a lease that outlasts any send, a time
# budget, and a stop between messages. Only a message actually handed to the provider can end as DELIVERY_UNKNOWN.

def _guest_rows(n):
    return [outbox.enqueue("test.note", to_phone=f"+96650123450{i}", template="guest.thanks", params={},
                           dedupe_key=f"loop-{i}", language="en") for i in range(n)]


class _Recorder:
    """A transport that records sends and can run an action on a given call."""

    def __init__(self, on_call=None):
        self.calls, self.on_call = [], on_call or {}

    def send(self, payload):
        from messaging.transport import SendResult

        self.calls.append(payload.outbox_id)
        action = self.on_call.get(len(self.calls))
        if action:
            action()
        return SendResult(provider_message_id=f"wamid.test-{payload.outbox_id}")


def _statuses(rows):
    return [MessageOutbox.objects.get(pk=r.pk).status for r in rows]


@pytest.mark.django_db
def test_an_error_before_a_send_returns_that_message_to_the_queue_and_the_batch_goes_on(monkeypatch):
    rows = _guest_rows(3)
    real = outbox.hooks.still_relevant

    def flaky(row):
        if row.pk == rows[1].pk:
            raise RuntimeError("relevance check bug")
        return real(row)

    monkeypatch.setattr(outbox.hooks, "still_relevant", flaky)
    monkeypatch.setattr(outbox, "get_transport", lambda: _Recorder())
    outbox.send_due(timezone.now())
    assert _statuses(rows) == ["SENT", "PENDING", "SENT"]  # never SENDING or DELIVERY_UNKNOWN: it was not sent


@pytest.mark.django_db
def test_a_stop_request_ends_the_batch_between_messages(monkeypatch):
    from core import worker

    rows = _guest_rows(3)
    monkeypatch.setattr(outbox, "get_transport", lambda: _Recorder(on_call={1: worker.STOP.set}))
    try:
        assert outbox.send_due(timezone.now()) == 1
    finally:
        worker.STOP.clear()
    assert _statuses(rows) == ["SENT", "PENDING", "PENDING"]
    assert [MessageOutbox.objects.get(pk=r.pk).attempts for r in rows[1:]] == [0, 0]  # never claimed


@pytest.mark.django_db
def test_the_send_loop_keeps_to_its_time_budget(monkeypatch):
    rows = _guest_rows(3)
    monkeypatch.setattr(outbox, "SEND_BUDGET_S", 0)
    monkeypatch.setattr(outbox, "get_transport", lambda: _Recorder())
    assert outbox.send_due(timezone.now()) == 1
    assert _statuses(rows) == ["SENT", "PENDING", "PENDING"]


@pytest.mark.django_db
def test_a_send_that_finishes_after_its_lease_was_recovered_is_still_recorded_as_sent():
    """The provider id proves the message went out; a status callback can then find the row."""
    (row,) = _guest_rows(1)
    MessageOutbox.objects.filter(pk=row.pk).update(status="DELIVERY_UNKNOWN", last_error="lease expired during send")
    now = timezone.now()
    outbox._finish(row.pk, now, status=MessageOutbox.Status.SENT, sent_at=now, sent_via="template",
                   provider_message_id="wamid.late")
    row.refresh_from_db()
    assert (row.status, row.provider_message_id) == ("SENT", "wamid.late")


def test_a_lease_outlasts_the_longest_send_and_a_pass_stays_well_inside_the_heartbeat_threshold(settings):
    from messaging import transport

    assert outbox.LEASE.total_seconds() >= transport.SEND_TIMEOUT_S * 3
    assert outbox.SEND_BUDGET_S + transport.SEND_TIMEOUT_S <= settings.WORKER_HEARTBEAT_STALE_SECONDS / 2


# --- the same guarantees for customer messages, in the staff app (B09-05; AT-25, 26, 27, 28) ---------------------

def _guest(world, key="g1"):
    from tests.factories import open_shift
    from tests.ops.intake_helpers import park

    open_shift(world.event, world.valets[0], world.supervisor)
    ticket = park(world.valets[0], world.event, phone="+966501234567")
    outbox.send_due(timezone.now())  # the registration's own messages go first, so a simulated failure is ours
    return outbox.enqueue("guest.parked", binding=ticket.bindings.get(), ticket=ticket, template="guest.parked",
                          params={"ticket": "#1"}, dedupe_key=f"guest-{key}")


def test_a_customer_message_committed_before_a_restart_is_sent(world):
    """AT-25: the row survives; a fresh pass sends it."""
    row = _guest(world)
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.SENT and row.provider_message_id


def test_a_customer_message_with_an_unknown_outcome_is_never_resent(world):
    """AT-26: the provider may have it; never claim delivery and never resend on our own."""
    row = _guest(world, "unknown")
    SimulatorControl.set_next("unknown")
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.DELIVERY_UNKNOWN
    assert outbox.send_due(timezone.now() + timedelta(hours=1)) == 0
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.DELIVERY_UNKNOWN


def test_customer_message_statuses_out_of_order_never_regress(world):
    """AT-27: read, then a late delivered and sent, stays read; every event is kept."""
    row = _guest(world, "order")
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    for status, at in (("read", 200), ("delivered", 150), ("sent", 100)):
        apply_status(row.provider_message_id, status, at)
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.READ and row.status_events.count() == 3


def test_a_customer_message_failing_permanently_is_dead_and_replayed_once(world):
    """AT-28: a permanent failure dead-letters; an operator's replay queues it once."""
    row = _guest(world, "dead")
    SimulatorControl.set_next("permanent")
    outbox.send_due(timezone.now())
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.DEAD
    assert outbox.replay(row.id) is True and outbox.replay(row.id) is False


@pytest.mark.django_db
def test_a_late_result_from_an_earlier_claim_never_overwrites_a_newer_one():
    """B13-04: after a lease ran out and an operator chose Send again, the old send's late answer could finish the new
    claim. A result only finishes the claim it belongs to (attempt number)."""
    (row,) = _guest_rows(1)
    first = outbox._claim_one(timezone.now())
    MessageOutbox.objects.filter(pk=row.pk).update(status="DELIVERY_UNKNOWN")  # lease expired
    outbox.replay(row.pk)  # an operator chose Send again
    second = outbox._claim_one(timezone.now())
    assert second.attempts == first.attempts + 1
    outbox._finish(row.pk, timezone.now(), status=MessageOutbox.Status.PENDING, claim=first.attempts,
                   last_error="late transient failure from the first send")
    row.refresh_from_db()
    assert row.status == MessageOutbox.Status.SENDING  # still the second claim's
