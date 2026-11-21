import contextlib
import contextvars
import uuid

correlation_id: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="")


def current_correlation_id() -> str:
    value = correlation_id.get()
    if not value:
        value = uuid.uuid4().hex
        correlation_id.set(value)
    return value


@contextlib.contextmanager
def correlated():
    """A fresh correlation id for one unit of background work (an inbox item, an outgoing message, a worker step),
    so its audit rows can be told apart from every other's (B05-09). Requests get theirs from the middleware."""
    token = correlation_id.set(uuid.uuid4().hex)
    try:
        yield
    finally:
        correlation_id.reset(token)


def staff_channel() -> str:
    """Where staff act and are told about work: "app" (ADR-0011) or the retired "whatsapp" flow."""
    from django.conf import settings

    return settings.STAFF_CHANNEL


def staff_app() -> bool:
    return staff_channel() == "app"
