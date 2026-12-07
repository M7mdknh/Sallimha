"""Wake the worker after queueing durable work (ADR-0002, ADR-0017).

`pg_notify` wakes a long-running `run_worker` at once. Hosting without a long-running process (WORKER_MODE=request)
has no listener, so the request is also marked and RunWorkerAfterRequest runs one pass before it responds. A mark
left by a transaction that later rolled back only causes a pass that finds nothing to do."""

from contextvars import ContextVar

from django.db import connection

_pending: ContextVar[bool] = ContextVar("worker_wake_pending", default=False)


def wake(channel: str) -> None:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_notify('sallimha_work', %s)", [channel])
    _pending.set(True)


def pending() -> bool:
    return _pending.get()


def clear() -> None:
    _pending.set(False)


def run_passes(worker_id: str) -> dict:
    """One worker pass, plus one follow-up when the pass itself queued work (ADR-0017). A pass judges what is due by
    the clock at its start, so the reply it queues (a request's acknowledgement) is due only in the next pass; the
    long-running worker gets that pass from its NOTIFY. Never more than two, so a step that always queues cannot
    hold a request open."""
    from core import worker

    clear()
    stats = worker.run_once(worker_id=worker_id) or {}
    if pending():
        clear()
        first_failures = {name: result for name, result in stats.items() if result == "error"}
        stats = {**(worker.run_once(worker_id=worker_id) or {}), **first_failures}
    clear()
    return stats
