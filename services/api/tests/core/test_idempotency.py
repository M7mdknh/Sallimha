import pytest

from core.idempotency import idempotent
from core.models import AuditEvent


@pytest.mark.django_db
def test_idempotent_replays_result_without_second_effect():
    calls = []

    def effect():
        calls.append(1)
        AuditEvent.objects.create(action="effect", actor_label="t", channel="console")
        return {"ok": True, "n": len(calls)}

    first, replayed1 = idempotent("staff:1", "key-1", effect)
    second, replayed2 = idempotent("staff:1", "key-1", effect)
    assert first == second == {"ok": True, "n": 1}
    assert (replayed1, replayed2) == (False, True)
    assert AuditEvent.objects.filter(action="effect").count() == 1


@pytest.mark.django_db
def test_idempotency_key_is_scoped_per_actor():
    a, _ = idempotent("staff:1", "same", lambda: {"who": 1})
    b, _ = idempotent("staff:2", "same", lambda: {"who": 2})
    assert (a, b) == ({"who": 1}, {"who": 2})


@pytest.mark.django_db(transaction=True)
def test_a_retry_while_the_first_request_is_still_running_replays_its_success():
    """B05-11: the retry found no record yet, ran the action itself, met the state the first request had just
    committed and returned an error, so the valet was told an action that succeeded had failed."""
    import threading
    import time

    from django.db import connection

    from core.idempotency import idempotent

    started, results = threading.Event(), {}

    def first():
        def slow():
            started.set()
            time.sleep(1.0)  # still running when the retry arrives
            return {"done": "first"}

        try:
            results["first"] = idempotent("staff:1:/api/x", "same-key", slow, fingerprint="f")
        finally:
            connection.close()

    def retry():
        started.wait(5)

        def would_fail():
            raise RuntimeError("invalid_state: the first request already did it")

        try:
            results["retry"] = idempotent("staff:1:/api/x", "same-key", would_fail, fingerprint="f")
        except RuntimeError as exc:
            results["retry"] = exc
        finally:
            connection.close()

    threads = [threading.Thread(target=first), threading.Thread(target=retry)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(15)
    assert results["first"] == ({"done": "first"}, False)
    assert results["retry"] == ({"done": "first"}, True)
