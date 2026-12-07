"""One worker pass over all durable work sources (ADR-0002). Steps register from app configs."""

import logging
import threading
from collections.abc import Callable

from django.db import transaction
from django.utils import timezone

from core.context import correlated
from core.models import WorkerHeartbeat

log = logging.getLogger(__name__)
_steps: list[tuple[int, str, Callable]] = []

# Set by run_worker's SIGTERM/SIGINT handler. Long steps (the outbox send loop) check it between items, so a stop
# during a deploy ends after the item in hand instead of being cut off by the platform's kill.
STOP = threading.Event()


def register_step(order: int, name: str, fn: Callable) -> None:
    if not any(existing == name for _, existing, _ in _steps):
        _steps.append((order, name, fn))
        _steps.sort(key=lambda s: s[0])


def heartbeat(worker_id: str, now, failing: list[str] | None = None) -> None:
    with transaction.atomic():
        WorkerHeartbeat.objects.update_or_create(
            worker_id=worker_id, defaults={"beat_at": now, "failing_steps": ",".join(failing or [])[:200]})


def run_once(now=None, worker_id: str = "default") -> dict:
    """Runs every step. A step that raises is logged and reported in the heartbeat; the others still run (B05-04),
    so one poison row or bug never stops customer messages. Each step's own work is durable and retried next pass."""
    now = now or timezone.now()
    stats, failing = {}, []
    for _order, name, fn in _steps:
        try:
            with correlated():
                stats[name] = fn(now)
        except Exception:  # noqa: BLE001 - isolate the step; it is reported below and retried next pass
            log.exception("worker step %s failed", name)
            stats[name] = "error"
            failing.append(name)
    heartbeat(worker_id, timezone.now(), failing)
    return stats
