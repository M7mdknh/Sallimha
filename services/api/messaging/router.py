"""Routes an inbound message to the guest conversation (or, in the retired staff channel, the valet's)."""

from messaging.parse import Inbound


def route(inb: Inbound) -> None:
    from core.context import staff_app
    from messaging.flows import guest, valet

    if staff_app():
        from ops.services.staff_whatsapp import on_duty_valet, reply_on_duty

        valet_on_duty = on_duty_valet(inb.from_phone)
        # ADR-0028: a customer only while none of their projects is open, except a car of theirs we already hold
        # (registered at another project): its ticket keeps working, Request my car included.
        if valet_on_duty is not None and not _holds_a_ticket(inb):
            return reply_on_duty(valet_on_duty, inb)
        return guest.handle(inb)  # ADR-0011: WhatsApp is the customers' channel; staff work in the app
    staff = valet.find_staff(inb)
    if staff is not None:
        valet.handle(staff, inb)
    else:
        guest.handle(inb)


def _holds_a_ticket(inb: Inbound) -> bool:
    from ops.services import guest_identity

    return any(guest_identity.authorize(b, inb) for b in guest_identity.bindings_for_sender(inb))
